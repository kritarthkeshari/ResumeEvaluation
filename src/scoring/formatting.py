"""Phase 5d: Formatting Style — font consistency, alignment, spacing, ATS-friendliness.
The one scorer that needs PDF geometry (font/size/bbox), preserved since Phase 2.
Impossible on flattened text — this is the payoff for keeping layout data.

Track-agnostic by design: formatting is a property of the document, not the domain,
so a B.Tech and an MBA resume with identical layout score identically here.
"""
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
    # 1-2 families reads as deliberate; 3 is tolerable; 4+ looks inconsistent.
    fam_s  = {1: 1.0, 2: 1.0, 3: 0.65}.get(nf, 0.35)
    # A clean resume uses ~3-4 sizes (name, headings, body, small). More = noise.
    size_s = 1.0 if ns <= 4 else 0.75 if ns <= 6 else 0.5 if ns <= 8 else 0.3
    return 0.6 * fam_s + 0.4 * size_s, nf, ns, sorted(families)


def _cluster_left_edges(xs, tol=4):
    """Group sorted x0 values into clusters whose members sit within `tol` px."""
    clusters, cur = [], [xs[0]]
    for x in xs[1:]:
        if x - cur[-1] <= tol:
            cur.append(x)
        else:
            clusters.append(cur)
            cur = [x]
    clusters.append(cur)
    return clusters


def _alignment(lines, n_cols):
    """Share of lines aligned to the few dominant left edges (~2 per column expected)."""
    xs = sorted(round(l.x0) for l in lines)
    clusters = _cluster_left_edges(xs)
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
        return 1.0, 0.0                                   # too little to judge -> don't penalize
    med = median(gaps) or 1
    ratio = median([abs(g - med) for g in gaps]) / med
    return (1.0 if ratio <= 0.4 else 0.7 if ratio <= 0.8 else 0.45), round(ratio, 2)


def _page_count(pdf_path):
    """Number of pages in the PDF, or None when unavailable (e.g. a .docx upload,
    which has no fixed page geometry)."""
    if not pdf_path:
        return None
    try:
        import fitz
        doc = fitz.open(pdf_path)
        n = doc.page_count
        doc.close()
        return n
    except Exception:
        return None


def _fill_ratio(pdf_path):
    """How far down the first page the content reaches (bottom of content / page
    height). ~0.9+ = a well-filled page; a low value means empty space at the bottom
    (a half/three-quarter-filled resume). None when unavailable (e.g. a .docx)."""
    if not pdf_path:
        return None
    try:
        import fitz
        doc = fitz.open(pdf_path)
        page = doc[0]
        H = page.rect.height
        bottoms = [b[3] for b in page.get_text("blocks") if b[4].strip()]
        try:                                              # count images too (photos, logos)
            for img in page.get_images(full=True):
                for r in page.get_image_rects(img[0]):
                    bottoms.append(r.y1)
        except Exception:
            pass
        doc.close()
        if not bottoms or H <= 0:
            return None
        return max(bottoms) / H
    except Exception:
        return None


def _ats(pdf_path, n_cols):
    penalties, notes, n_images = 0.0, [], 0
    # 1- and 2-column layouts are both acceptable (modern ATS parse 2 columns fine);
    # only 3+ columns are treated as ATS-risky.
    if n_cols >= 3:
        penalties += 0.45; notes.append("3+ columns (ATS-risky)")
    if pdf_path:
        try:
            import fitz
            doc = fitz.open(pdf_path)
            n_images = sum(len(p.get_images()) for p in doc)
            doc.close()
        except Exception:
            pdf_path = None
    if n_images:
        penalties += min(0.15 * n_images, 0.45); notes.append(f"{n_images} image(s)")
    if pdf_path is None:
        notes.append("image check skipped")
    return max(0.0, 1.0 - penalties), notes


def score(sections, pdf_path=None):
    lines = _flat(sections)
    if not lines:
        return SubScore("Formatting Style", 1, BANDS[1], "no text could be extracted", {})
    n_cols = max((l.column for l in lines), default=0) + 1

    font_s, nf, ns, fams = _font_consistency(lines)
    align_s, n_clusters  = _alignment(lines, n_cols)
    space_s, space_ratio = _spacing(sections)
    ats_s, ats_notes     = _ats(pdf_path, n_cols)

    composite = 0.30 * font_s + 0.25 * align_s + 0.15 * space_s + 0.30 * ats_s
    # strict banding — a genuine 1 is reachable for chaotic layouts
    if   composite >= 0.93: sc = 5
    elif composite >= 0.78: sc = 4
    elif composite >= 0.62: sc = 3
    elif composite >= 0.45: sc = 2
    else:                   sc = 1

    # a 5 means EXCELLENT, not merely tidy: near-perfect alignment to a clean grid,
    # single-column, and ATS-clean. Good-but-not-flawless layouts top out at 4.
    if sc == 5 and not (align_s >= 0.88 and n_cols <= 2 and ats_s >= 0.95):
        sc = 4

    # A resume should fit on ONE page. 2 pages costs a band; 3+ pages costs two.
    # (PDF only — a .docx has no fixed page count, so it's left unpenalized.)
    n_pages = _page_count(pdf_path)
    if n_pages and n_pages > 1:
        sc = max(1, sc - min(n_pages - 1, 2))

    # The page should be FULL — content should reach ~90% down. A noticeably empty page
    # (e.g. only 3/4 filled) looks thin, so it loses a band, or two if very sparse.
    # (~0.88 bar = 90% minus a small measurement tolerance; PDF only.)
    fill = _fill_ratio(pdf_path)
    if fill is not None and fill < 0.88:
        sc = max(1, sc - (2 if fill < 0.78 else 1))

    reason = (f"{nf} font family(ies), {ns} sizes; {align_s*100:.0f}% of lines aligned; "
              f"{'single' if n_cols == 1 else n_cols}-column"
              + (f"; ATS: {ats_notes}" if ats_notes else "; ATS-clean")
              + (f"; {n_pages} pages (should be 1)" if n_pages and n_pages > 1 else "")
              + (f"; page only {fill*100:.0f}% filled (aim 90%+)"
                 if fill is not None and fill < 0.88 else ""))
    return SubScore("Formatting Style", sc, BANDS[sc], reason,
                    {"font_families": nf, "font_sizes": ns, "families": fams,
                     "alignment_coverage": round(align_s, 2), "left_clusters": n_clusters,
                     "spacing_score": round(space_s, 2), "spacing_dispersion": space_ratio,
                     "columns": n_cols, "ats_score": round(ats_s, 2), "pages": n_pages,
                     "page_fill": round(fill, 2) if fill is not None else None,
                     "composite": round(composite, 2)})
