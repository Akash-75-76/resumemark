"""Scores a resume. Every number can be explained by something shown on the page."""
import re

import numpy as np

from .meaning import vectors
from .read import Resume
from .skills import SOFT, find, known

NICE = re.compile(r"\b(nice to have|good to have|preferred|bonus|plus|advantage|desirable|optional|ideally)\b", re.I)
ASKS = re.compile(
    r"\b(experience|knowledge|understanding|familiar|proficien|ability|able to|skills?|must|should|required?|degree|bachelor|b\.?e\b|b\.?tech|hands-on|strong|build|develop|design|write|maintain|deploy|test|debug|work with|collaborat|optimi[sz]e|implement|integrat|review|automate|support|responsib|student|graduate|pursuing)", re.I)
SKIP = re.compile(r"^\W*(we|our|join|you will (join|be part))\b|\b(equal opportunit|regardless of|about us|benefits|insurance|salary|stipend|perks|apply (now|here|by)|founded in|our mission|we are |accommodation|privacy)\b", re.I)
JOB_HEAD = re.compile(r"^[^.!?]{0,60}:?$")
EITHER = re.compile(r"\bor\b|\bany of\b|\bsuch as\b|\be\.?g\.?|\blike\b|\bone of\b|\bat least one\b|/", re.I)
YEARS = re.compile(r"(\d{1,2})\s*(?:\+|to\s*\d{1,2}|[-–]\s*\d{1,2})?\s*\+?\s*(?:years?|yrs?)", re.I)
VERBS = set("""built build created developed designed deployed led made wrote moved reduced improved increased added set launched shipped automated optimised optimized implemented integrated migrated fixed
managed secured tested refactored engineered introduced delivered configured maintained analysed analyzed trained served converted wrote cut saved organised organized taught published solved handled
architected scaled monitored documented collaborated coordinated researched presented streamlined planned ran won achieved established contributed connected enabled modelled modeled""".split())
WEAK = re.compile(r"^(responsible for|worked on|helped( with| in)?|involved in|participated in|assisted( with| in)?|tasked with|was |were )", re.I)


def pieces(job: str) -> list[dict]:
    """Splits the job text into sentences, keeping every character so the page can show it exactly as pasted."""
    out = []
    nice_block = False
    for line in re.findall(r"[^\n]*\n|[^\n]+$", job):
        bare = line.strip(" \t\n•*-–·")
        if JOB_HEAD.match(bare) and len(bare.split()) <= 7 and not find(bare):
            if bare:
                nice_block = bool(NICE.search(bare))
            out.append({"text": line, "ask": False, "nice": False})
            continue
        for part in re.findall(r".+?(?:(?<!\b[A-Z])(?<!e\.g)(?<!i\.e)[.!?](?=\s+[A-Z])\s*|$)", line, re.S) or [line]:
            words = len(part.split())
            skills = find(part)
            soft_only = bool(skills) and set(skills) <= SOFT  # "good communicator" can't be proved by a resume line
            ask = words >= 3 and not SKIP.search(part) and not soft_only and bool(skills or words >= 5 and ASKS.search(part))
            out.append({"text": part, "ask": ask, "nice": nice_block or bool(NICE.search(part))})
    return out


def _curve(sim: float) -> float:
    """Model similarity to 0..1. Below 0.25 two sentences are unrelated; 0.62 and up is a clear match."""
    return float(np.clip((sim - 0.25) / 0.37, 0, 1))


def check_job(cv: Resume, job: str) -> dict:
    parts = pieces(job)
    asks = [p for p in parts if p["ask"]][:60]
    kept = {id(p) for p in asks}
    lines = [x for x in cv.lines if len(x.split()) >= 4][:150] or cv.lines[:150]
    have = known(cv.text)
    listed_only = set(cv.sections.get("skills", []))
    named = [known(x) for x in lines]
    grid = vectors([p["text"].strip() for p in asks]) @ vectors(lines).T if asks and lines else np.zeros((len(asks), 1))
    need: dict[str, dict] = {}
    total = weight = 0.0
    for p, row in zip(asks, grid):
        skills = find(p["text"])
        hard = [s for s in skills if s not in SOFT]
        found = [s for s in hard if s in have]
        # Prefer a line that actually names the skill as the proof.
        order = [float(row[i]) + (0.35 if named[i] & set(found) else 0) - (0.12 if lines[i] in listed_only else 0) for i in range(len(lines))]
        best = int(np.argmax(order)) if order else 0
        meaning = _curve(float(row[best])) if lines else 0.0
        either = len(hard) > 1 and bool(EITHER.search(p["text"]))
        if hard:
            cover = (1.0 if found else 0.0) if either else len(found) / len(hard)
            score = 0.75 * cover + 0.25 * meaning
        else:
            score = meaning
        p["state"] = "yes" if score >= 0.65 else "partly" if score >= 0.35 else "no"
        p["proof"] = lines[best] if lines and (meaning > 0.15 or found) and p["state"] != "no" else None
        p["have"], p["missing"] = found, [] if either and found else [s for s in hard if s not in have]
        w = 0.4 if p["nice"] else 1.0
        total += w * score
        weight += w
        for s in hard:
            # "Java, Go or Python": knowing one of them is enough, so the others are not held against you.
            if either and found and s not in have:
                continue
            old = need.get(s)
            need[s] = {"name": s, "have": s in have, "must": (not p["nice"]) or bool(old and old["must"])}
    skills = sorted(need.values(), key=lambda s: (s["have"], not s["must"]))
    points = sum(1.0 if s["must"] else 0.4 for s in skills)
    got = sum(1.0 if s["must"] else 0.4 for s in skills if s["have"])
    years = [int(m) for p in asks if not p["nice"] for m in YEARS.findall(p["text"])]
    return {
        "parts": [
            {"text": p["text"]} if id(p) not in kept else {k: p[k] for k in ("text", "state", "proof", "have", "missing", "nice")}
            for p in parts
        ],
        "skills": skills,
        "skill_score": round(100 * got / points) if points else None,
        "ask_score": round(100 * total / weight) if weight else None,
        "years": max((y for y in years if y <= 20), default=None),
    }


