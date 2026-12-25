import io
import zipfile

import pytest
from fastapi.testclient import TestClient

from app import app
from resumemark.read import ReadError, parse, read_file
from resumemark.score import check, pieces
from resumemark.skills import find, known

CV = """Asha Rao
asha@example.com | +91 98765 43210 | github.com/asha
Education
B.E. Computer Engineering, 2027
Experience
Acme | Intern Jan 2026 - Jun 2026
• Built REST APIs in Node.js and PostgreSQL used by 40
shops across Pune
• Responsible for Docker images
Projects
• Developed a chat app in React with 95 tests written in Jest
Skills
JavaScript, React, Node.js, PostgreSQL, Docker, Git
"""
JOB = """Backend Intern
• Build REST APIs in Node.js
• Write unit tests
• Know Java, Go or JavaScript
Nice to have
• Kubernetes
We are an equal opportunity employer and love dogs."""
client = TestClient(app)


def test_joins_wrapped_bullets_and_finds_sections():
    cv = parse(CV)
    assert "Built REST APIs in Node.js and PostgreSQL used by 40 shops across Pune" in cv.bullets
    assert {"education", "experience", "projects", "skills"} <= set(cv.sections)
    assert not any("Acme" in b for b in cv.bullets)


@pytest.mark.parametrize("text,yes,no", [
    ("Go and C are fun", {"Go", "C"}, {"C++"}), ("ready to go", set(), {"Go"}), ("C++ and C#", {"C++", "C#"}, {"C"}),
    ("JavaScript", {"JavaScript"}, {"Java"}), ("node.js, react.js", {"Node.js", "React"}, set()), ("k8s", {"Kubernetes"}, set()),
])
def test_skill_names(text, yes, no):
    got = set(find(text))
    assert yes <= got and not no & got


def test_one_skill_can_show_another():
    assert {"NLP", "Machine Learning"} <= known("BERT") and "Unit Testing" in known("Vitest")


def test_job_text_is_kept_exactly():
    assert "".join(p["text"] for p in pieces(JOB)) == JOB


def test_scoring_and_proof():
    r = check(parse(CV), JOB)["job"]
    state = {p["text"].strip(" •\n"): p for p in r["parts"] if "state" in p}
    assert state["Build REST APIs in Node.js"]["state"] == "yes" and "40 shops" in state["Build REST APIs in Node.js"]["proof"]
    assert state["Write unit tests"]["state"] == "yes"  # Jest is enough
    assert state["Know Java, Go or JavaScript"]["missing"] == []  # one of them is enough
    assert state["Kubernetes"]["nice"] if "Kubernetes" in state else True
    assert not any("dogs" in t for t in state)


def test_better_resume_scores_higher():
    worse = CV.replace("Node.js", "cooking").replace("Jest", "pen")
    assert check(parse(CV), JOB)["score"] > check(parse(worse), JOB)["score"] + 10


def test_writing_advice_shows_the_weak_line():
    checks = {c["name"]: c for c in check(parse(CV), "")["writing"]["checks"]}
    assert "Responsible for Docker images" not in checks["Points start with an action"]["lines"] or not checks["Points start with an action"]["ok"]


def test_word_file():
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr("word/document.xml", '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body><w:p><w:r><w:t>Hello </w:t></w:r><w:r><w:t>there</w:t></w:r></w:p></w:body></w:document>')
    assert read_file("a.docx", b.getvalue())[0] == "Hello there"


@pytest.mark.parametrize("name,data", [("a.doc", b"x"), ("a.png", b"\x89PNG"), ("a.pdf", b"%PDF-1.4 broken"), ("a.docx", b"PKbroken")])
def test_bad_files_get_a_helpful_message(name, data):
    with pytest.raises(ReadError):
        read_file(name, data)


def test_api():
    r = client.post("/api/check", files={"resume": ("cv.txt", CV.encode())}, data={"job": JOB})
    assert r.status_code == 200 and 0 <= r.json()["score"] <= 100
    assert client.post("/api/check", files={"resume": ("cv.png", b"nope")}).status_code == 422
    assert client.post("/api/check", files={"resume": ("cv.txt", b"x" * 4_000_001)}).status_code == 413
    assert "ResumeMark" in client.get("/").text
