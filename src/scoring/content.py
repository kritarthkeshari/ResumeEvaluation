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


from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS as _EN_STOP

# Posting boilerplate stripped before extraction. Crucially removes recruiting verbs
# ("hiring"/"recruiting") that otherwise get mapped to the HR skill 'talent acquisition'
# and pollute a non-HR JD's requirements.
_JD_BOILERPLATE = re.compile(
    r"\bwe\s+are\s+hiring\b|\bwe'?re\s+hiring\b|\bnow\s+hiring\b|\bhiring\s+(?:for|an?)\b|"
    r"\bwe\s+are\s+looking\s+for\b|\bwe'?re\s+looking\s+for\b|\blooking\s+(?:for|to\s+hire)\b|"
    r"\bwe\s+are\s+seeking\b|\bseeking\b|\bjoin\s+our\s+team\b|\bjoin\s+us\b|"
    r"\broles?\s+and\s+responsibilities\b|\bkey\s+responsibilities\b|"
    r"\bresponsibilities\s+include\b|\bjob\s+description\b|"
    r"\babout\s+the\s+(?:role|company|team)\b|\b(?:the\s+)?ideal\s+candidate\b|"
    r"\bequal\s+opportunity\b|\bapply\s+now\b|\bhiring\b|\brecruiting\b",
    re.I)

# Hard stop: removed BEFORE building n-grams (kills prose gerunds and pure filler so
# phrases like "writing clean code" don't become keyphrases).
_JD_STOP = _EN_STOP | {
    "experience", "experiences", "work", "team", "teams", "ability", "able", "strong",
    "good", "excellent", "knowledge", "skill", "skills", "year", "years", "role",
    "roles", "responsibility", "responsibilities", "candidate", "candidates", "etc",
    "related", "various", "well", "plus", "must", "required", "require", "requirements",
    "preferred", "proficiency", "proficient", "familiarity", "familiar", "understanding",
    "hands", "new", "help", "field", "daily", "day", "business", "company", "job",
    "position", "opportunity", "environment", "world", "great", "high", "key", "part",
    "time", "full", "min", "max", "months", "month", "written", "verbal", "degree",
    "bachelor", "master", "relevant", "ideal", "join", "looking", "hiring", "seeking",
    # prose gerunds/verbs
    "writing", "building", "working", "developing", "creating", "managing", "ensuring",
    "providing", "supporting", "maintaining", "collaborating", "identifying", "driving",
    "delivering", "leveraging", "utilizing", "performing", "handling", "assisting",
    "preparing", "including", "using", "used",
}

# Generic nouns that are fine inside a phrase ("web applications") but too vague as a
# standalone requirement — dropped only when they'd appear as a lone unigram.
_GENERIC_UNI = {
    "code", "data", "applications", "application", "solutions", "solution", "projects",
    "project", "tools", "tool", "systems", "system", "technologies", "technology",
    "platform", "platforms", "processes", "process", "product", "products", "developer",
    "developers", "engineer", "engineers", "clean", "responsive", "stuff", "things",
}

_KW_TOKEN = re.compile(r"[a-zA-Z][a-zA-Z0-9+#./\-]*[a-zA-Z0-9+#]|[a-zA-Z]")


def _jd_keyphrases(jd_text, max_terms=18):
    """Salient JD requirement terms (unigrams + bigrams), extracted clause-by-clause so
    bigrams never span commas/newlines. Bigrams (more specific) rank first; lone generic
    words and words already inside a kept bigram are dropped. Captures requirements even
    when they aren't in our skill taxonomy (e.g. 'stakeholder management')."""
    from collections import Counter
    clauses = re.split(r"[\n,;:••|()\[\]]+|\.\s", jd_text)
    uni, bi = Counter(), Counter()
    for cl in clauses:
        toks = [t.lower() for t in _KW_TOKEN.findall(cl)]
        toks = [t for t in toks if t not in _JD_STOP and len(t) >= 3]
        for t in toks:
            uni[t] += 1
        for a, b in zip(toks, toks[1:]):
            bi[f"{a} {b}"] += 1
    terms, in_bigram = [], set()
    for ph, _ in bi.most_common():
        if len(terms) >= max_terms:
            break
        terms.append(ph)
        in_bigram.update(ph.split())
    for w, _ in uni.most_common():
        if len(terms) >= max_terms:
            break
        if w in in_bigram or w in _GENERIC_UNI:
            continue
        terms.append(w)
    return terms


