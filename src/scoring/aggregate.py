"""Phase 5 aggregation: combine the four CRPC parameters into a final banded /20.
Equal weighting — the rubric implies it (4 params x 5 pts = 20). Reweight here if desired."""
from src.scoring.syntactical import score as _syntactical
from src.scoring.structure  import score as _structure
from src.scoring.content    import score as _content
from src.scoring.formatting import score as _formatting

def evaluate(sections, pdf_path=None, jd_text=None):
    subs = [_formatting(sections, pdf_path), _syntactical(sections),
            _content(sections, jd_text), _structure(sections)]
    total = sum(s.score for s in subs)
    pct = total / (5 * len(subs)) * 100
    overall = ("Excellent" if pct >= 90 else "Good" if pct >= 70
               else "Satisfactory" if pct >= 50 else "Need Improvement")
    return {"subscores": subs, "total": total, "max": 5 * len(subs),
            "percent": round(pct, 1), "overall_band": overall}