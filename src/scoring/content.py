"""Phase 5c: Relevant Content — technical/functional skills, high-value sections,
measurable impact, action-verb strength, and optional job-description alignment.
Classical NLP (TF-IDF + taxonomy + rule signals), no LLM.

Track-aware: the skill vocabulary, saturation point, and signal weighting all
differ between B.Tech and MBA, so the same resume scored on the wrong track
loses its skill credit and lands lower — exactly as it should.
"""
import re
from src.scoring.common import SubScore, BANDS
from src.extract import find_skills, skills_in_text, find_degrees
from src.taxonomy import normalize_track, SOFT_SKILLS

_OTHER = {"btech": "mba", "mba": "btech"}

# Degree -> track signal. The qualification itself is the single most reliable
# indicator of which track a resume belongs to (a BBA/MBA is a management student,
# a B.Tech/BE is an engineering one), so it reinforces the skill-based track fit.
_DEG_BTECH = re.compile(
    r"b\.?\s?tech|m\.?\s?tech|b\.?\s?e\b|m\.?\s?e\b|bca|mca|"
    r"bachelor of technology|master of technology|bachelor of engineering|"
    r"master of engineering|computer applications|information technology", re.I)
_DEG_MBA = re.compile(
    r"\bmba\b|\bbba\b|\bbms\b|\bpgdm\b|\bpgp\b|\bpgpm\b|b\.?\s?com|m\.?\s?com|"
    r"bachelor of business|master of business|bachelor of commerce|"
    r"master of commerce|diploma in management|business administration", re.I)


def _degree_signal(sections):
    """(btech-degree hits, mba-degree hits) from the detected qualifications."""
    text = " ".join(find_degrees(sections))
    return len(_DEG_BTECH.findall(text)), len(_DEG_MBA.findall(text))

# high-value sections per track (rubric: projects, internships, certifications, achievements).
_HIGH_VALUE_BTECH = {
    "experience":     "experience/internships",
    "projects":       "projects",
    "certifications": "certifications",
    "achievements":   "achievements",
}
_HIGH_VALUE_MBA = {
    "experience":     "work experience/internships",
    "projects":       "projects/live projects",
    "certifications": "certifications",
    "achievements":   "achievements/leadership",
    "summary":        "professional summary",
}
_HIGH_VALUE = {"btech": _HIGH_VALUE_BTECH, "mba": _HIGH_VALUE_MBA}

# how many distinct in-track DOMAIN skills count as a "rich" resume (saturation point).
# Domain-only (soft skills excluded), so the bar is a bit lower than the raw count.
_SKILL_SATURATION = {"btech": 10, "mba": 9}

# per-track blend weights over [rich, sect, depth, impact, verbs].
# Quantified impact is the strongest signal of a top resume, so it carries real
# weight on both tracks (heavier on MBA). Skills alone no longer buy a top score.
_WEIGHTS = {
    "btech": (0.34, 0.16, 0.12, 0.26, 0.12),
    "mba":   (0.26, 0.16, 0.12, 0.34, 0.12),
}

_SUBSTANCE_KEYS = ("experience", "projects", "achievements", "summary")

# a measurable result: a percentage, money, a multiplier, or a quantified noun.
_IMPACT = re.compile(
    r"\d+(?:\.\d+)?\s*%"                                   # 35%
    r"|[₹$€£]\s?\d"                                        # ₹5, $1
    r"|\b(?:inr|usd|rs)\b"                                 # INR / Rs
    r"|\b\d+(?:\.\d+)?\s*(?:x|k|m|bn|mn|cr|crore|crores|lakh|lakhs|"
    r"million|billion|thousand)\b"                         # 3x, 10k, 2 crore
    r"|\b\d+\+?\s*(?:users|customers|clients|students|members|people|"
    r"employees|projects|teams|hours|days|weeks|months|years|"
    r"countries|cities|stores|accounts|leads|orders|transactions)\b"
    r"|\b\d{3,}\b",                                        # any 3+ digit figure
    re.I,
)

