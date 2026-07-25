import sys
from src.ingest import extract
from src.segment import segment

path = sys.argv[1] if len(sys.argv) > 1 else "data/raw/sample.pdf"

sections, body = segment(extract(path))

print(f"body font size: {body} | {len(sections)} sections\n")

for key, sec in sections.items():
    label = "★ " + key[6:] if key.startswith("other:") else key

    print(f"[{label}] ({len(sec)} lines)")

    for l in sec[:3]:
        print(f"    {l.text[:62]}")

    if len(sec) > 3:
        print(f"    … +{len(sec)-3} more")

    print()