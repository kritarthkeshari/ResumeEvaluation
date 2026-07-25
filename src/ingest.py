"""Phase 2: geometry-preserving PDF extraction + column / reading-order reconstruction."""

from dataclasses import dataclass
import fitz  # PyMuPDF

_BOLD = 1 << 4    # 16
_ITALIC = 1 << 1  # 2


@dataclass
class Line:
    text: str
    x0: float
    y0: float
    x1: float
    y1: float
    size: float
    font: str
    bold: bool
    italic: bool
    column: int = 0

    @property
    def x_mid(self):
        return (self.x0 + self.x1) / 2


def _extract_lines(page):
    """Extract every text line from a page while preserving geometry."""
    lines = []

    data = page.get_text("dict")

    for block in data["blocks"]:
        if block.get("type") != 0:
            continue

        for ln in block["lines"]:
            spans = [s for s in ln["spans"] if s["text"].strip()]

            if not spans:
                continue

            text = "".join(s["text"] for s in spans).strip()

            if not text:
                continue

            dom = max(spans, key=lambda s: len(s["text"]))

            lines.append(
                Line(
                    text=text,
                    x0=min(s["bbox"][0] for s in spans),
                    y0=min(s["bbox"][1] for s in spans),
                    x1=max(s["bbox"][2] for s in spans),
                    y1=max(s["bbox"][3] for s in spans),
                    size=round(dom["size"], 1),
                    font=dom["font"],
                    bold = (
                            bool(dom["flags"] & _BOLD)
                            or "bold" in dom["font"].lower()
                            or "semibold" in dom["font"].lower()),
                    italic=bool(dom["flags"] & _ITALIC),
                )
            )

    return lines


def _detect_columns(lines, min_gutter=40, min_share=0.2):
    """Detect whether the page has one or two columns."""

    if len(lines) < 6:
        return

    mids = sorted(line.x_mid for line in lines)

    split = None
    gap = 0

    for a, b in zip(mids, mids[1:]):
        if b - a > gap:
            gap = b - a
            split = (a + b) / 2

    if split is None or gap < min_gutter:
        return

    left = [l for l in lines if l.x_mid < split]
    right = [l for l in lines if l.x_mid >= split]

    if min(len(left), len(right)) < min_share * len(lines):
        return

    for l in lines:
        l.column = 0 if l.x_mid < split else 1


def _reading_order(lines):
    """Sort lines the way humans read."""

    return sorted(
        lines,
        key=lambda l: (l.column, round(l.y0), l.x0)
    )


def extract(path):
    """
    Main API.
    Returns an ordered list of Line objects.
    """

    doc = fitz.open(path)

    result = []

    for page in doc:
        page_lines = _extract_lines(page)
        _detect_columns(page_lines)
        result.extend(_reading_order(page_lines))

    doc.close()

    return result