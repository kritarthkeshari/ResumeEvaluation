"""Phase 5c: Relevant Content — technical skills, high-value sections, and
optional job-description alignment. Classical NLP (TF-IDF + taxonomy), no LLM.
Scores standalone by default; layers in JD alignment when a JD is supplied."""
import re
from src.scoring.common import SubScore, BANDS
from src.extract import find_skills, skills_in_text

_HIGH_VALUE = {                       # rubric names these: projects, internships, certifications, achievements
    "experience":     "experience/internships",
    "projects":       "projects",
    "certifications": "certifications",
    "achievements":   "achievements",
}

def _depth_words(sections):
    words = 0
    for k in ("experience", "projects", "achievements"):
        for l in sections.get(k, []):
            words += len(re.findall(r"[A-Za-z']+", l.text))
    return words

def _jd_alignment(sections, jd_text, have):
    """(blend[0..1], overlap|None, cosine, matched, missing) from a JD."""
    jd_skills = skills_in_text(jd_text)
    matched = sorted(jd_skills & have)
    missing = sorted(jd_skills - have)
    overlap = (len(matched) / len(jd_skills)) if jd_skills else None

    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.metrics.pairwise import cosine_similarity
    resume_text = "\n".join(l.text for lines in sections.values() for l in lines)
    try:
        m = TfidfVectorizer(stop_words="english").fit_transform([resume_text, jd_text])
        cosine = float(cosine_similarity(m[0], m[1])[0][0])
    except ValueError:
        cosine = 0.0

    stretched = min(cosine / 0.4, 1.0)                 # TF-IDF cosine compresses low; stretch it
    blend = stretched if overlap is None else 0.7 * overlap + 0.3 * stretched
    return blend, overlap, cosine, matched, missing

def score(sections, jd_text=None):
    keys = list(sections.keys())
    have = find_skills(sections)
    n_skills = len(have)

    rich = min(n_skills / 12, 1.0)                      # saturating: 12+ distinct skills = full
    present = [label for k, label in _HIGH_VALUE.items() if k in keys]
    sect = min(len(present) / 3, 1.0)                   # 3 of 4 high-value sections = full
    depth_words = _depth_words(sections)
    depth = min(depth_words / 80, 1.0)                  # ~80+ words of substance = full

    standalone = 0.45 * rich + 0.35 * sect + 0.20 * depth
    details = {"skills": n_skills, "high_value_sections": present,
               "depth_words": depth_words, "standalone": round(standalone, 2)}

    if jd_text:
        blend, overlap, cosine, matched, missing = _jd_alignment(sections, jd_text, have)
        composite = 0.55 * standalone + 0.45 * blend
        details.update({"jd_used": True, "cosine": round(cosine, 3),
                        "jd_matched": matched, "jd_missing": missing[:10],
                        "jd_skill_overlap": None if overlap is None else round(overlap, 2)})
        if overlap is None:
            align = f"; JD given but no known skills found in it (cosine {cosine:.2f})"
        else:
            align = (f"; JD alignment: {len(matched)}/{len(matched)+len(missing)} "
                     f"JD skills matched (cosine {cosine:.2f})")
    else:
        composite = standalone
        details["jd_used"] = False
        align = "; no JD provided — role tailoring not assessed"

    if   composite >= 0.85: sc = 5
    elif composite >= 0.65: sc = 4
    elif composite >= 0.45: sc = 3
    else:                   sc = 2

    if n_skills == 0 or not present:                    # no skills + no substance => can't be relevant
        sc = min(sc, 2)

    reason = (f"{n_skills} technical skills; high-value sections: "
              f"{present or 'none'}; {depth_words} words of substance" + align)
    return SubScore("Relevant Content", sc, BANDS[sc], reason, details)