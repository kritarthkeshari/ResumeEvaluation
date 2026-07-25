"""Phase 5d: Formatting Style — font consistency, alignment, spacing, ATS-friendliness.
The one scorer that needs PDF geometry (font/size/bbox), preserved since Phase 2.
Impossible on flattened text — this is the payoff for keeping layout data."""
import re
from statistics import median
from src.scoring.common import SubScore, BANDS

def _flat(sections):
    return [l for lines in sections.values() for l in lines]

def _family(font):
    """Normalize a PDF font name to a base family: drop subset prefix + style tokens."""
    f = re.sub(r"^[A-Z]{6}\+", "", font)                 # strip 'ABCDEE+' subset prefix
    f = re.sub(r"[-,]", " ", f.lower())
    for tok in ("bold", "italic", "oblique", "regular", "light", "medium",
                "semibold", "black", "condensed", "psmt", "ps", "mt"):
        f = f.replace(tok, " ")
    return re.sub(r"\s+|\d+", "", f) or font.lower()

def _font_consistency(lines):
    families = {_family(l.font) for l in lines}
    ns = len({round(l.size) for l in lines})
    nf = len(families)
    fam_s  = {1: 1.0, 2: 1.0, 3: 0.7}.get(nf, 0.4)       # 1-2 families = clean
    size_s = 1.0 if ns <= 4 else 0.7 if ns <= 6 else 0.5 if ns <= 8 else 0.3
    return 0.6 * fam_s + 0.4 * size_s, nf, ns, sorted(families)

def _alignment(lines, n_cols):
    """Share of lines aligned to the few dominant left edges (2 per column expected)."""
    xs = sorted(round(l.x0) for l in lines)
    clusters, cur = [], [xs[0]]
    for x in xs[1:]:
        (cur if x - cur[-1] <= 4 else clusters.append(cur) or (cur := [x])) and None
        if x - cur[-1] <= 4 and cur[-1] != x:
            cur.append(x)
    # simpler, robust clustering:
    clusters, cur = [], [xs[0]]
    for x in xs[1:]:
        if x - cur[-1] <= 4:
            cur.append(x)
        else:
            clusters.append(cur); cur = [x]
    clusters.append(cur)
    clusters.sort(key=len, reverse=True)
    keep = 2 * max(n_cols, 1)                             # margin + indent, per column
    return sum(len(c) for c in clusters[:keep]) / len(lines), len(clusters)

def _spacing(sections):
    """SOFT signal: consistency of vertical gaps between consecutive lines per column."""
    gaps = []
    for lines in sections.values():
        by_col = {}
        for l in lines:
            by_col.setdefault(l.column, []).append(l)
        for cl in by_col.values():
            ys = sorted(l.y0 for l in cl)
            gaps += [b - a for a, b in zip(ys, ys[1:]) if 0 < b - a < 60]
    if len(gaps) < 4:
        return 1.0, 0.0                                   # too little to judge → don't penalize
    med = median(gaps) or 1
    ratio = median([abs(g - med) for g in gaps]) / med
    return (1.0 if ratio <= 0.4 else 0.7 if ratio <= 0.8 else 0.5), round(ratio, 2)

def _ats(pdf_path, n_cols):
    penalties, notes, n_images = 0.0, [], 0
    if n_cols >= 2:
        penalties += 0.4; notes.append("multi-column (ATS-risky)")
    if pdf_path:
        try:
            import fitz
            doc = fitz.open(pdf_path)
            n_images = sum(len(p.get_images()) for p in doc)
            doc.close()
        except Exception:
            pdf_path = None
    if n_images:
        penalties += min(0.15 * n_images, 0.4); notes.append(f"{n_images} image(s)")
    if pdf_path is None:
        notes.append("image check skipped")
    return max(0.0, 1.0 - penalties), notes

def score(sections, pdf_path=None):
    lines = _flat(sections)
    if not lines:
        return SubScore("Formatting Style", 1, BANDS[1], "no text extracted", {})
    n_cols = max((l.column for l in lines), default=0) + 1

    font_s, nf, ns, fams = _font_consistency(lines)
    align_s, n_clusters  = _alignment(lines, n_cols)
    space_s, space_ratio = _spacing(sections)
    ats_s, ats_notes     = _ats(pdf_path, n_cols)

    composite = 0.30 * font_s + 0.25 * align_s + 0.15 * space_s + 0.30 * ats_s
    sc = 5 if composite >= 0.90 else 4 if composite >= 0.75 else 3 if composite >= 0.55 else 2

    reason = (f"{nf} font family(ies), {ns} sizes; {align_s*100:.0f}% of lines aligned; "
              f"{'single' if n_cols == 1 else n_cols}-column"
              + (f"; ATS: {ats_notes}" if ats_notes else "; ATS-clean"))
    return SubScore("Formatting Style", sc, BANDS[sc], reason,
                    {"font_families": nf, "font_sizes": ns, "families": fams,
                     "alignment_coverage": round(align_s, 2), "left_clusters": n_clusters,
                     "spacing_score": round(space_s, 2), "spacing_dispersion": space_ratio,
                     "columns": n_cols, "ats_score": round(ats_s, 2),
                     "composite": round(composite, 2)})