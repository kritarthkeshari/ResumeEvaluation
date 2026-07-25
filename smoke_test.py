import sys
import fitz  # fitz = PyMuPDF

path = sys.argv[1] if len(sys.argv) > 1 else "data/raw/sample.pdf"
doc = fitz.open(path)

print(f"Opened: {path} | pages: {doc.page_count}\n")

for i, page in enumerate(doc):
    print(f"--- Page {i+1} ---")
    print(page.get_text()[:800])

doc.close()