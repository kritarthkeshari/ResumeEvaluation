"""Phase 4: entity extraction from labeled sections.
   4a: skills   |   4b: degrees, orgs, dates (report only)."""
import re
import spacy
from src.taxonomy import SKILLS

# ---- skills alias map (canonical + aliases -> canonical) ----
_ALIAS2CANON = {}
for _canon, _aliases in SKILLS.items():
    _ALIAS2CANON[_canon.lower()] = _canon
    for _a in _aliases:
        _ALIAS2CANON[_a.lower()] = _canon

# ---- degree patterns ----
_DEGREE_FULL = [
    "bachelor of technology", "bachelor of engineering", "bachelor of science",
    "bachelor of arts", "bachelor of commerce", "bachelor of computer applications",
    "bachelor of business administration",
    "master of technology", "master of engineering", "master of science",
    "master of arts", "master of commerce", "master of computer applications",
    "master of business administration", "doctor of philosophy",
]
_DEGREE_ABBR = r"^(B\.?Tech|M\.?Tech|B\.?E|M\.?E|B\.?Sc|M\.?Sc|B\.?A|M\.?A|B\.?Com|M\.?Com|BCA|MCA|MBA|BBA|Ph\.?D|B\.?S|M\.?S)$"

_YEAR = r"(?:19|20)\d{2}"
_MONTH = r"(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?"
_DATE = re.compile(rf"\b(?:{_MONTH}\s*{_YEAR}|{_YEAR})\b", re.I)

_NLP = None

def _nlp():
    """Load spaCy once; SKILL + DEGREE rules run BEFORE the statistical NER."""
    global _NLP
    if _NLP is None:
        nlp = spacy.load("en_core_web_md")
        ruler = nlp.add_pipe("entity_ruler", before="ner",
                             config={"phrase_matcher_attr": "LOWER", "overwrite_ents": False})
        patterns  = [{"label": "SKILL",  "pattern": s} for s in _ALIAS2CANON]
        patterns += [{"label": "DEGREE", "pattern": p} for p in _DEGREE_FULL]
        patterns += [{"label": "DEGREE", "pattern": [{"TEXT": {"REGEX": _DEGREE_ABBR}}]}]
        ruler.add_patterns(patterns)
        _NLP = nlp
    return _NLP

def _section_text(sections, keys):
    return "\n".join(l.text for k in keys if k in sections for l in sections[k])

def _dedupe(items):
    seen, out = set(), []
    for it in items:
        if it.lower() not in seen:
            seen.add(it.lower()); out.append(it)
    return out

# ---- 4a ----
def skills_in_text(text):
    """Canonical skills found in any string (reused for JD matching)."""
    doc = _nlp()(text)
    return {_ALIAS2CANON[e.text.lower()] for e in doc.ents
            if e.label_ == "SKILL" and e.text.lower() in _ALIAS2CANON}

def find_skills(sections):
    """Full-document scan → set of canonical skills (skills leak across sections)."""
    return skills_in_text(_section_text(sections, sections.keys()))

# ---- 4b ----
def find_degrees(sections):
    """Degrees from the education section (fall back to whole doc if absent)."""
    keys = ["education"] if "education" in sections else list(sections.keys())
    doc = _nlp()(_section_text(sections, keys))
    return _dedupe([e.text.strip() for e in doc.ents if e.label_ == "DEGREE"])

def find_orgs(sections):
    """ORGs by section. Per-line NER avoids cross-line blobs; stoplist drops obvious junk."""
    skill_forms = set(_ALIAS2CANON)
    STOP = {"cgpa", "gpa", "percentage", "computer science", "information technology"}
    def orgs_in(keys):
        found = []
        for k in keys:
            for l in sections.get(k, []):
                for e in _nlp()(l.text).ents:         # per line → no spans across \n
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