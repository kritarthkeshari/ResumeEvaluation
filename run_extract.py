import sys
from src.ingest import extract
from src.segment import segment
from src.extract import find_skills, find_degrees, find_orgs, find_dates, find_cgpa

path = sys.argv[1] if len(sys.argv) > 1 else "data/raw/sample.pdf"
sections, _ = segment(extract(path))

skills  = sorted(find_skills(sections))
degrees = find_degrees(sections)
orgs    = find_orgs(sections)
dates   = find_dates(sections)
cgpa    = find_cgpa(sections)

print("=" * 50, "\nEXTRACTION REPORT\n", "=" * 50, sep="")

print(f"\nSKILLS ({len(skills)}):\n  " + (", ".join(skills) if skills else "(none)"))

print(f"\nDEGREES ({len(degrees)}):")
for d in degrees or ["(none)"]:
    print(f"  • {d}")
if cgpa:
    print(f"  score: {cgpa}")

print(f"\nINSTITUTIONS ({len(orgs['institutions'])}):")
for o in orgs["institutions"] or ["(none)"]:
    print(f"  • {o}")

print(f"\nEMPLOYERS ({len(orgs['employers'])}):")
for o in orgs["employers"] or ["(none)"]:
    print(f"  • {o}")

print(f"\nDATES ({len(dates)}):\n  " + (", ".join(dates) if dates else "(none)"))