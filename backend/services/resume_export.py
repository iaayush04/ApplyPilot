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

import json
from pathlib import Path

router = APIRouter()


def enrich(r):
    """Add user-maintained details to the preview before review."""
    path = Path(__file__).with_name("resume_details.json")
    if not path.exists():
        return r
    d = json.loads(path.read_text(encoding="utf-8-sig"))
    if r["name"].strip().casefold() != d["profile_name"].casefold():
        return r
    work = next((x for x in r["experience"] if x["company"].casefold() == d["company"].casefold()
                 and x["role"].casefold() == d["role"].casefold()), None)
    if work is None:
        return r
    work["highlights"] = d["highlights"]
    r.update(city=d["city"], github=d["github"], education=[d["degree"],d["college"],d["school"]],
             graduation_year=d["year"], grade=d["grade"], school_result=d["school_result"])
    projects = d["projects"]
    def rank(name):
        return next((i for i,p in enumerate(r["projects"]) if name.lower() in p.lower()),99)
    names = sorted(projects,key=rank)
    if "software" in r["target_role"].lower() and "ApplyPilot AI" in names:
        names.remove("ApplyPilot AI")
        names.insert(0,"ApplyPilot AI")
    r["projects"] = names
    r["project_details"] = {n:projects[n]["points"] for n in names}
    r["stacks"] = {n:projects[n]["stack"] for n in names}
    skills = d["skills"]
    saved = [s for group in skills.values() for s in group]
    if r["target_role"].lower().replace(",", "") == "software engineer new grad":
        r["professional_summary"] = ("Final-year computer science student and data engineering intern. "
            "Built full-stack applications with React and Node.js, developed FastAPI services for job matching "
            "and automated data ingestion with Apache Airflow and PostgreSQL.")
    else:
        skills["Additional"] = [s for s in r["technical_skills"] if s not in saved][:5]
    r["technical_skills"] = [s for group in skills.values() for s in group]
    r["skill_categories"] = skills
    return r


def render(r):
    w,h = A4
    navy, teal = "#122C46", "#006A68"
    left = 39
    span = w-2*left
    for size in [11.2,11,10.8,10.6,10.4,10.2,10,9.8,9.6]:
        buf = BytesIO()
        c = Canvas(buf,pagesize=A4)
        c.setTitle(r["name"]+" - "+r["target_role"])
        y=h-37
        def row(text, bold=False, right="", bullet=False, gap=3, pt=size, center=False):
            nonlocal y
            right=str(right)
            rw = c.stringWidth(right,"Helvetica",pt-.5)+10 if right else 0
            indent=13 if bullet else 0
            style=ParagraphStyle("p",fontName="Helvetica-Bold" if bold else "Helvetica",
                fontSize=pt, leading=pt*1.34, textColor=navy if bold else "#202F3C",
                alignment=1 if center else 0)
            p=Paragraph(escape(str(text)),style)
            _,height=p.wrap(span-rw-indent,h)
            c.setFillColor(teal)
            if bullet:
                c.circle(left+4,y-pt*.66,1.6,fill=1,stroke=0)
            if right:
                c.setFont("Helvetica",pt-.5)
                c.drawRightString(w-left,y-pt,right)
            y-=height
            p.drawOn(c,left+indent,y)
            y-=gap
        def section(s):
            nonlocal y
            y-=10
            c.setFillColor(teal)
            c.setFont("Helvetica-Bold",10.6)
            c.drawString(left,y-10,s.upper())
            c.setStrokeColorRGB(.62,.74,.76)
            c.line(left+c.stringWidth(s.upper(),"Helvetica-Bold",10.6)+10,y-6,w-left,y-6)
            y-=20
        row(r["name"],True,pt=23,center=True,gap=1)
        contact=[r.get("city"),r["phone"],r["email"],r.get("github")]
        row("   |   ".join(filter(None,contact)),pt=9.6,center=True,gap=8)
        row(r["professional_summary"])
        section("Education")
        if r.get("grade") and len(r["education"])==3:
            row(r["education"][0],True,"Expected "+r["graduation_year"],gap=1)
            row(r["education"][1],right=r["grade"],gap=1)
            row(r["education"][2],right=r.get("school_result",""))
        else:
            for i,e in enumerate(r["education"]):
                row(e,right="Expected "+r["graduation_year"] if i==0 else "")
        if r["experience"]:
            section("Experience")
            for x in r["experience"]:
                row(x["role"]+"  |  "+x["company"],True,x["duration"])
                for v in x.get("highlights",[]): row(v,bullet=True)
        if r["projects"]:
            section("Projects")
            for project in r["projects"]:
                row(project,True,r.get("stacks",{}).get(project,""))
                items=r.get("project_details",{}).get(project,[])
                for v in ([items] if isinstance(items,str) else items): row(v,bullet=True)
                y-=5
        if r["technical_skills"]:
            section("Technical skills")
            remaining=list(r["technical_skills"])
            for group,skills in r.get("skill_categories",{}).items():
                selected=[v for v in skills if v in remaining]
                if selected: row(group+"    |    "+", ".join(selected),gap=2)
                remaining=[v for v in remaining if v not in selected]
            if remaining: row(", ".join(remaining))
        if r["certifications"]:
            section("Certifications")
            row("    |    ".join(r["certifications"]))
        if y>=30:
            c.showPage()
            c.save()
            return buf.getvalue()
    raise HTTPException(422,"Shorten the preview to fit one page. No content was cut.")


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
    return {"apply_link": job["apply_link"], "location": job["location"], "resume": enrich(resume)}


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
