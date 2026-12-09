"""
Flask API that wraps the resume-screener pipeline for the web frontend.

This does not change anything in src/ — it calls the same functions
run_score.py calls, just returns JSON instead of printing to console.

Run with:   python app.py
Then open:  http://localhost:5000
"""
import utils.net
import utils.clients
import utils.http_session
import utils.transport
import utils.session
import os
import tempfile
from dataclasses import asdict
from datetime import datetime, timezone

from flask import Flask, request, jsonify, send_from_directory, redirect

import os as _os
from src.ingest import extract_resume, is_pdf, SUPPORTED_EXTS
from src.segment import segment as segment_lines
from src.extract import find_skills
from src.scoring.aggregate import evaluate
from src.taxonomy import normalize_track
from src.auth import (
    init_auth,
    current_user,
    login_required,
    admin_required,
    db,
    User,
    ResumeEvaluation,
)
#from src.report import parse_confidence  # <- confirm this matches your report.py signature

app = Flask(__name__, static_folder="static", static_url_path="")
init_auth(app)   # DB + sessions + /api/signup, /api/login, /api/logout, /api/me

# Warm the slim NLP model at import. With `gunicorn --preload` this loads once in
# the master process and is shared across workers via copy-on-write, so the model
# fits in a small memory budget and the first request isn't slow.
try:
    from src.extract import _nlp as _warm_nlp
    _warm_nlp()
except Exception:                                    # model missing -> fail on first use, not import
    pass


@app.route("/")
def home():
    if not current_user():
        return redirect("/login")
    return send_from_directory(app.static_folder, "index.html")


@app.route("/login")
def login_page():
    if current_user():
        return redirect("/")
    return send_from_directory(app.static_folder, "login.html")


@app.route("/healthz")
def healthz():
    return "ok"


@app.get("/admin/evaluations")
@admin_required
def admin_evaluations_page():
    return send_from_directory(app.static_folder, "admin_evaluations.html")


@app.get("/api/admin/evaluations")
@admin_required
def admin_evaluations():
    rows = (
        db.session.query(ResumeEvaluation, User)
        .join(User, ResumeEvaluation.user_id == User.id)
        .order_by(ResumeEvaluation.evaluated_at.desc())
        .all()
    )
    return jsonify([
        {
            "id": ev.id,
            "user_email": usr.email,
            "user_name": usr.name,
            "sec": usr.sec,
            "count": ev.count,
            "filename": ev.filename,
            "score": ev.score,
            "result": ev.result,
            "timestamps": ev.timestamps,
            "evaluated_at": ev.evaluated_at.isoformat(),
        }
        for ev, usr in rows
    ])


@app.route("/api/score", methods=["POST"])
@login_required
def score_resume():
    if "resume" not in request.files:
        return jsonify({"error": "No resume file was uploaded."}), 400

    resume_file = request.files["resume"]
    if resume_file.filename == "":
        return jsonify({"error": "No file selected."}), 400
    ext = _os.path.splitext(resume_file.filename)[1].lower()
    if ext not in SUPPORTED_EXTS:
        return jsonify({"error": "Please upload a PDF or Word (.docx) file."}), 400

    jd_text = request.form.get("jd_text", "").strip() or None
    track = normalize_track(current_user().category)       # from the student's profile; bpharma falls back to btech

    tmp_path = None
    try:
        # save the upload to a temp path — the extractor reads from disk
        with tempfile.NamedTemporaryFile(suffix=ext, delete=False) as tmp:
            resume_file.save(tmp.name)
            tmp_path = tmp.name

        # ---- same pipeline as run_score.py, format-agnostic from here ----
        lines = extract_resume(tmp_path)
        sections, body_size = segment_lines(lines)
        # the ATS image check only applies to real PDFs; a .docx has no page geometry
        pdf_path = tmp_path if is_pdf(tmp_path) else None
        result = evaluate(sections, pdf_path=pdf_path, jd_text=jd_text, track=track, lines=lines)
        skills = sorted(find_skills(sections, track))

        user = current_user()
        new_score = str(round(float(result["percent"]), 1))
        new_result = str(result.get("overall_band", ""))
        now_utc = datetime.now(timezone.utc)
        ts_str = now_utc.astimezone().strftime("%Y-%m-%d %H:%M:%S")

        existing = ResumeEvaluation.query.filter_by(user_id=user.id).first()
        if existing:
            existing.count = (existing.count or 1) + 1
            existing.filename = f"{existing.filename} | {resume_file.filename}"
            existing.score = f"{existing.score} | {new_score}"
            existing.result = f"{existing.result} | {new_result}" if existing.result else new_result
            existing.timestamps = f"{existing.timestamps} | {ts_str}" if existing.timestamps else ts_str
            existing.evaluated_at = now_utc
        else:
            db.session.add(
                ResumeEvaluation(
                    user_id=user.id,
                    count=1,
                    filename=resume_file.filename,
                    score=new_score,
                    result=new_result,
                    timestamps=ts_str,
                    evaluated_at=now_utc,
                )
            )
        db.session.commit()

        return jsonify({
            "track": track,
            "subscores": [asdict(s) for s in result["subscores"]],
            "total": result["total"],
            "max": result["max"],
            "percent": round(result["percent"], 1),
            "overall_band": result["overall_band"],
            "priorities": result.get("priorities", []),
            "contact": result.get("contact", {}),
            "skills_detected": skills,
        })

    except Exception as e:
        db.session.rollback()
        app.logger.exception("Scoring failed")
        return jsonify({"error": f"Scoring failed: {e}"}), 500

    finally:
        if tmp_path and os.path.exists(tmp_path):
            os.remove(tmp_path)


if __name__ == "__main__":
    # Local dev entry point. In production, gunicorn imports `app:app` directly
    # (see Procfile / render.yaml) and this block is not used.
    port = int(os.environ.get("PORT", 5000))
    debug = os.environ.get("FLASK_DEBUG", "1") == "1"
    app.run(host="0.0.0.0", port=port, debug=debug)