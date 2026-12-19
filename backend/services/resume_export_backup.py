"""ApplyPilot: exact-posting previews and one-page PDF downloads."""
import re
from io import BytesIO
from xml.sax.saxutils import escape
from fastapi import APIRouter, Depends, HTTPException, Response
from fastapi.concurrency import run_in_threadpool
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import Paragraph

router = APIRouter()


def render(r):
    width, height = A4
    for size in (11.5, 11, 10.5, 10, 9.5):
        buf = BytesIO()
        c = Canvas(buf, pagesize=A4)
        c.setTitle(r["name"] + " - " + r["target_role"])
        y = height - 47

        def line(value, pt=size, bold=False, color="#22354A", gap=5):
            nonlocal y
            value = str(value).strip()
            if not value:
                return
            style = ParagraphStyle("body", fontName="Helvetica-Bold" if bold else "Helvetica",
                                   fontSize=pt, leading=pt*1.32, textColor=color)
            p = Paragraph(escape(value), style)
            _, h = p.wrap(width-96, height)
            y -= h
            p.drawOn(c, 48, y)
            y -= gap

        def heading(label):
            nonlocal y
            y -= size*0.84
            line(label.upper(), 10, True, "#086860", 2)
            c.setStrokeColorRGB(.68, .8, .8)
            c.line(48, y, width-48, y)
            y -= 7

        line(r["name"], 24, True, gap=1)
        line(r["phone"] + "   |   " + r["email"], 10.5)
        line(r["professional_summary"])
        heading("Education")
        for i, edu in enumerate(r["education"]):
            line(edu + ("  |  Expected " + r["graduation_year"] if i == 0 else ""))
        if r["technical_skills"]:
            heading("Technical skills")
            line(", ".join(r["technical_skills"]))
        if r["experience"]:
            heading("Experience")
            for x in r["experience"]:
                line(x["role"] + "  |  " + x["company"], size, True, gap=2)
                line(x["duration"], size-1)
                for note in x.get("highlights", []):
                    line(note)
        if r["projects"]:
            heading("Projects")
            for title in r["projects"]:
                line(title, size, True, gap=2)
                line(r.get("project_details", {}).get(title, ""))
        if r["certifications"]:
            heading("Certifications")
            line("   |   ".join(r["certifications"]))
        if y >= 38:
            c.showPage()
            c.save()
            return buf.getvalue()
    raise HTTPException(422, "Shorten the preview to fit one page. No content was cut.")


def select_job(jobs, link):
    matches = [j for j in jobs if j.get("apply_link") == link.strip()]
    if len(matches) != 1:
        raise HTTPException(409, "No unique posting found. Refresh /search-jobs and copy its exact apply_link.")
    return matches[0]


@router.post("/customize-resume")
async def preview(apply_link: str):
    from backend.database import SessionLocal
    from backend.models import Candidate
    from backend.services.job_search import search_all_jobs
    from backend.services.resume_tailor import tailor_resume
    jobs, errors = await run_in_threadpool(search_all_jobs)
    if errors and not any(j.get("apply_link") == apply_link.strip() for j in jobs):
        raise HTTPException(503, "Some boards failed. Retry after checking /search-jobs.")
    job = select_job(jobs, apply_link)
    with SessionLocal() as db:
        candidate = db.get(Candidate, 1)
        if candidate is None:
            raise HTTPException(404, "Save a profile first.")
        db.expunge(candidate)
    try:
        resume = await tailor_resume(candidate, job)
    except Exception as exc:
        raise HTTPException(502, "Preview failed: " + type(exc).__name__) from exc
    return {"apply_link": job["apply_link"], "location": job["location"], "resume": resume}


@router.post("/resume-pdf", response_class=Response,
             responses={200: {"content": {"application/pdf": {}}}})
def download(preview: dict):
    try:
        r = preview["resume"]
        label = "_".join([r["name"], r["target_company"], r["target_role"], preview["location"]])
        name = re.sub(r"[^a-zA-Z0-9]+", "_", label).strip("_")[:140]
        data = render(r)
    except (KeyError, TypeError, AttributeError, ValueError) as exc:
        raise HTTPException(422, "Paste the full preview including location and resume.") from exc
    return Response(data, media_type="application/pdf", headers={
        "Content-Disposition": f'attachment; filename="{name}.pdf"',
        "Cache-Control": "no-store"})
