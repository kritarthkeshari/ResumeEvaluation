"""Phase 5a: Syntactical Structure — grammar, punctuation, spelling.
Rule-based (LanguageTool), no LLM. Tech terms + proper nouns are whitelisted
so a technical resume isn't punished for domain vocabulary.
"""

import re
import shutil

from src.scoring.common import SubScore, BANDS
from src.taxonomy import ALL_SKILLS
_URL = re.compile(r"(?:https?://|www\.)\S+|\b[\w.-]+@[\w.-]+|\b[\w-]+\.(?:com|org|net|io|dev|in|co|edu)\b\S*", re.I)
# --------------------------------------------------------------------
# Words a spellchecker wrongly flags on technical / business resumes.
# Built from the UNION of every track so neither a tech nor an MBA resume
# gets punished for its own domain vocabulary.
# --------------------------------------------------------------------
_WHITELIST = set()

for canon, aliases in ALL_SKILLS.items():
    for w in re.findall(r"[a-z]+", canon.lower()):
        _WHITELIST.add(w)

    for alias in aliases:
        for w in re.findall(r"[a-z]+", alias.lower()):
            _WHITELIST.add(w)

_WHITELIST |= {
    # --- tech-oriented ---
    "Problem",
    "Solving",
    "hackathon",
    "hackathons",
    "internship",
    "internships",
    "telemetry",
    "dashboard",
    "dashboards",
    "frontend",
    "backend",
    "fullstack",
    "chatbot",
    "leetcode",
    "portfolio",
    "scalable",
    "workflow",
    "workflows",
    "realtime",
    "iot",
    "api",
    "apis",
    "ui",
    "ux",
    "roadmap",
    "onboarding",
    "biobert",
    "xgboost",
    "hyperledger",
    "ethereum",
    "spark",
    "kiet",
    "aktu",
    "navotthan",
    "forage",
    "genai",
    # --- business / MBA-oriented ---
    "fintech",
    "saas",
    "ecommerce",
    "omnichannel",
    "upsell",
    "upselling",
    "crossell",
    "fundraising",
    "go-to-market",
    "gtm",
    "kpi",
    "kpis",
    "roi",
    "cagr",
    "ebitda",
    "capex",
    "opex",
    "yoy",
    "mom",
    "qoq",
    "forex",
    "nism",
    "cfa",
    "frm",
    "cpa",
    "pgdm",
    "pgp",
    "stakeholder",
    "stakeholders",
    "deliverables",
    "turnaround",
    "profitability",
    "monetization",
    "monetisation",
    "analytics",
}

# --------------------------------------------------------------------
# Resume-specific grammar rules to ignore
# --------------------------------------------------------------------
_IGNORE_RULES = {
    "UPPERCASE_SENTENCE_START",
    "SENTENCE_FRAGMENT",
    "WHITESPACE_RULE",
    "COMMA_PARENTHESIS_WHITESPACE",
    "EN_QUOTES",
    "DASH_RULE",
    "PUNCTUATION_PARAGRAPH_END",
    "ENGLISH_WORD_REPEAT_BEGINNING_RULE",
    "MISSING_COMMA_AFTER_INTRODUCTORY_PHRASE",
}

_TOOL = None
_TOOL_TRIED = False
_TOOL_ERROR = None


def _tool():
    """Local LanguageTool (Java required). Returns None if unavailable instead of
    raising, so the pipeline degrades to a heuristic rather than 500-crashing."""

    global _TOOL, _TOOL_TRIED, _TOOL_ERROR

    if _TOOL_TRIED:
        return _TOOL
    _TOOL_TRIED = True

    try:
        import language_tool_python as lt

        if not shutil.which("java"):
            raise RuntimeError("Java not found. Install JDK 17+ for the full grammar check.")

        _TOOL = lt.LanguageTool("en-US")
    except Exception as e:                            # noqa: BLE001 — any failure => fall back
        _TOOL = None
        _TOOL_ERROR = str(e).splitlines()[0] if str(e) else e.__class__.__name__

    return _TOOL


def _rule_id(match):
    """Compatible with old and new language-tool-python versions."""
    return getattr(match, "rule_id", getattr(match, "ruleId", ""))


def _issue_type(match):
    return getattr(
        match,
        "rule_issue_type",
        getattr(match, "ruleIssueType", ""),
    )


def _error_length(match):
    return getattr(
        match,
        "error_length",
        getattr(match, "errorLength", 0),
    )


