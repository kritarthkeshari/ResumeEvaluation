"""Phase 4: entity extraction from labeled sections.
   4a: skills   |   4b: degrees, orgs, dates (report only)."""
import re
from functools import lru_cache
import spacy
from src.taxonomy import ALL_SKILLS, TAXONOMIES, normalize_track

# ---- skills alias map (canonical + aliases -> canonical) ----
# Built from the UNION of every track so the ruler can detect any skill;
# per-track *counting* is done by filtering against _TRACK_CANON below.
_ALIAS2CANON = {}
for _canon, _aliases in ALL_SKILLS.items():
    _ALIAS2CANON[_canon.lower()] = _canon
    for _a in _aliases:
        _ALIAS2CANON[_a.lower()] = _canon

# canonical skills that belong to each track (lowercased for comparison)
_TRACK_CANON = {t: {c.lower() for c in tax} for t, tax in TAXONOMIES.items()}

# ---- degree patterns ----
_DEGREE_FULL = [
    "bachelor of technology", "bachelor of engineering", "bachelor of science",
    "bachelor of arts", "bachelor of commerce", "bachelor of computer applications",
    "bachelor of business administration",
    "master of technology", "master of engineering", "master of science",
    "master of arts", "master of commerce", "master of computer applications",
    "master of business administration", "doctor of philosophy",
    "post graduate diploma in management", "postgraduate diploma in management",
    "post graduate programme in management", "executive mba",
]
_DEGREE_ABBR = r"^(B\.?Tech|M\.?Tech|B\.?E|M\.?E|B\.?Sc|M\.?Sc|B\.?A|M\.?A|B\.?Com|M\.?Com|BCA|MCA|MBA|BBA|BMS|PGDM|PGP|PGPM|Ph\.?D|B\.?S|M\.?S)$"

_YEAR = r"(?:19|20)\d{2}"
_MONTH = r"(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?"
_DATE = re.compile(rf"\b(?:{_MONTH}\s*{_YEAR}|{_YEAR})\b", re.I)

_NLP = None
_NLP_FULL = None

# Prefer the small model (low memory — good for free-tier hosting); fall back to
# the medium model when that's what's installed locally.
_MODEL_PREFERENCE = ("en_core_web_sm", "en_core_web_md")

# Components the SCORING path never reads. Skills and degrees are produced by the
# rule-based entity_ruler, so dropping these leaves scoring byte-for-byte identical
# while making the NLP pass ~25x faster and far lighter in memory.
_UNUSED_PIPES = ["tagger", "parser", "lemmatizer", "attribute_ruler",
                 "ner", "tok2vec", "morphologizer", "senter"]


def _load_spacy(exclude=()):
    last_err = None
    for name in _MODEL_PREFERENCE:
        try:
            return spacy.load(name, exclude=list(exclude))
        except (OSError, IOError) as e:
            last_err = e
    raise OSError(
        "No spaCy English model found. Install one with "
        "`python -m spacy download en_core_web_sm`."
    ) from last_err


def _ruler_patterns():
    patterns  = [{"label": "SKILL",  "pattern": s} for s in _ALIAS2CANON]
    patterns += [{"label": "DEGREE", "pattern": p} for p in _DEGREE_FULL]
    patterns += [{"label": "DEGREE", "pattern": [{"TEXT": {"REGEX": _DEGREE_ABBR}}]}]
    return patterns


def _nlp():
    """Slim pipeline (tokenizer + entity_ruler only) used by all scoring.
    SKILL + DEGREE entities are rule-based, so the output matches the full model."""
    global _NLP
    if _NLP is None:
        nlp = _load_spacy(exclude=_UNUSED_PIPES)
        ruler = nlp.add_pipe("entity_ruler",
                             config={"phrase_matcher_attr": "LOWER", "overwrite_ents": False})
        ruler.add_patterns(_ruler_patterns())
        _NLP = nlp
    return _NLP


def _nlp_full():
    """Full pipeline incl. statistical NER. Only find_orgs() (report-only, in
    run_extract.py) needs ORG spans — the scoring path never calls this."""
    global _NLP_FULL
    if _NLP_FULL is None:
        nlp = _load_spacy()
        ruler = nlp.add_pipe("entity_ruler", before="ner",
                             config={"phrase_matcher_attr": "LOWER", "overwrite_ents": False})
        ruler.add_patterns(_ruler_patterns())
        _NLP_FULL = nlp
    return _NLP_FULL


# ---- cached raw extraction (dedupes repeated NLP over the same text per request) ----
@lru_cache(maxsize=256)
def _skills_raw(text):
    doc = _nlp()(text)
    return frozenset(_ALIAS2CANON[e.text.lower()] for e in doc.ents
                     if e.label_ == "SKILL" and e.text.lower() in _ALIAS2CANON)


@lru_cache(maxsize=256)
def _degrees_raw(text):
    doc = _nlp()(text)
    return tuple(_dedupe([e.text.strip() for e in doc.ents if e.label_ == "DEGREE"]))

def _section_text(sections, keys):
    return "\n".join(l.text for k in keys if k in sections for l in sections[k])

def _dedupe(items):
    seen, out = set(), []
    for it in items:
        if it.lower() not in seen:
            seen.add(it.lower()); out.append(it)
    return out

# ---- 4a ----
def skills_in_text(text, track=None):
    """Canonical skills found in any string (reused for JD matching).

    If `track` is given, only skills belonging to that track are returned; otherwise
    skills from every track are returned (the raw union)."""
    found = _skills_raw(text)
    if track is None:
        return set(found)
    allowed = _TRACK_CANON[normalize_track(track)]
    return {s for s in found if s.lower() in allowed}

def find_skills(sections, track=None):
    """Full-document scan → set of canonical skills (skills leak across sections).

    Pass `track` ("btech"/"mba") to restrict the result to that track's vocabulary."""
    return skills_in_text(_section_text(sections, sections.keys()), track)

# ---- 4b ----
def find_degrees(sections):
    """Degrees from the education section (fall back to whole doc if absent)."""
    keys = ["education"] if "education" in sections else list(sections.keys())
    return list(_degrees_raw(_section_text(sections, keys)))

def find_orgs(sections):
    """ORGs by section. Per-line NER avoids cross-line blobs; stoplist drops obvious junk."""
    skill_forms = set(_ALIAS2CANON)
    STOP = {"cgpa", "gpa", "percentage", "computer science", "information technology"}
    def orgs_in(keys):
        found = []
        for k in keys:
            for l in sections.get(k, []):
                for e in _nlp_full()(l.text).ents:    # per line → no spans across \n (needs NER)
                    t = e.text.strip()
                    if (e.label_ == "ORG" and t.lower() not in skill_forms
                            and t.lower() not in STOP):
                        found.append(t)
        return _dedupe(found)
    return {"institutions": orgs_in(["education"]),
            "employers":    orgs_in(["experience"])}

def find_dates(sections):
    """Light date/year detector for the report (no duration math)."""
    return _dedupe([m.group(0) for m in _DATE.finditer(_section_text(sections, sections.keys()))])

def find_cgpa(sections):
    """Grab CGPA/GPA/percentage from the education section, if present."""
    text = _section_text(sections, ["education"] if "education" in sections else sections.keys())
    m = re.search(r"(?:C?GPA|percentage)\s*[:\-]?\s*(\d{1,2}(?:\.\d{1,2})?%?)", text, re.I)
    return m.group(1) if m else None