# strong resume action verbs (lead the bullet with a result-oriented verb).
_ACTION_VERBS = {
    "led", "built", "developed", "designed", "implemented", "managed", "created",
    "analyzed", "analysed", "improved", "increased", "reduced", "launched",
    "delivered", "drove", "spearheaded", "optimized", "optimised", "coordinated",
    "executed", "achieved", "negotiated", "forecasted", "automated", "engineered",
    "architected", "deployed", "streamlined", "scaled", "generated", "boosted",
    "cut", "grew", "founded", "established", "owned", "headed", "directed",
    "mentored", "trained", "conducted", "researched", "modelled", "modeled",
    "secured", "won", "ranked", "awarded", "presented", "pitched", "raised",
    "closed", "acquired", "retained", "integrated", "migrated", "shipped",
    "collaborated", "orchestrated", "overhauled", "transformed", "accelerated",
}


def _bullet_lines(sections):
    """Content-bearing lines from the substance sections (short labels dropped)."""
    out = []
    for k in _SUBSTANCE_KEYS:
        for l in sections.get(k, []):
            txt = l.text.strip()
            if len(re.findall(r"[A-Za-z']+", txt)) >= 3:      # ignore headings/one-word lines
                out.append(txt)
    return out


def _depth_words(sections):
    words = 0
    for k in ("experience", "projects", "achievements"):
        for l in sections.get(k, []):
            words += len(re.findall(r"[A-Za-z']+", l.text))
    return words


def _impact_ratio(bullets):
    if not bullets:
        return 0.0, 0
    hit = sum(1 for b in bullets if _IMPACT.search(b))
    return hit / len(bullets), hit


def _verb_coverage(bullets):
    """Share of bullets that open with (or near-open with) a strong action verb."""
    if not bullets:
        return 0.0
    hits = 0
    for b in bullets:
        head = re.findall(r"[A-Za-z']+", b.lower())[:2]       # allow a leading adverb/pronoun
        if any(w in _ACTION_VERBS for w in head):
            hits += 1
    return hits / len(bullets)


def _jd_alignment(sections, jd_text, have, track):
    """(blend[0..1], overlap|None, cosine, matched, missing) from a JD."""
    jd_skills = skills_in_text(jd_text, track)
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


