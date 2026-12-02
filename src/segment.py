"""Phase 3: label lines into resume sections via header detection."""
import re
from collections import Counter, defaultdict
from rapidfuzz import fuzz

# canonical section -> the many ways people write that header
SECTION_SYNONYMS = {
    "summary":        ["summary", "professional summary", "profile", "about me", "objective", "career objective", "about", "executive summary"],
    "experience":     ["experience", "work experience", "professional experience", "employment history", "work history", "internship", "internships",
                        "work ex", "summer internship", "live projects", "industry experience", "managerial experience"],
    "education":      ["education", "academic background", "qualifications", "academic qualifications", "educational background", "academic profile"],
    "skills":         ["skills", "technical skills", "core competencies", "key skills", "technologies", "areas of expertise", "functional skills", "domain expertise"],
    "projects":       ["projects", "personal projects", "academic projects", "key projects", "consulting projects", "capstone project"],
    "certifications": ["certifications", "certificates", "licenses", "courses", "certifications and courses"],
    "achievements":   ["achievements", "awards", "honors", "accomplishments", "activities", "extracurricular", "co-curricular",
                        "positions of responsibility", "leadership", "leadership experience", "awards and scholarships", "scholarships", "honours"],
    "links":          ["profiles", "links", "social profiles", "online presence"],
    "languages":      ["languages"],
    "interests":      ["interests", "hobbies"],
    "volunteer":      ["volunteer", "volunteering", "community involvement", "social initiatives"],
}
_PHRASES = [(p, canon) for canon, ps in SECTION_SYNONYMS.items() for p in ps]


def _body_size(lines):
    """Most common line size = body text. Everything larger is a heading candidate."""
    if not lines:
        return 10.0
    return float(Counter(round(l.size) for l in lines).most_common(1)[0][0])


def classify_header(line, body_size, base_threshold=80):
    """Return ('section', canonical) | ('other', raw) | None for one line."""
    raw = line.text.strip().rstrip(":")          # headers often end with a colon
    words = raw.split()
    if not (1 <= len(words) <= 5):               # headers are short — kills prose false positives
        return None
    if raw and raw[-1] in ".,;":                 # ...and don't end like a sentence
        return None
    norm = re.sub(r"[^a-z ]", "", raw.lower()).strip()
    if not norm:
        return None

    larger = line.size > body_size * 1.1         # a genuine size jump
    looks_formatted = larger or line.bold
    threshold = base_threshold - (15 if looks_formatted else 0)   # trust formatting → accept weaker text match

    best_canon, best_score = None, 0
    for phrase, canon in _PHRASES:
        sc = fuzz.token_set_ratio(norm, phrase)
        if sc > best_score:
            best_canon, best_score = canon, sc

    if best_score >= threshold:
        return ("section", best_canon)
    if larger:                                   # header-shaped but unknown label — keep, don't lose it
        return ("other", raw)
    return None


def segment(lines):
    """Group lines into sections. Returns (dict[section -> list[Line]], body_size)."""
    body = _body_size(lines)
    columns = defaultdict(list)
    for l in lines:
        columns[l.column].append(l)              # column-aware; merges same-named sections across columns

    sections = {}
    for col in sorted(columns):
        current = "_preamble"                     # everything before the 1st real header = contact block
        seen_strong = False
        for l in columns[col]:
            hit = classify_header(l, body)
            key = None
            if hit:
                kind, val = hit
                if kind == "section":
                    key, seen_strong = val, True
                elif kind == "other" and seen_strong:   # only after a real header exists
                    key = f"other:{val}"
            if key is not None:
                current = key
                sections.setdefault(current, [])
            else:
                sections.setdefault(current, []).append(l)
    return sections, body