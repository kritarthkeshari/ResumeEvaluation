"""Phase 5b: Structure — section completeness, heading usage, logical order.
Runs entirely off the Phase 3 segmenter. No new dependencies, no LLM.

Track-aware: the "backbone" a resume is expected to have differs by track.
A B.Tech resume is built around a skills stack and projects; an MBA resume is
built around work experience and leadership, with skills playing a smaller role.
Grading each against its own backbone makes the two tracks diverge here too.
"""
import re
from src.scoring.common import SubScore, BANDS
from src.taxonomy import normalize_track

# Languages that are near-universal for Indian applicants — listing them is filler.
_FILLER_LANGS = ("english", "hindi")
# Words that appear in a Languages section but aren't language names (proficiency
# descriptors, the header, connectors). Used to tell "English, Hindi" (filler) apart
# from "English, Hindi, French" (has a genuine extra language -> leave it alone).
_LANG_STOP = {
    "languages", "language", "native", "mother", "tongue", "fluent", "fluency",
    "professional", "proficient", "proficiency", "working", "knowledge",
    "elementary", "basic", "intermediate", "advanced", "beginner", "read",
    "write", "written", "speak", "spoken", "verbal", "reading", "writing",
    "speaking", "and", "bilingual", "multilingual", "level", "limited", "full",
}


def _filler_languages(sections):
    """Return the filler languages (English/Hindi) listed under a Languages section,
    but ONLY when no other language is present. If a genuine extra language is listed,
    the section has value and nothing is flagged (per spec: don't penalize then)."""
    if "languages" not in sections:
        return []
    text = " ".join(l.text for l in sections["languages"]).lower()
    found = [lang.capitalize() for lang in _FILLER_LANGS
             if re.search(rf"\b{lang}\b", text)]
    if not found:
        return []
    # Strip English/Hindi + descriptor words; anything word-like left over is treated
    # as another (valuable) language -> don't flag, don't penalize.
    leftover = re.sub(r"\b(?:english|hindi)\b", " ", text)
    tokens = re.findall(r"[a-z]{3,}", leftover)
    if any(t not in _LANG_STOP for t in tokens):
        return []
    return found


# ---- timeline / chronology ----------------------------------------------------
# Sections that are expected to carry a timeline (dates). "Internship" lands in the
# experience section; projects and education are dated too.
_DATED_SECTIONS = ("experience", "projects", "education")
_MONTHS = {m: i for i, m in enumerate(
    ("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"),
    start=1)}
_MONYEAR = re.compile(r"\b(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?\s*,?\s*((?:19|20)\d{2})\b", re.I)
_YEAR = re.compile(r"\b((?:19|20)\d{2})\b")
_PRESENT = re.compile(r"\b(?:present|current|ongoing)\b|till\s*date", re.I)
_RANGE = re.compile(r"[-–—]|\bto\b", re.I)
_SENTINEL_PRESENT = 9999 * 12                    # 'Present' sorts as the newest date


def _line_date_value(text):
    """Latest comparable date on a line as (year*12+month), or None if no date.
    'Present'/'Current'/'Ongoing' alongside a date counts as the newest date."""
    vals = []
    for m in _MONYEAR.finditer(text):
        vals.append(int(m.group(2)) * 12 + _MONTHS[m.group(1)[:3].lower()])
    for y in _YEAR.finditer(_MONYEAR.sub(" ", text)):   # lone years not inside a month-year
        vals.append(int(y.group(1)) * 12 + 6)
    if not vals:
        return None
    if _PRESENT.search(text):
        vals.append(_SENTINEL_PRESENT)
    return max(vals)


def _entry_date(text):
    """Representative date for an entry HEADER line (not prose bullets). A month+year,
    a dated range, or 'date – Present' qualifies strongly; a lone year only on a short,
    header-like line — this keeps stray years inside bullet text from being mistaken
    for entries."""
    years = _YEAR.findall(text)
    strong = (bool(_MONYEAR.search(text))
              or (bool(_PRESENT.search(text)) and bool(years))
              or (len(years) >= 2 and bool(_RANGE.search(text))))
    short = len(re.findall(r"[A-Za-z']+", text)) <= 12
    if not (strong or (years and short)):
        return None
    return _line_date_value(text)


def _chronology(sections):
    """Per-section timeline check (each section judged on its own):
       - undated: a date-expected section that carries no date at all.
       - out-of-order: entry dates within the section aren't newest-first."""
    undated, bad_order = [], []
    for key in _DATED_SECTIONS:
        if key not in sections:
            continue
        lines = sections[key]
        if not any(_line_date_value(l.text) is not None for l in lines):
            undated.append(key)
            continue
        seq = [v for v in (_entry_date(l.text) for l in lines) if v is not None]
        if len(seq) >= 2 and any(b > a for a, b in zip(seq, seq[1:])):
            bad_order.append(key)                 # a later entry is newer than an earlier one
    return undated, bad_order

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

    # Listing only near-universal languages (English/Hindi) is filler on an Indian
    # resume — drop a band. Skipped when a genuine extra language is also listed.
    filler_langs = _filler_languages(sections)
    if filler_langs:
        sc = max(1, sc - 1)

    # Timeline: date-expected sections must carry dates AND run newest-first (checked
    # within each section on its own). Missing dates and wrong order each cost a band.
    undated_secs, bad_order_secs = _chronology(sections)
    chrono_penalty = (1 if undated_secs else 0) + (1 if bad_order_secs else 0)
    if chrono_penalty:
        sc = max(1, sc - chrono_penalty)

    missing = [_BACKBONE_LABEL[track][i]
               for i, group in enumerate(_BACKBONE[track])
               if not any(k in keys for k in group)]

    reason = (f"{n_named} sections with clear headings; backbone {comp_hits}/3 present"
              + (f", missing: {missing}" if missing else "")
              + (f"; {violations} out-of-order section(s)" if violations else "; logical order")
              + (f"; {n_other} unrecognized heading(s)" if n_other else "")
              + (f"; Languages section lists only {', '.join(filler_langs)} (filler)"
                 if filler_langs else "")
              + (f"; no timeline in {', '.join(undated_secs)}" if undated_secs else "")
              + (f"; {', '.join(bad_order_secs)} not newest-first" if bad_order_secs else ""))

    return SubScore("Structure", sc, BANDS[sc], reason,
                    {"track": track, "completeness": round(comp, 2),
                     "headings": round(head, 2), "order": round(order, 2),
                     "composite": round(composite, 2),
                     "named_sections": n_named, "backbone_hits": comp_hits,
                     "missing": missing, "filler_languages": filler_langs,
                     "undated_sections": undated_secs, "chrono_issues": bad_order_secs})