def check_writing(cv: Resume) -> dict:
    text, words, b = cv.text, len(cv.text.split()), cv.bullets
    s = cv.sections
    shown = "\n".join(x for k, v in s.items() if k not in ("skills",) for x in v)
    listed = [x for x in find("\n".join(s.get("skills", []))) if x not in SOFT]
    unproven = [x for x in listed if x not in known(shown)]
    numbers = [x for x in b if re.search(r"\d", re.sub(r"\b(19|20)\d\d\b|\bS3\b|\bEC2\b|\bT5\b|\bOAuth ?2(\.0)?\b", "", x))]
    weak = [x for x in b if WEAK.match(x)]
    strong = [x for x in b if x.split()[0].lower().strip(",.") in VERBS]
    long = [x for x in b if len(x.split()) > 34]
    odd = len(re.findall(r"[\ufffd\ue000-\uf8ff]|\(cid:\d+\)", text))
    many = lambda n, one: f"{n} {one}{'' if n == 1 else 's'}"
    checks = [
        (3, "Email and phone number", bool(re.search(r"[\w.+-]+@[\w-]+\.\w+", text)) and bool(re.search(r"(\+?\d[\d ()-]{8,}\d)", text)), "Recruiters can reach you.", "Add both at the top as normal text, not inside a picture or the page header.", []),
        (1, "A link to your work", bool(re.search(r"(linkedin|github)\.com|https?://|\.(app|dev|io|me)\b", text, re.I)), "Your profile or portfolio link is there.", "Add your LinkedIn, GitHub or portfolio link.", []),
        (3, "Clear section names", "education" in s and "skills" in s and ("experience" in s or "projects" in s), "Education, skills and work are easy to find.", "Use plain headings: Experience, Projects, Skills, Education. Hiring software looks for these words.", []),
        (2, "Good length", 220 <= words <= 950 and cv.pages <= 2, f"{words} words on {many(cv.pages, 'page')}.", f"{words} words on {many(cv.pages, 'page')}. " + ("That is short. Say more about what you built and how." if words < 220 else "Aim for one page, or two if you have several years of work."), []),
        (2, "Text reads cleanly", odd < 3, "Hiring software can read the letters correctly.", "Some letters turn into symbols when the file is read. Export the PDF again with a common font.", []),
        (2, "Points start with an action", len(b) > 0 and len(strong) >= 0.6 * len(b) and not weak, f"{len(strong)} of {len(b)} points start with a verb like built or reduced.", "Start each point with what you did: built, moved, reduced. Avoid openings like responsible for or worked on.", weak or [x for x in b if x not in strong][:4]),
        (2, "Results with numbers", len(b) > 0 and len(numbers) >= max(2, 0.25 * len(b)), f"{len(numbers)} of {len(b)} points have a number.", f"Only {len(numbers)} of {len(b)} points have a number. Add real ones you know: users, time saved, size, tests.", [x for x in b if x not in numbers][:4]),
        (1, "Short points", not long, "No point is too long.", f"{many(len(long), 'point')} {'is' if len(long) == 1 else 'are'} over 34 words. Split or shorten.", long[:3]),
        (1, "Skills have proof", len(unproven) <= max(3, 0.35 * len(listed)), "Most listed skills also appear in your work.", f"Listed but never shown in a project or job: {', '.join(unproven[:8])}.", []),
    ]
    out = [{"name": n, "ok": ok, "note": good if ok else fix, "lines": [] if ok else ls} for _, n, ok, good, fix, ls in checks]
    return {"checks": sorted(out, key=lambda c: c["ok"]), "score": round(100 * sum(w for w, _, ok, *_ in checks if ok) / sum(w for w, *_ in checks)), "words": words}


def check(cv: Resume, job: str) -> dict:
    writing = check_writing(cv)
    if not job.strip():
        return {"score": writing["score"], "job": None, "writing": writing, "skills_found": [x for x in find(cv.text) if x not in SOFT]}
    j = check_job(cv, job)
    mix = [(0.45, j["skill_score"]), (0.35, j["ask_score"]), (0.20, writing["score"])]
    used = [(w, v) for w, v in mix if v is not None]
    return {"score": round(sum(w * v for w, v in used) / sum(w for w, _ in used)), "job": j, "writing": writing}
