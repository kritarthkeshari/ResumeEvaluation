"""Phase 2 (DOCX): geometry-approximating extraction from Word .docx files.

A .docx has no pixel coordinates the way a PDF does, so we reconstruct the Line
objects the rest of the pipeline needs:
  - text / font / size / bold come straight from the runs (real data)
  - x0 is derived from indentation and table-column position
  - y0 is a running cursor (consistent, so spacing/alignment stay sensible)
  - column is detected from table layouts (2-column templates -> 2 columns)

This keeps all four scorers working on Word uploads without a PDF conversion step.
"""
from docx import Document
from docx.document import Document as _DocClass
from docx.oxml.table import CT_Tbl
from docx.oxml.text.paragraph import CT_P
from docx.table import Table, _Cell
from docx.text.paragraph import Paragraph

from src.ingest import Line

_DEFAULT_SIZE = 11.0
_COL1_X0 = 72.0          # ~1 inch left margin
_LINE_STEP = 1.3         # vertical cursor step as a multiple of font size


def _iter_block_items(parent):
    """Yield Paragraph and Table children of a document or cell, in document order."""
    if isinstance(parent, _DocClass):
        parent_elm = parent.element.body
    elif isinstance(parent, _Cell):
        parent_elm = parent._tc
    else:
        return
    for child in parent_elm.iterchildren():
        if isinstance(child, CT_P):
            yield Paragraph(child, parent)
        elif isinstance(child, CT_Tbl):
            yield Table(child, parent)


def _para_style(para):
    """Best-effort (size_pt, font_name, bold) for a paragraph from its dominant run."""
    runs = [r for r in para.runs if r.text and r.text.strip()]
    size = font = None
    bold = False
    if runs:
        dom = max(runs, key=lambda r: len(r.text))
        if dom.font is not None and dom.font.size is not None:
            size = dom.font.size.pt
        font = dom.font.name if dom.font is not None else None
        bold = bool(dom.bold) or (dom.font is not None and bool(dom.font.bold))

    # fall back to the paragraph style, then to defaults
    style = para.style
    if size is None and style is not None and style.font is not None and style.font.size is not None:
        size = style.font.size.pt
    if font is None and style is not None and style.font is not None:
        font = style.font.name

    sname = (style.name if style is not None else "") or ""
    is_heading = sname.startswith("Heading") or sname in ("Title", "Subtitle")
    if size is None:
        size = (_DEFAULT_SIZE + 3.0) if is_heading else _DEFAULT_SIZE
    if is_heading:
        size = max(size, _DEFAULT_SIZE + 2.0)
        bold = True

    return float(size), (font or "Calibri"), bold


def _indent_pts(para):
    """Left indentation in points (list items / nested bullets sit further right)."""
    pf = para.paragraph_format
    try:
        if pf.left_indent is not None:
            return max(0.0, pf.left_indent.pt)
    except Exception:
        pass
    sname = (para.style.name if para.style is not None else "") or ""
    return 18.0 if "List" in sname else 0.0


def extract_docx(path):
    """Return an ordered list of Line objects reconstructed from a .docx file."""
    doc = Document(path)
    lines = []
    y = [72.0]                                    # mutable cursor shared with the helper

    def add_para(para, column=0, base_x=_COL1_X0):
        text = para.text.strip()
        if not text:
            y[0] += _DEFAULT_SIZE                 # blank line still advances spacing
            return
        size, font, bold = _para_style(para)
        x0 = base_x + _indent_pts(para)
        line = Line(text=text, x0=x0, y0=y[0], x1=x0 + len(text) * 5,
                    y1=y[0] + size, size=round(size, 1), font=font,
                    bold=bold, italic=False, column=column)
        lines.append(line)
        y[0] += max(size, 8.0) * _LINE_STEP

    for block in _iter_block_items(doc):
        if isinstance(block, Paragraph):
            add_para(block)
        elif isinstance(block, Table):
            ncols = len(block.columns) if block.columns else 1
            two_col = ncols >= 2
            for row in block.rows:
                for ci, cell in enumerate(row.cells):
                    # map table columns onto at most 2 reading columns
                    column = 0 if (not two_col or ci < ncols / 2) else 1
                    base_x = _COL1_X0 if column == 0 else 320.0
                    for p in cell.paragraphs:
                        add_para(p, column=column, base_x=base_x)

    return lines