def _term_in_resume(term, resume_low):
    """Is a JD keyphrase present in the resume? Word-boundary for a single word,
    substring for multiword / hyphenated phrases."""
    if " " in term or "-" in term:
        return term in resume_low
    return re.search(rf"\b{re.escape(term)}\b", resume_low) is not None


def _cosine(resume_text, jd_text):
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.metrics.pairwise import cosine_similarity
    try:
        m = TfidfVectorizer(stop_words="english").fit_transform([resume_text, jd_text])
        return float(cosine_similarity(m[0], m[1])[0][0])
    except ValueError:
        return 0.0


def _jd_alignment(sections, jd_text):
    """Robust JD match from three signals, combined into blend[0..1]:
       1. skill overlap  — canonical (alias-aware) skills the JD requires that the
          resume has. Precise; the strongest signal.
       2. keyphrase cov. — salient JD terms (incl. ones outside our taxonomy) present
          in the resume. Broad recall.
       3. TF-IDF cosine  — holistic text similarity.
    Returns a dict with the blend, each sub-signal, and matched/missing requirements."""
    resume_text = "\n".join(l.text for lines in sections.values() for l in lines)
    resume_low = resume_text.lower()
    resume_skills = find_skills(sections)              # union (alias-aware), not track-limited
    jd_clean = _JD_BOILERPLATE.sub(" ", jd_text)       # drop posting boilerplate first

    # 1) canonical skills required by the JD (union, so nothing is missed by track)
    jd_skills = skills_in_text(jd_clean)
    skill_matched = sorted(jd_skills & resume_skills)
    skill_missing = sorted(jd_skills - resume_skills)
    skill_overlap = (len(skill_matched) / len(jd_skills)) if jd_skills else None

    # 2) keyphrase coverage (skip terms already covered as canonical skills)
    jd_skill_lower = {s.lower() for s in jd_skills}
    kw_matched, kw_missing = [], []
    for t in _jd_keyphrases(jd_clean):
        if t.lower() in jd_skill_lower:
            continue
        (kw_matched if _term_in_resume(t, resume_low) else kw_missing).append(t)
    total_kw = len(kw_matched) + len(kw_missing)
    keyword_cov = (len(kw_matched) / total_kw) if total_kw else None

    # 3) holistic similarity
    cosine = _cosine(resume_text, jd_text)
    cos_stretched = min(cosine / 0.4, 1.0)             # TF-IDF cosine runs low on short pairs

    # weighted blend; reweight automatically when a signal is unavailable
    parts = [(cos_stretched, 0.20)]
    if skill_overlap is not None:
        parts.append((skill_overlap, 0.45))
    if keyword_cov is not None:
        parts.append((keyword_cov, 0.35))
    wsum = sum(w for _, w in parts)
    blend = sum(v * w for v, w in parts) / wsum if wsum else cos_stretched

    return {
        "blend": blend,
        "skill_overlap": skill_overlap,
        "keyword_cov": keyword_cov,
        "cosine": cosine,
        "matched": skill_matched + kw_matched,         # skills first (most important)
        "missing": skill_missing + kw_missing,
    }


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
        jd = _jd_alignment(sections, jd_text)
        blend, overlap, cosine = jd["blend"], jd["skill_overlap"], jd["cosine"]
        matched, missing = jd["matched"], jd["missing"]
        composite = 0.55 * standalone + 0.45 * blend
        details.update({"jd_used": True, "cosine": round(cosine, 3),
                        "jd_match": round(blend, 2),
                        "jd_matched": matched, "jd_missing": missing[:10],
                        "jd_skill_overlap": None if overlap is None else round(overlap, 2),
                        "jd_keyword_coverage": None if jd["keyword_cov"] is None
                                               else round(jd["keyword_cov"], 2)})
        n_req = len(matched) + len(missing)
        if n_req:
            align = (f"; JD match {blend*100:.0f}% — {len(matched)}/{n_req} "
                     f"requirements present (cosine {cosine:.2f})")
        else:
            align = f"; JD given but no clear requirements extracted (cosine {cosine:.2f})"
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