def score(sections, jd_text=None, track="btech"):
    track = normalize_track(track)
    high_value = _HIGH_VALUE[track]
    saturation = _SKILL_SATURATION[track]
    w_rich, w_sect, w_depth, w_impact, w_verbs = _WEIGHTS[track]

    keys = list(sections.keys())
    have = find_skills(sections, track)
    have_other = find_skills(sections, _OTHER[track])

    # Split what was found into DOMAIN skills (the real track differentiators) and
    # universal SOFT skills (communication, leadership...). Richness rides on domain.
    domain = {s for s in have if s not in SOFT_SKILLS}
    soft   = have - domain
    domain_other = {s for s in have_other if s not in SOFT_SKILLS}
    n_skills, n_domain, n_soft = len(have), len(domain), len(soft)

    # Track-fit: which track does this resume actually lean toward? Combine the
    # domain-skill balance with the degree signal (each degree hit ~= 2 skills).
    # A B.Tech resume (11 vs 4 domain skills, a B.Tech degree) scored on MBA gets
    # fit < 0.5 and is scaled down; a BBA resume scored on B.Tech likewise.
    deg_bt, deg_mba = _degree_signal(sections)
    deg_track = deg_bt if track == "btech" else deg_mba
    deg_other = deg_mba if track == "btech" else deg_bt
    aff_track = n_domain + 2.0 * deg_track
    aff_other = len(domain_other) + 2.0 * deg_other
    denom = aff_track + aff_other
    fit = (aff_track / denom) if denom else 0.5
    fit_factor = min(0.35 + 1.15 * fit, 1.05)           # off-track clearly penalized, on-track neutral/slight boost

    bullets = _bullet_lines(sections)
    # domain skills drive richness; soft skills add only a small, capped bonus
    rich = min(n_domain / saturation + 0.04 * n_soft, 1.0)
    present = [label for k, label in high_value.items() if k in keys]
    sect = min(len(present) / 3, 1.0)                   # 3 high-value sections = full
    depth_words = _depth_words(sections)
    depth = min(depth_words / 110, 1.0)                 # ~110+ words of substance = full (strict)
    impact, n_impact = _impact_ratio(bullets)
    verbs = _verb_coverage(bullets)

    raw = (w_rich * rich + w_sect * sect + w_depth * depth
           + w_impact * impact + w_verbs * verbs)
    standalone = raw * fit_factor                        # apply track fit
    details = {"track": track, "skills": n_skills, "domain_skills": n_domain,
               "soft_skills": n_soft, "skills_found": sorted(have)[:25],
               "off_track_domain": len(domain_other), "track_fit": round(fit, 2),
               "degree_signal": {"btech": deg_bt, "mba": deg_mba},
               "high_value_sections": present, "depth_words": depth_words,
               "impact_bullets": n_impact, "bullet_lines": len(bullets),
               "impact_ratio": round(impact, 2), "verb_coverage": round(verbs, 2),
               "standalone": round(standalone, 2)}

    if jd_text:
        blend, overlap, cosine, matched, missing = _jd_alignment(sections, jd_text, have, track)
        composite = 0.55 * standalone + 0.45 * blend
        details.update({"jd_used": True, "cosine": round(cosine, 3),
                        "jd_matched": matched, "jd_missing": missing[:10],
                        "jd_skill_overlap": None if overlap is None else round(overlap, 2)})
        if overlap is None:
            align = f"; JD given but no known {track} skills found in it (cosine {cosine:.2f})"
        else:
            align = (f"; JD alignment: {len(matched)}/{len(matched)+len(missing)} "
                     f"JD skills matched (cosine {cosine:.2f})")
    else:
        composite = standalone
        details["jd_used"] = False
        align = "; no JD provided - role tailoring not assessed"

    # strict banding — full 1-5 range (top stays demanding; floor set so a correct
    # track lean with some substance clears a 2 while an off-track resume stays at 1)
    if   composite >= 0.80: sc = 5
    elif composite >= 0.60: sc = 4
    elif composite >= 0.42: sc = 3
    elif composite >= 0.18: sc = 2
    else:                   sc = 1

    # --- excellence gates: a top content score has to EARN it ---
    # 1. Quantified impact is the hallmark of a strong resume. Without it, content
    #    cannot be "Excellent"; with almost none, it cannot exceed "Satisfactory".
    if   impact < 0.10: sc = min(sc, 3)
    elif impact < 0.22: sc = min(sc, 4)
    # 2. Substance: naming many skills but describing little is keyword-stuffing.
    if depth_words < 60: sc = min(sc, 3)

    # hard caps: judged on DOMAIN skills, since soft skills don't make a resume on-track
    if n_domain == 0 and not present:
        sc = 1
    elif n_domain == 0 or not present:
        sc = min(sc, 2)
    elif n_domain <= 2 and impact == 0:                 # thin domain stack, nothing measurable
        sc = min(sc, 2)

    lean = ""
    if denom and fit < 0.4:
        lean = f" [leans {_OTHER[track]} — {len(domain_other)} {_OTHER[track]} vs {n_domain} {track} domain skills]"
    reason = (f"{n_domain} {track} domain skills (+{n_soft} soft); "
              f"high-value sections: {present or 'none'}; "
              f"{n_impact}/{len(bullets)} bullets quantified; "
              f"{depth_words} words of substance" + lean + align)
    return SubScore("Relevant Content", sc, BANDS[sc], reason, details)
