"""Phase 5b: Structure — section completeness, heading usage, logical order.
Runs entirely off the Phase 3 segmenter. No new dependencies, no LLM.

Track-aware: the "backbone" a resume is expected to have differs by track.
A B.Tech resume is built around a skills stack and projects; an MBA resume is
built around work experience and leadership, with skills playing a smaller role.
Grading each against its own backbone makes the two tracks diverge here too.
"""
from src.scoring.common import SubScore, BANDS
from src.taxonomy import normalize_track

# coarse ordering zones: 0 = top, 1 = body (any internal order), 2 = footer
_ZONE = {
    "_preamble": 0, "links": 0, "summary": 0,
    "skills": 1, "experience": 1, "projects": 1,
    "education": 1, "certifications": 1, "achievements": 1,
    "languages": 2, "interests": 2, "volunteer": 2,
}

# Each backbone item is a tuple of acceptable section keys (any one satisfies it).
_BACKBONE = {
    "btech": [
        ("education",),
        ("skills",),
        ("experience", "projects"),             # hands-on work, in either form
    ],
    "mba": [
        ("education",),
        ("experience",),                         # work-ex is non-negotiable for MBA
        ("achievements", "summary", "projects"),  # leadership / PoR / summary / live projects
    ],
}

# what a missing backbone item is called in the feedback
_BACKBONE_LABEL = {
    "btech": ["education", "skills", "experience/projects"],
    "mba":   ["education", "work experience", "leadership/achievements"],
}


def _completeness(keys, track):
    backbone = _BACKBONE[track]
    hits = sum(1 for group in backbone if any(k in keys for k in group))
    return hits / len(backbone), hits


def _headings(sections):
    named  = [k for k in sections if k != "_preamble" and not k.startswith("other:")]
    others = [k for k in sections if k.startswith("other:")]
    base = {0: 0.1, 1: 0.2, 2: 0.45, 3: 0.65, 4: 0.82}.get(len(named), 1.0)
    base -= 0.12 * len(others)                    # unrecognized header-shaped lines = messy
    if len(sections.get("_preamble", [])) > 6:    # bloated contact block => headers under-detected
        base -= 0.2
    return max(0.0, min(1.0, base)), len(named), len(others)


def _order(sections):
    zones = [_ZONE.get(k[6:] if k.startswith("other:") else k, 1) for k in sections]
    violations = sum(1 for a, b in zip(zones, zones[1:]) if b < a)   # earlier zone appears later
    return max(0.0, 1.0 - 0.25 * violations), violations


def score(sections, track="btech"):
    track = normalize_track(track)
    keys = list(sections.keys())
    comp, comp_hits   = _completeness(keys, track)
    head, n_named, n_other = _headings(sections)
    order, violations = _order(sections)

    composite = 0.45 * comp + 0.30 * head + 0.25 * order
    # strict banding — full 1-5 range
    if   composite >= 0.95: sc = 5
    elif composite >= 0.75: sc = 4
    elif composite >= 0.55: sc = 3
    elif composite >= 0.38: sc = 2
    else:                   sc = 1

    # a 5 means a genuinely complete, cleanly-headed, well-ordered resume:
    # full backbone, clean heading detection, logical order, enough named sections
    # and no stray unrecognized headings. Merely having the backbone tops out at 4.
    if sc == 5 and not (comp >= 0.999 and head >= 0.9 and order >= 0.999
                        and n_named >= 5 and n_other == 0):
        sc = 4

    # hard caps tied to the track's backbone
    if comp_hits <= 1:
        sc = min(sc, 2)
    if comp_hits == 0:
        sc = 1
    if n_named <= 1:                               # effectively no detected section structure
        sc = min(sc, 2)

    missing = [_BACKBONE_LABEL[track][i]
               for i, group in enumerate(_BACKBONE[track])
               if not any(k in keys for k in group)]

    reason = (f"{n_named} sections with clear headings; backbone {comp_hits}/3 present"
              + (f", missing: {missing}" if missing else "")
              + (f"; {violations} out-of-order section(s)" if violations else "; logical order")
              + (f"; {n_other} unrecognized heading(s)" if n_other else ""))

    return SubScore("Structure", sc, BANDS[sc], reason,
                    {"track": track, "completeness": round(comp, 2),
                     "headings": round(head, 2), "order": round(order, 2),
                     "composite": round(composite, 2),
                     "named_sections": n_named, "backbone_hits": comp_hits,
                     "missing": missing})
