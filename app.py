"""
Flask API that wraps the resume-screener pipeline for the web frontend.

This does not change anything in src/ — it calls the same functions
run_score.py calls, just returns JSON instead of printing to console.

Run with:   python app.py
Then open:  http://localhost:5000
"""
import os
import tempfile
from dataclasses import asdict

from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS

from src.ingest import extract as ingest_extract
from src.segment import segment as segment_lines
from src.extract import find_skills
from src.scoring.aggregate import evaluate
#from src.report import parse_confidence  # <- confirm this matches your report.py signature

app = Flask(__name__, static_folder="static", static_url_path="")
CORS(app)  # allows the frontend to call this API even if served from a different origin


@app.route("/")
def home():
    return send_from_directory(app.static_folder, "index.html")


@app.route("/api/score", methods=["POST"])
def score_resume():
    if "resume" not in request.files:
        return jsonify({"error": "No resume file was uploaded."}), 400

    resume_file = request.files["resume"]
    if resume_file.filename == "":
        return jsonify({"error": "No file selected."}), 400
    if not resume_file.filename.lower().endswith(".pdf"):
        return jsonify({"error": "Please upload a PDF file."}), 400

    jd_text = request.form.get("jd_text", "").strip() or None

    tmp_path = None
    try:
        # save the upload to a temp path — ingest.extract() reads from disk
        with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as tmp:
            resume_file.save(tmp.name)
            tmp_path = tmp.name

        # ---- your existing pipeline, called exactly as run_score.py calls it ----
        lines = ingest_extract(tmp_path)
        sections, body_size = segment_lines(lines)
        result = evaluate(sections, pdf_path=tmp_path, jd_text=jd_text)
        #confidence = parse_confidence(sections, tmp_path)
        skills = sorted(find_skills(sections))

        return jsonify({
            "subscores": [asdict(s) for s in result["subscores"]],
            "total": result["total"],
            "max": result["max"],
            "percent": round(result["percent"], 1),
            "overall_band": result["overall_band"],
            #"parse_confidence": confidence,
            "skills_detected": skills,
        })

    except Exception as e:
        app.logger.exception("Scoring failed")
        return jsonify({"error": f"Scoring failed: {e}"}), 500

    finally:
        if tmp_path and os.path.exists(tmp_path):
            os.remove(tmp_path)


if __name__ == "__main__":
    app.run(debug=True, port=5000)