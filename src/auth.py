"""Sign up / login for ResumeAudit. Only @kiet.edu students are allowed."""
import os
import re
from datetime import datetime, timezone
from functools import wraps

from dotenv import load_dotenv
from flask import Blueprint, jsonify, request, session
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import check_password_hash, generate_password_hash

db = SQLAlchemy()
auth_bp = Blueprint("auth", __name__)

ALLOWED_DOMAIN = "kiet.edu"
_EMAIL_RE = re.compile(rf"^[a-z0-9._%+\-]+@{re.escape(ALLOWED_DOMAIN)}$")

# Single source of truth: the signup form builds its dropdowns from /api/options.
# Edit branches / years here.
CATEGORIES = {
    "btech":   {"label": "B.Tech",   "years": 4,
                "branches": ["CSE", "CSE (AI)", "CSE (AI & ML)", "CSE (Data Science)",
                            "CS", "CSIT", "IT", "ECE", "EEE", "ME", "CE"]},
    "bpharma": {"label": "B.Pharma", "years": 4,
                "branches": ["B.Pharm"]},
    "mba":     {"label": "MBA",      "years": 2,
                "branches": ["Marketing", "Finance", "HR", "Business Analytics", "Operations"]},
}


class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(255), unique=True, nullable=False, index=True)
    name = db.Column(db.String(120), nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    category = db.Column(db.String(20), nullable=False)   # btech | bpharma | mba
    branch = db.Column(db.String(60), nullable=False)
    sec = db.Column(db.String(20), nullable=False, default="")
    year = db.Column(db.Integer, nullable=False)
    role = db.Column(db.String(20), nullable=False, default="user")
    evaluations = db.relationship(
        "ResumeEvaluation",
        backref="user",
        lazy=True,
        cascade="all, delete-orphan",
        order_by="ResumeEvaluation.evaluated_at.desc()",
    )

    def to_dict(self):
        return {"id": self.id, "email": self.email, "name": self.name,
                "category": self.category, "branch": self.branch, "sec": self.sec,
                "year": self.year, "role": self.role}


class ResumeEvaluation(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("user.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )
    count = db.Column(db.Integer, nullable=False, default=1)
    filename = db.Column(db.Text, nullable=False)
    score = db.Column(db.Text, nullable=False)
    result = db.Column(db.Text, nullable=False, default="")
    timestamps = db.Column(db.Text, nullable=False, default="")
    evaluated_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        index=True,
    )


def init_auth(app):
    """Call once from app.py."""
    load_dotenv()
    uri = os.environ.get("DATABASE_URL", "sqlite:///resumeaudit.db")
    if uri.startswith("postgres://"):                      # Render/Heroku style URL
        uri = uri.replace("postgres://", "postgresql://", 1)
    app.config["SQLALCHEMY_DATABASE_URI"] = uri
    app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "dev-only-change-me")
    app.config["SESSION_COOKIE_HTTPONLY"] = True
    app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
    app.config["SESSION_COOKIE_SECURE"] = os.environ.get("FLASK_DEBUG", "0") != "1"
    app.config["PERMANENT_SESSION_LIFETIME"] = 60 * 60 * 24 * 7   # 7 days
    db.init_app(app)
    app.register_blueprint(auth_bp)
    with app.app_context():
        db.create_all()
        admin_email = clean_email(os.environ.get("ADMIN_EMAIL"))
        admin_password = os.environ.get("ADMIN_PASSWORD") or ""
        if admin_email and admin_password and not User.query.filter_by(email=admin_email).first():
            db.session.add(
                User(
                    email=admin_email,
                    name="Admin",
                    password_hash=generate_password_hash(admin_password),
                    category="btech",
                    branch="CSE",
                    sec="A",
                    year=4,
                    role="admin",
                )
            )
            db.session.commit()


# ---------- helpers ----------
def clean_email(raw):
    return (raw or "").strip().lower()


def is_kiet_email(email):
    return bool(_EMAIL_RE.match(email))


def current_user():
    uid = session.get("uid")
    return db.session.get(User, uid) if uid else None


def login_required(fn):
    @wraps(fn)
    def wrapper(*a, **kw):
        if not current_user():
            return jsonify({"error": "Please log in first."}), 401
        return fn(*a, **kw)
    return wrapper


def admin_required(fn):
    @wraps(fn)
    def wrapper(*a, **kw):
        user = current_user()
        if not user:
            return jsonify({"error": "Please log in first."}), 401
        if user.role != "admin":
            return jsonify({"error": "Admin access required."}), 403
        return fn(*a, **kw)
    return wrapper


def _start_session(user):
    session.clear()
    session["uid"] = user.id
    session.permanent = True


# ---------- routes ----------
@auth_bp.get("/api/options")
def options():
    return jsonify({"domain": "@" + ALLOWED_DOMAIN, "categories": CATEGORIES})


@auth_bp.post("/api/signup")
def signup():
    d = request.get_json(silent=True) or {}
    email = clean_email(d.get("email"))
    name = (d.get("name") or "").strip()
    password = d.get("password") or ""
    category = (d.get("category") or "").strip().lower()
    branch = (d.get("branch") or "").strip()
    sec = (d.get("sec") or "").strip().upper()
    try:
        year = int(d.get("year"))
    except (TypeError, ValueError):
        year = 0

    if not is_kiet_email(email):
        return jsonify({"error": f"Only @{ALLOWED_DOMAIN} email addresses can sign up."}), 400
    if len(name) < 2 or len(name) > 120:
        return jsonify({"error": "Please enter your full name."}), 400
    if len(password) < 8:
        return jsonify({"error": "Password must be at least 8 characters."}), 400
    cat = CATEGORIES.get(category)
    if not cat:
        return jsonify({"error": "Choose B.Tech, B.Pharma or MBA."}), 400
    if branch not in cat["branches"]:
        return jsonify({"error": "Choose a valid branch for your category."}), 400
    if not sec or len(sec) > 10:
        return jsonify({"error": "Please enter or select your section (sec)."}), 400
    if not 1 <= year <= cat["years"]:
        return jsonify({"error": f"Year must be between 1 and {cat['years']}."}), 400
    if User.query.filter_by(email=email).first():
        return jsonify({"error": "This email is already registered. Please log in."}), 409

    user = User(email=email, name=name, category=category, branch=branch, sec=sec, year=year,
                password_hash=generate_password_hash(password))
    db.session.add(user)
    db.session.commit()
    _start_session(user)
    return jsonify({"user": user.to_dict()}), 201


@auth_bp.post("/api/login")
def login():
    d = request.get_json(silent=True) or {}
    email = clean_email(d.get("email"))
    password = d.get("password") or ""
    admin_email = clean_email(os.environ.get("ADMIN_EMAIL"))

    if email != admin_email and not is_kiet_email(email):
        return jsonify({"error": f"Only @{ALLOWED_DOMAIN} email addresses can log in."}), 400
    user = User.query.filter_by(email=email).first()
    if not user or not check_password_hash(user.password_hash, password):
        return jsonify({"error": "Invalid email or password."}), 401   # same msg for both cases
    _start_session(user)
    return jsonify({"user": user.to_dict()})


@auth_bp.post("/api/logout")
def logout():
    session.clear()
    return jsonify({"ok": True})


@auth_bp.get("/api/me")
def me():
    user = current_user()
    if not user:
        return jsonify({"error": "Not logged in."}), 401
    return jsonify({"user": user.to_dict()})