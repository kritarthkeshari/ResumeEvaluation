"""Actionable feedback layer: turn the scorers' signals into concrete
"how to improve" tips, a contact-completeness check, and a ranked priority list.

Reads only the details each SubScore already produces — no new analysis, so the
advice always matches the score the student sees.
"""
import re

_TRACK_LABEL = {"btech": "B.Tech", "mba": "MBA"}
_OTHER = {"btech": "mba", "mba": "btech"}


def _label(track):
    return _TRACK_LABEL.get(track, track)


# ----------------------------------------------------------------------
# per-parameter tip generators -> list of (text, weight); weight 0 = praise,
# higher weight = more urgent (drives the priority ranking).
# ----------------------------------------------------------------------
def _tips_formatting(s, track):
    d, out = s.details, []
    p = d.get("pages")
    if p and p > 1:
        out.append((f"Trim the resume to a single page (currently {p} pages) — "
                    f"one page is the expectation for students/early-career.", 4))
    pf = d.get("page_fill")
    if pf is not None and pf < 0.88:
        out.append((f"Fill the page — content reaches only ~{round(pf*100)}% down it. "
                    f"Aim for 90%+: add projects/detail or adjust spacing and margins so "
                    f"there's no large empty space at the bottom.", 3))
    if d.get("columns", 1) >= 2:
        out.append(("Use a single-column layout — multi-column resumes are often "
                    "scrambled by ATS parsers.", 4))
    if d.get("ats_score", 1.0) < 0.8 and d.get("columns", 1) < 2:
        out.append(("Remove photos/graphics — many ATS can't read image content.", 3))
    if d.get("alignment_coverage", 1.0) < 0.80:
        out.append((f"Align text to a consistent left margin "
                    f"({round(d.get('alignment_coverage', 0)*100)}% of lines line up now).", 2))
    if d.get("font_families", 1) > 2:
        out.append((f"Limit to 1–2 font families (found {d['font_families']}).", 2))
    if d.get("font_sizes", 0) > 6:
        out.append((f"Reduce the number of font sizes (found {d['font_sizes']}; aim for ~3–4).", 1))
    if not out:
        out.append(("Formatting is clean and ATS-friendly — no changes needed."
                    if s.score == 5 else
                    "Formatting is solid; tighten alignment to a single grid for top marks.", 0))
    return out


def _tips_syntactical(s, track):
    d, out = s.details, []
    if d.get("words", 0) < 40:
        out.append(("Add more written content — there's too little text to assess "
                    "writing quality.", 3))
        return out
    ld = d.get("long_dashes", 0)
    if ld:
        out.append((f"Remove long dashes (— / –) — found {ld}. Use a normal hyphen (-) "
                    f"or rephrase; they're non-standard on a resume and read as "
                    f"AI-generated.", 3))
    gs = d.get("glued_spacing", 0)
    if gs:
        ex = d.get("glued_examples", [])
        sample = f" (e.g. {', '.join(ex[:3])})" if ex else ""
        out.append((f"Add a space around '&' — found {gs} instance(s) with no "
                    f"space{sample}. Write 'Sales & Marketing', not 'Sales&Marketing'.", 3))
    total = d.get("grammar", 0) + d.get("spelling", 0)
    ex = d.get("examples", [])
    if total > 0:
        sample = ", ".join(f"“{e}”" for e in ex[:3])
        out.append((f"Proofread for {total} writing issue(s)" +
                    (f": {sample}" if sample else "") + ".", 3 if total > 3 else 2))
    if "heuristic" in str(d.get("engine", "")):
        out.append(("Install Java 17+ for a full grammar check (a reduced checker is "
                    "in use right now).", 1))
    if not out:
        out.append(("Writing is clean — no grammar or spelling issues found.", 0))
    return out


