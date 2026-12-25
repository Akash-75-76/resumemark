# ResumeMark

**Live:** https://resumemark.vercel.app

Upload a resume, paste a job post, and see the post marked up: green where your resume proves a requirement,
pink where it doesn't. Click a line to see the exact sentence that proves it, or what is missing.

## What it checks

- **Skills:** about 180 skills with their other names (`k8s` is Kubernetes). Knowing one can show another: Vitest shows unit testing.
- **Meaning:** each requirement is compared with every line of the resume, so "shipped containers" can match "deploy with Docker".
- **Writing:** contact details, section names, length, action verbs, numbers, long points, and skills with no proof.
- **Must-have and nice-to-have** are told apart, and "Java, Go or Python" needs only one of the three.

## How it works

| File | Job |
|---|---|
| `resumemark/read.py` | Gets text from PDF, .docx or .txt, joins wrapped bullets, finds sections |
| `resumemark/skills.py` | The skill list and its rules |
| `resumemark/meaning.py` | Runs all-MiniLM-L6-v2 (a small BERT-style model) with ONNX Runtime. The tokenizer is written here in 25 lines |
| `resumemark/score.py` | Splits the job post, finds the proof, and gives the score |
| `resumemark/rewrite.py` | Optional: asks Gemini to reword one point, without adding facts |
| `app.py` | FastAPI routes |
| `pages/`, `public/` | The page, in plain HTML, CSS and JavaScript |

Score = 45% skills, 35% meaning, 20% writing. The resume is read in memory and never saved. Only "Suggest a rewrite"
sends anything out: that one line goes to Google Gemini.

ONNX Runtime is used instead of PyTorch so the whole app fits in a free serverless function.

## Run it

```bash
python -m venv .venv
.venv\Scripts\activate          # Mac or Linux: source .venv/bin/activate
pip install -r requirements.txt pytest
uvicorn app:app --reload        # http://localhost:8000
pytest
```

The weights are the public pre-trained MiniLM model (Apache 2.0, see `model/NOTICE`); I did not train it.
Real hiring systems all work differently, so the score is a guide and not a promise.

Built by Akash Deshmukh with the help of AI coding tools.
