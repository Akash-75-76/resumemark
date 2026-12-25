"""Turns an uploaded resume into clean lines, bullets and sections."""
import io
import re
import zipfile
from dataclasses import dataclass, field
from xml.etree import ElementTree

BULLET = re.compile(r"^\s*[•◦▪●○■□‣⁃∙·*–\-]\s+")
HEADINGS = {
    "summary": r"(professional |career )?(summary|profile|objective)|about me",
    "experience": r"(work |professional |internship )?(experience|employment|work history)|internships?",
    "projects": r"(personal |academic |key |selected )?projects?",
    "skills": r"(technical |key |core )?skills( .{0,20})?|technologies|tech stack",
    "education": r"education( .{0,20})?|academics|qualifications?",
    "other": r"certifications?( .{0,20})?|achievements?|awards|publications|languages|interests|hobbies|activities|positions? of responsibility|extracurricular.*",
}


class ReadError(Exception):
    """Something the person can fix. The text is shown to them."""


@dataclass
class Resume:
    text: str
    lines: list[str]
    bullets: list[str]
    sections: dict[str, list[str]] = field(default_factory=dict)
    pages: int = 1


def read_file(name: str, data: bytes) -> tuple[str, int]:
    kind = name.lower().rsplit(".", 1)[-1]
    if data[:5] == b"%PDF-":
        return _pdf(data)
    if data[:2] == b"PK" and kind == "docx":
        return _docx(data), 1
    if kind == "txt":
        return data.decode("utf-8", "replace"), 1
    if kind == "doc":
        raise ReadError("Old .doc files can't be read. Open it in Word, save it as PDF or .docx, and try again.")
    raise ReadError("Please use a PDF, .docx or .txt file.")


def _pdf(data: bytes) -> tuple[str, int]:
    from pypdf import PdfReader

    try:
        pdf = PdfReader(io.BytesIO(data))
        if pdf.is_encrypted and not pdf.decrypt(""):
            raise ReadError("This PDF has a password. Save a copy without the password and try again.")
        if len(pdf.pages) > 12:
            raise ReadError("This PDF has more than 12 pages. Please upload only your resume.")
        text = "\n".join(p.extract_text() or "" for p in pdf.pages)
        pages = len(pdf.pages)
    except ReadError:
        raise
    except Exception as e:
        raise ReadError("This PDF could not be opened. Export it again and try once more.") from e
    if len(re.sub(r"\s", "", text)) < 80:
        raise ReadError(
            "No text was found in this PDF, so it is probably a picture. A company's system can't read it either. "
            "Export it from Word, Google Docs or Overleaf instead of scanning it."
        )
    return text, pages


def _docx(data: bytes) -> str:
    w = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            info = z.getinfo("word/document.xml")
            if info.file_size > 8_000_000:
                raise ReadError("This file is too big to read.")
            xml = z.read(info)
        if b"<!DOCTYPE" in xml or b"<!ENTITY" in xml:
            raise ReadError("This file could not be read.")
        root = ElementTree.fromstring(xml)
    except (zipfile.BadZipFile, KeyError, ElementTree.ParseError) as e:
        raise ReadError("This Word file could not be opened. Save it again and try once more.") from e
    out = []
    for p in root.iter(f"{w}p"):
        text = "".join((n.text or "") if n.tag == f"{w}t" else "\t" if n.tag == f"{w}tab" else "\n" if n.tag == f"{w}br" else "" for n in p.iter())
        out.append(("• " if p.find(f".//{w}numPr") is not None else "") + text)
    return "\n".join(out)


def heading(line: str) -> str | None:
    bare = re.sub(r"[^a-z& ]", "", line.lower()).strip()
    if not bare or len(bare) > 45 or BULLET.match(line):
        return None
    return next((k for k, p in HEADINGS.items() if re.fullmatch(p, bare)), None)


def _is_point(line: str) -> bool:
    """A sentence about work, not a heading like "Company | Role, Nov 2025"."""
    return len(line.split()) >= 6 and "|" not in line and not re.search(r"\b20\d\d\b\s*([-–—]|to)\s*", line)


def parse(text: str, pages: int = 1) -> Resume:
    text = text.replace("\r", "").replace("\u00a0", " ").replace("ﬁ", "fi").replace("ﬂ", "fl").replace("’", "'")
    lines: list[str] = []
    bullets: list[int] = []
    sections: dict[str, list[int]] = {}
    current = "top"
    for raw in text.split("\n"):
        line = re.sub(r"\s+", " ", raw).strip()
        if not line:
            continue
        name = heading(line)
        if name:
            current = name
            sections.setdefault(current, [])
            continue
        if re.fullmatch(r"[•◦▪●○■]", line):  # the dot was put on a line of its own
            lines.append("• ")
            bullets.append(len(lines) - 1)
            sections.setdefault(current, []).append(len(lines) - 1)
            continue
        is_bullet = bool(BULLET.match(line))
        # A line that carries on the bullet above: PDF text breaks where the page did.
        if not is_bullet and bullets and bullets[-1] == len(lines) - 1:
            prev = lines[-1]
            if prev == "• " or line[0].islower() or prev[-1] in ",-/(" or not prev.endswith((".", ":", "%")) and len(prev) > 70 and not re.search(r"\b20\d\d\b", line):
                lines[-1] = f"{prev.rstrip()} {line}".replace("- ", "-") if prev.endswith("-") else f"{prev.rstrip()} {line}"
                continue
        if is_bullet:
            bullets.append(len(lines))
        sections.setdefault(current, []).append(len(lines))
        lines.append(line)
    clean = [BULLET.sub("", x).strip() for x in lines]
    where = {i: name for name, ids in sections.items() for i in ids}
    return Resume(
        text="\n".join(clean),
        lines=clean,
        bullets=[clean[i] for i in bullets if where.get(i) in ("experience", "projects", "other", "top") and _is_point(clean[i])],
        sections={k: [clean[i] for i in v] for k, v in sections.items()},
        pages=pages,
    )
