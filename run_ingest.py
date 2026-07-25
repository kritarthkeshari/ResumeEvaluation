import sys
from src.ingest import extract

path = sys.argv[1] if len(sys.argv) > 1 else "data/raw/sample.pdf"
lines = extract(path)
n_cols = max((l.column for l in lines), default=0) + 1

print(f"{len(lines)} lines | {n_cols} column(s) detected\n")
print(f"{'col':>3} {'y':>5} {'size':>5} {'B':>1}  text")
print("-" * 72)

for l in lines:
    print(f"{l.column:>3} {l.y0:>5.0f} {l.size:>5.1f} {'B' if l.bold else ' '}  {l.text[:58]}")