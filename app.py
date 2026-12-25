import os
from pathlib import Path

from fastapi import FastAPI, File, Form, Request, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from resumemark.read import ReadError, parse, read_file
from resumemark.rewrite import rewrite, too_many
from resumemark.score import check

HERE = Path(__file__).resolve().parent
PAGE = (HERE / "pages" / "index.html").read_text(encoding="utf-8")
MAX_FILE = 4_000_000
MAX_JOB = 15_000

app = FastAPI(title="ResumeMark", description="Checks a resume against a job description and shows the proof for every point.")


@app.get("/", response_class=HTMLResponse, include_in_schema=False)
def home():
    return HTMLResponse(PAGE.replace("{{rewrite}}", "yes" if os.environ.get("GEMINI_API_KEY") else "no"))


def _work(name: str, data: bytes, job: str) -> dict:
    text, pages = read_file(name, data)
    return check(parse(text, pages), job)


@app.post("/api/check")
async def check_resume(resume: UploadFile = File(...), job: str = Form("")):
    """The file is read in memory and forgotten. Nothing is saved."""
    data = await resume.read(MAX_FILE + 1)
    if len(data) > MAX_FILE:
        return JSONResponse({"error": "This file is over 4 MB. Export a smaller PDF and try again."}, 413)
    if len(job) > MAX_JOB:
        return JSONResponse({"error": "The job description is too long. Paste only the role and requirements."}, 413)
    try:
        return await run_in_threadpool(_work, resume.filename or "", data, job)
    except ReadError as e:
        return JSONResponse({"error": str(e)}, 422)


class Point(BaseModel):
    text: str = Field(min_length=12, max_length=500)


@app.post("/api/rewrite")
async def rewrite_point(point: Point, request: Request):
    ip = request.headers.get("x-forwarded-for", request.client.host if request.client else "").split(",")[0].strip()
    if too_many(ip):
        return JSONResponse({"error": "That's the limit for this hour. Please try again later."}, 429)
    better = await rewrite(point.text)
    return {"text": better} if better else JSONResponse({"error": "No suggestion right now. Please try again later."}, 503)


# On Vercel the files in public/ are served by its CDN.
if not os.environ.get("VERCEL"):
    app.mount("/", StaticFiles(directory=HERE / "public"), name="public")
