"""Phase 5 aggregation: combine the four CRPC parameters into a final banded /20.
Equal weighting — the rubric implies it (4 params x 5 pts = 20). Reweight here if desired."""
from src.scoring.syntactical import score as _syntactical
from src.scoring.structure  import score as _structure
from src.scoring.content    import score as _content
from src.scoring.formatting import score as _formatting
from src.scoring.feedback   import attach as _attach
from src.taxonomy import normalize_track

def evaluate(sections, pdf_path=None, jd_text=None, track="btech", lines=None):
    track = normalize_track(track)
    subs = [_formatting(sections, pdf_path), _syntactical(sections, lines),
            _content(sections, jd_text, track), _structure(sections, track)]
    total = sum(s.score for s in subs)
    pct = total / (5 * len(subs)) * 100
    overall = ("Excellent" if pct >= 90 else "Good" if pct >= 70
               else "Satisfactory" if pct >= 50 else "Need Improvement")
    fb = _attach(sections, subs, track)            # populates each sub.tips
    return {"subscores": subs, "total": total, "max": 5 * len(subs),
            "percent": round(pct, 1), "overall_band": overall,
            "priorities": fb["priorities"], "contact": fb["contact"]}