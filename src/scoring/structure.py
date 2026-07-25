"""Phase 5b: Structure — section completeness, heading usage, logical order.
Runs entirely off the Phase 3 segmenter. No new dependencies, no LLM."""
from src.scoring.common import SubScore, BANDS

_EXPERIENCE_LIKE = ("experience", "projects", "achievements")

# coarse ordering zones: 0 = top, 1 = body (any internal order), 2 = footer
_ZONE = {
    "_preamble": 0, "links": 0, "summary": 0,
    "skills": 1, "experience": 1, "projects": 1,
    "education": 1, "certifications": 1, "achievements": 1,
    "languages": 2, "interests": 2, "volunteer": 2,
}

def _completeness(keys):
    hits = sum([
        "education" in keys,
        "skills" in keys,
        any(k in keys for k in _EXPERIENCE_LIKE),
    ])
    return hits / 3, hits

def _headings(sections):
    named  = [k for k in sections if k != "_preamble" and not k.startswith("other:")]
    others = [k for k in sections if k.startswith("other:")]
    base = {0: 0.2, 1: 0.2, 2: 0.5, 3: 0.7, 4: 0.85}.get(len(named), 1.0)
    base -= 0.1 * len(others)                     # unrecognized header-shaped lines = messy
    if len(sections.get("_preamble", [])) > 6:    # bloated contact block => headers under-detected
        base -= 0.2
    return max(0.0, min(1.0, base)), len(named), len(others)

def _order(sections):
    zones = [_ZONE[k[6:]] if k.startswith("other:") else _ZONE.get(k, 1) for k in sections]
    violations = sum(1 for a, b in zip(zones, zones[1:]) if b < a)   # earlier zone appears later
    return max(0.0, 1.0 - 0.25 * violations), violations

def score(sections):
    keys = list(sections.keys())
    comp, comp_hits   = _completeness(keys)
    head, n_named, n_other = _headings(sections)
    order, violations = _order(sections)

    composite = 0.45 * comp + 0.30 * head + 0.25 * order
    if   composite >= 0.90: sc = 5
    elif composite >= 0.75: sc = 4
    elif composite >= 0.55: sc = 3
    else:                   sc = 2

    if not ("education" in keys and "skills" in keys):   # missing a backbone section
        sc = min(sc, 3)
    if comp_hits <= 1:
        sc = min(sc, 2)

    missing = [s for s in ("education", "skills") if s not in keys]
    if not any(k in keys for k in _EXPERIENCE_LIKE):
        missing.append("experience/projects")

    reason = (f"{n_named} sections with clear headings; backbone {comp_hits}/3 present"
              + (f", missing: {missing}" if missing else "")
              + (f"; {violations} out-of-order section(s)" if violations else "; logical order")
              + (f"; {n_other} unrecognized heading(s)" if n_other else ""))

    return SubScore("Structure", sc, BANDS[sc], reason,
                    {"completeness": round(comp, 2), "headings": round(head, 2),
                     "order": round(order, 2), "composite": round(composite, 2),
                     "named_sections": n_named, "missing": missing})