def _is_spelling(match):
    rule = _rule_id(match)

    category = str(getattr(match, "category", "")).upper()

    issue = _issue_type(match)

    return (
        rule.startswith("MORFOLOGIK")
        or "TYPO" in category
        or issue == "misspelling"
    )


# --------------------------------------------------------------------
# Heuristic fallback — used only when LanguageTool/Java is unavailable.
# It catches the mechanical mistakes a rule engine would, so a resume is
# still graded (never crashed), just with a reduced, clearly-labelled check.
# --------------------------------------------------------------------
_FALLBACK_PATTERNS = [
    (re.compile(r"\b(\w+)\s+\1\b", re.I),            "repeated word"),
    (re.compile(r"\s+[,.;:!?]"),                      "space before punctuation"),
    (re.compile(r"[,.;:!?]{2,}"),                     "repeated punctuation"),
    (re.compile(r"[a-z]\.[A-Z]"),                     "missing space after period"),
    (re.compile(r"\bi\b"),                            "lowercase 'i'"),
    (re.compile(r"\b(teh|recieve|definately|seperate|occured|untill|"
                r"responsibilty|acheived|managment|developement|enviroment|"
                r"sucessful|wich|alot|thier|aplication|experiance)\b", re.I), "common misspelling"),
]


def _fallback_count(text):
    grammar, spelling, flagged = 0, 0, []
    for rx, label in _FALLBACK_PATTERNS:
        for m in rx.finditer(text):
            frag = m.group(0).strip()
            if label == "common misspelling":
                spelling += 1
            else:
                grammar += 1
            if len(flagged) < 8:
                flagged.append(frag)
    return grammar, spelling, flagged


def _count_issues(text):
    tool = _tool()
    if tool is None:                                  # no engine -> heuristic, labelled downstream
        return _fallback_count(text)

    grammar = 0
    spelling = 0
    flagged = []

    for match in tool.check(text):

        start = match.offset
        end = start + _error_length(match)

        frag = text[start:end].strip()
        # Ignore punctuation-only fragments
        if not any(ch.isalpha() for ch in frag):
            continue

# Remove leading punctuation caused by PDF extraction
        frag = frag.lstrip(",;:. ")

        if _is_spelling(match):

            word = frag.lower()

            if (
                word in _WHITELIST
                or len(word) <= 2
                or frag[:1].isupper()
                or any(ch.isdigit() for ch in frag)
            ):
                continue

            spelling += 1
            flagged.append(frag)
            _rule_id(match)

        else:
            if _rule_id(match) in _IGNORE_RULES:
                continue
            if frag and all(w in _WHITELIST for w in re.findall(r"[a-z]+", frag.lower())):
                continue                          # whole span is skill/label vocab, not prose
            grammar += 1
            flagged.append(frag)

    return grammar, spelling, flagged


def score(sections):
    """Return the syntactical structure score (strict, 1-5)."""

    raw = "\n".join(l.text for lines in sections.values() for l in lines)
    text = _URL.sub(" ", raw)                     # strip URLs/emails/handles first
    words = len(re.findall(r"[A-Za-z']+", text))

    # Too little prose to judge grammar meaningfully -> flag, don't fake a 5.
    if words < 40:
        return SubScore(
            parameter="Syntactical Structure",
            score=2,
            band=BANDS[2],
            reason=f"only {words} words of text — too little to assess writing quality reliably",
            details={"grammar": 0, "spelling": 0, "words": words, "per_100": 0.0,
                     "examples": [], "engine": "none (insufficient text)"},
        )

    grammar, spelling, flagged = _count_issues(text)
    engine = "languagetool" if _tool() is not None else "heuristic (install Java 17+ for full check)"

    total = grammar + spelling
    per100 = total / words * 100

    # Strict banding — a clean resume earns a 5, a sloppy one can bottom out at 1.
    if   per100 <= 0.5: score_value = 5
    elif per100 <= 1.5: score_value = 4
    elif per100 <= 3.5: score_value = 3
    elif per100 <= 7.0: score_value = 2
    else:               score_value = 1

    note = "" if _tool() is not None else " [reduced check: grammar engine unavailable]"
    reason = (
        f"{total} issue(s) in {words} words "
        f"({per100:.1f} per 100 words): "
        f"{grammar} grammar/punctuation, "
        f"{spelling} spelling" + note
    )

    return SubScore(
        parameter="Syntactical Structure",
        score=score_value,
        band=BANDS[score_value],
        reason=reason,
        details={
            "grammar": grammar,
            "spelling": spelling,
            "words": words,
            "per_100": round(per100, 2),
            "examples": flagged[:8],
            "engine": engine,
        },
    )