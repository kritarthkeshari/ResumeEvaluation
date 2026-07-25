"""Phase 5a: Syntactical Structure — grammar, punctuation, spelling.
Rule-based (LanguageTool), no LLM. Tech terms + proper nouns are whitelisted
so a technical resume isn't punished for domain vocabulary.
"""

import re
import shutil

from src.scoring.common import SubScore, BANDS
from src.taxonomy import SKILLS

# --------------------------------------------------------------------
# Words a spellchecker wrongly flags on technical resumes
# --------------------------------------------------------------------
_WHITELIST = set()

for canon, aliases in SKILLS.items():
    for w in re.findall(r"[a-z]+", canon.lower()):
        _WHITELIST.add(w)

    for alias in aliases:
        for w in re.findall(r"[a-z]+", alias.lower()):
            _WHITELIST.add(w)

_WHITELIST |= {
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
    "iot",
    "genai",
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


def _tool():
    """Always use local LanguageTool (Java required)."""

    global _TOOL

    if _TOOL is None:
        import language_tool_python as lt

        if not shutil.which("java"):
            raise RuntimeError(
                "Java not found. Install JDK 17+ to use local LanguageTool."
            )

        _TOOL = lt.LanguageTool("en-US")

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


def _count_issues(text):
    grammar = 0
    spelling = 0
    flagged = []

    for match in _tool().check(text):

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

        else:

            if _rule_id(match) in _IGNORE_RULES:
                continue

            grammar += 1
            flagged.append(frag)

    return grammar, spelling, flagged


def score(sections):
    """Return the syntactical structure score."""

    text = "\n".join(
        line.text
        for lines in sections.values()
        for line in lines
    )

    words = max(len(re.findall(r"[A-Za-z']+", text)), 1)

    grammar, spelling, flagged = _count_issues(text)

    total = grammar + spelling
    per100 = total / words * 100

    if per100 <= 1:
        score_value = 5
    elif per100 <= 3:
        score_value = 4
    elif per100 <= 6:
        score_value = 3
    else:
        score_value = 2

    reason = (
        f"{total} issue(s) in {words} words "
        f"({per100:.1f} per 100 words): "
        f"{grammar} grammar/punctuation, "
        f"{spelling} spelling"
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
        },
    )