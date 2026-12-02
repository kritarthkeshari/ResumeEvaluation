"""Shared scoring types + band helper for all Phase 5 parameters."""
from dataclasses import dataclass, field

BANDS = {5: "Excellent", 4: "Good", 3: "Satisfactory", 2: "Need Improvement", 1: "Need Improvement"}

@dataclass
class SubScore:
    parameter: str          # e.g. "Syntactical Structure"
    score: int              # 1..5
    band: str               # BANDS[score]
    reason: str             # human-readable, in the rubric's language
    details: dict = field(default_factory=dict)
    tips: list = field(default_factory=list)   # actionable "how to improve" suggestions

def band_from_cuts(value, cuts, higher_better=True):
    """cuts: [(threshold, score), ...] ordered best -> worst. Returns the band score."""
    for thresh, score in cuts:
        if (value >= thresh) if higher_better else (value <= thresh):
            return score
    return 1