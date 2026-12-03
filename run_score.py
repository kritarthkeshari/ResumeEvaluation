import os, sys
from src.ingest import extract_resume, is_pdf
from src.segment import segment
from src.scoring.aggregate import evaluate
from src.taxonomy import normalize_track

# what each CRPC parameter assesses (printed under its score)
DESCRIPTIONS = {
    "Formatting Style":      "Font consistency, alignment, spacing, and ATS-friendliness.",
    "Syntactical Structure": "Grammar, punctuation, and spelling accuracy.",
    "Relevant Content":      "Technical skills, high-value sections, and role/JD alignment.",
    "Structure":             "Section completeness, clear headings, and logical order.",
}

path = sys.argv[1] if len(sys.argv) > 1 else "data/raw/sample.pdf"
track = normalize_track(sys.argv[2] if len(sys.argv) > 2 else "btech")  # usage: run_score.py <pdf|docx> [btech|mba]
lines = extract_resume(path)
sections, _ = segment(lines)

jd_text = None
if os.path.exists("data/jd.txt"):
    with open("data/jd.txt", encoding="utf-8") as f:
        jd_text = f.read().strip() or None

r = evaluate(sections, pdf_path=(path if is_pdf(path) else None), jd_text=jd_text, track=track, lines=lines)

W = 62
print("=" * W)
print("RESUME ASSESSMENT REPORT".center(W))
print("=" * W)
print(f"File            : {os.path.basename(path)}")
print(f"Track           : {track.upper()}")
print(f"Job description : {'provided' if jd_text else 'not provided'}")
print()

for i, s in enumerate(r["subscores"], 1):
    header = f"{i}. {s.parameter}"
    tag = f"{s.score}/5  {s.band}"
    dots = "." * max(3, W - len(header) - len(tag) - 2)
    print(f"{header} {dots} {tag}")
    print(f"   Measures : {DESCRIPTIONS.get(s.parameter, '')}")
    print(f"   Finding  : {s.reason}")
    for f in s.details.get("examples", []):
        print(f"   Flagged  : {f!r}")
    print()

print("=" * W)
print(f"TOTAL: {r['total']}/{r['max']}   ({r['percent']}%)   ->   {r['overall_band'].upper()}".center(W))
print("=" * W)