def _tips_content(s, track):
    d, out = s.details, []
    br = d.get("bullet_lines", 0)
    ib = d.get("impact_bullets", 0)
    if d.get("impact_ratio", 0) < 0.25:
        out.append((f"Quantify your achievements — only {ib}/{br} bullets use numbers. "
                    f"Add metrics like %, ₹/$, counts, or time saved.", 5))
    if d.get("verb_coverage", 1.0) < 0.4:
        out.append(("Start bullets with strong action verbs (Led, Built, Increased, "
                    "Reduced), not 'Responsible for' / 'Worked on'.", 3))
    if d.get("domain_skills", 0) < 6:
        out.append((f"Add more {_label(track)}-relevant skills — only "
                    f"{d.get('domain_skills', 0)} detected.", 3))
    if d.get("depth_words", 0) < 80:
        out.append((f"Expand your experience/projects with concrete detail "
                    f"(~{d.get('depth_words', 0)} words of substance now).", 2))
    if d.get("track_fit", 1.0) < 0.4:
        out.append((f"For the {_label(track)} track this reads more like a "
                    f"{_label(_OTHER[track])} resume — add {_label(track)}-specific "
                    f"skills and experience.", 3))
    if d.get("jd_used") and d.get("jd_missing"):
        miss = ", ".join(d["jd_missing"][:6])
        out.append((f"Match the job description — you're missing: {miss}.", 4))
    if not out:
        out.append(("Content is strong and well-aligned to the track.", 0))
    return out


def _tips_structure(s, track):
    d, out = s.details, []
    missing = d.get("missing", [])
    if missing:
        out.append((f"Add these core sections: {', '.join(missing)}.", 4))
    fl = d.get("filler_languages", [])
    if fl:
        verb = "are" if len(fl) > 1 else "is"
        out.append((f"Remove the Languages section — {', '.join(fl)} {verb} assumed on "
                    f"an Indian resume and add no value. Keep it only to showcase an "
                    f"additional language (e.g. French, German, Spanish).", 3))
    us = d.get("undated_sections", [])
    if us:
        out.append((f"Add timelines (month & year) to your "
                    f"{', '.join(k.title() for k in us)} — entries without dates read "
                    f"as incomplete.", 4))
    bo = d.get("chrono_issues", [])
    if bo:
        out.append((f"List entries newest-first within "
                    f"{', '.join(k.title() for k in bo)} — reverse-chronological order, "
                    f"most recent at the top.", 3))
    if d.get("order", 1.0) < 1.0:
        out.append(("Reorder sections — contact/summary first, then experience & "
                    "skills, with extras (interests, languages) last.", 2))
    if d.get("named_sections", 0) < 4:
        out.append(("Use clear section headings to organize the resume "
                    "(Education, Experience, Skills, Projects).", 3))
    if not out:
        out.append(("Structure is complete and well-organized."
                    if s.score == 5 else
                    "Structure is good; a summary and supporting sections would round it out.", 0))
    return out


_PARAM_TIPS = {
    "Formatting Style": _tips_formatting,
    "Syntactical Structure": _tips_syntactical,
    "Relevant Content": _tips_content,
    "Structure": _tips_structure,
}


# ----------------------------------------------------------------------
# contact / completeness check
# ----------------------------------------------------------------------
_EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[a-z]{2,}", re.I)
_PHONE = re.compile(r"(?:\+?\d[\d\s\-()]{8,}\d)")


def _contact(sections):
    text = "\n".join(l.text for ls in sections.values() for l in ls)
    low = text.lower()
    email = bool(_EMAIL.search(text))
    phone = bool(_PHONE.search(text))
    linkedin = "linkedin" in low
    github = "github" in low
    tips = []
    if not email:
        tips.append(("Add a professional email address to your header.", 3))
    if not phone:
        tips.append(("Add a phone number so recruiters can reach you.", 3))
    if not (linkedin or github):
        tips.append(("Add a LinkedIn profile (or GitHub/portfolio) link.", 2))
    return {"email": email, "phone": phone, "linkedin": linkedin,
            "github": github, "tips": tips}


# ----------------------------------------------------------------------
# public entry point
# ----------------------------------------------------------------------
def attach(sections, subs, track):
    """Populate each SubScore.tips and return {priorities, contact}."""
    pool = []
    for s in subs:
        gen = _PARAM_TIPS.get(s.parameter)
        tips = gen(s, track) if gen else [(s.reason, 0)]
        s.tips = [t for t, _ in tips]
        pool.extend(tips)

    contact = _contact(sections)
    pool.extend(contact["tips"])

    # priorities: actionable tips (weight > 0), most urgent first, de-duplicated
    seen, priorities = set(), []
    for text, w in sorted(pool, key=lambda x: -x[1]):
        if w <= 0 or text in seen:
            continue
        seen.add(text)
        priorities.append(text)

    return {"priorities": priorities[:5],
            "contact": {k: contact[k] for k in ("email", "phone", "linkedin", "github")}}
