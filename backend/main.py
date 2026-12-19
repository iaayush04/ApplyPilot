from backend.services.resume_export import router as resume_router
from backend.services.resume_tailor import tailor_resume

from backend.services.job_matcher import match_job
from fastapi.concurrency import run_in_threadpool
from fastapi import FastAPI, UploadFile, File, HTTPException
from ollama import ResponseError
from pydantic import ValidationError
from httpx import RequestError
from fastapi import Depends
from sqlalchemy.orm import Session

from backend.database import Base, engine, get_db
from backend.models import Candidate, JobPreference
from backend.schemas import JobPreferenceSchema
from backend.services.llm_service import ResumeProfile

from backend.services.pdf_parser import extract_text_from_pdf
from backend.services.llm_service import analyze_resume
from backend.services.job_search import (
    search_all_jobs,
    filter_jobs
)


app = FastAPI(
    title="ApplyPilot AI",
    description="Autonomous AI Job Application Agent",
    version="2.0"
)
Base.metadata.create_all(bind=engine)
app.include_router(resume_router)

@app.get("/")
def home():
    return {
        "message": "ApplyPilot AI is running",
        "status": "Active",
        "model": "Llama 3.2"
    }


async def read_resume(file: UploadFile):

    if file.content_type != "application/pdf":
        raise HTTPException(
            status_code=400,
            detail="Please upload a PDF file"
        )

    content = await file.read(5_000_001)

    if len(content) > 5_000_000:
        raise HTTPException(
            status_code=413,
            detail="Maximum file size is 5 MB"
        )

    try:
        text = extract_text_from_pdf(content)

    except Exception:
        raise HTTPException(
            status_code=400,
            detail="Unable to read PDF"
        )

    if not text:
        raise HTTPException(
            status_code=400,
            detail="No readable text found"
        )

    return text


@app.post("/upload-resume")
async def upload_resume(file: UploadFile = File(...)):

    text = await read_resume(file)

    return {
        "filename": file.filename,
        "status": "Resume extracted successfully",
        "total_characters": len(text),
        "resume_text": text
    }


@app.post("/analyze-resume")
async def analyze_resume_api(file: UploadFile = File(...)):

    text = await read_resume(file)

    try:
        result = await analyze_resume(text)

        return {
            "status": "AI analysis successful",
            "filename": file.filename,
            "candidate_profile": result
        }

    except (ConnectionError, RequestError):
        raise HTTPException(
            status_code=503,
            detail="Cannot connect to Ollama or request timed out"
        )

    except ResponseError as error:
        raise HTTPException(
            status_code=502,
            detail=str(error)
        )

    except ValidationError:
        raise HTTPException(
            status_code=502,
            detail="AI returned an invalid profile. Please retry."
        )

@app.put("/save-profile")
def save_profile(
    profile: ResumeProfile,
    db: Session = Depends(get_db)
):

    data = profile.model_dump()

    # Remove duplicate skills
    data["technical_skills"] = list(
        dict.fromkeys(data["technical_skills"])
    )

    candidate = db.get(Candidate, 1)

    if candidate:
        for key, value in data.items():
            setattr(candidate, key, value)

        message = "Profile updated successfully"

    else:
        candidate = Candidate(id=1, **data)

        db.add(candidate)

        message = "Profile saved successfully"

    db.commit()

    return {
        "status": message,
        "candidate_id": candidate.id
    }
@app.get("/my-profile", response_model=ResumeProfile)
def get_profile(db: Session = Depends(get_db)):

    candidate = db.get(Candidate, 1)

    if not candidate:
        raise HTTPException(
            status_code=404,
            detail="No profile found"
        )

    return candidate
@app.put("/save-preferences")
def save_preferences(
    preferences: JobPreferenceSchema,
    db: Session = Depends(get_db)
):

    data = preferences.model_dump()

    existing = db.get(JobPreference, 1)

    if existing:

        for key, value in data.items():
            setattr(existing, key, value)

        message = "Job preferences updated successfully"

    else:

        new_preferences = JobPreference(
            id=1,
            **data
        )

        db.add(new_preferences)

        message = "Job preferences saved successfully"

    db.commit()

    return {
        "status": message,
        "preferences": data
    }
@app.get(
    "/my-preferences",
    response_model=JobPreferenceSchema
)
def get_preferences(
    db: Session = Depends(get_db)
):

    preferences = db.get(JobPreference, 1)

    if not preferences:

        raise HTTPException(
            status_code=404,
            detail="No job preferences found"
        )

    return preferences
@app.get("/search-jobs")
def search_jobs(db: Session = Depends(get_db)):

    preferences = db.get(JobPreference, 1)

    if not preferences:

        raise HTTPException(
            status_code=404,
            detail="Please save job preferences first"
        )

    all_jobs, errors = search_all_jobs()

    matched_jobs = filter_jobs(
        all_jobs,
        preferences
    )

    return {
        "status": (
            "Search completed"
            if not errors
            else "Search completed with source errors"
        ),
        "total_jobs_found": len(all_jobs),
        "matching_jobs": len(matched_jobs),
        "source_errors": errors,
        "jobs": matched_jobs
    }
@app.get("/all-jobs")
def get_all_jobs():

    jobs, errors = search_all_jobs()

    return {
        "total_jobs": len(jobs),
        "source_errors": errors,
        "jobs": jobs[:50]
    }
@app.get("/ai-match-jobs")
async def ai_match_jobs(
    db: Session = Depends(get_db)
):

    candidate = db.get(Candidate, 1)

    preferences = db.get(JobPreference, 1)

    if not candidate or not preferences:
        raise HTTPException(
            status_code=404,
            detail="Profile or preferences missing"
        )

    jobs, errors = await run_in_threadpool(
        search_all_jobs
    )

    filtered_jobs = filter_jobs(
        jobs,
        preferences
    )

    results = []

    # Prioritize fresher and internship opportunities
    priority_keywords = [
        "new grad",
        "intern",
        "fresher",
        "entry level",
        "entry-level",
        "graduate",
        "junior",
        "associate"
    ]

    filtered_jobs.sort(
        key=lambda job: not any(
            keyword in (job.get("title") or "").lower()
            for keyword in priority_keywords
        )
    )

    
       # Process up to 5 jobs sequentially
    for job in filtered_jobs[:5]:

        try:

            analysis = await match_job(
                candidate,
                job,
                preferences.max_experience
            )

            results.append({
                "company": job["company"],
                "title": job["title"],
                "location": job["location"],
                "apply_link": job["apply_link"],
                "analysis": analysis.model_dump(),
                "recommended": (
                    analysis.match_score is not None
                    and analysis.match_score
                    >= preferences.minimum_match_score
                    and analysis.eligibility
                    == "Experience filter passed"
                )
            })

        except Exception as e:

            import traceback

            traceback.print_exc()

            errors.append({
                    "company": job.get("company"),
                   "title": job.get("title"),
                  "error_type": type(e).__name__,
                  "error": str(e) or repr(e)
            })

    # Sort jobs after all analyses are completed
    results.sort(
        key=lambda job: (
            job["recommended"],
            job["analysis"]["eligibility"]
            != "Not Eligible",
            job["analysis"]["match_score"]
            if job["analysis"]["match_score"] is not None
            else -1
        ),
        reverse=True
    )

    recommended_jobs = [
        job for job in results
        if job["recommended"]
    ]

    return {
        "total_jobs_found": len(jobs),
        "filtered_jobs": len(filtered_jobs),
        "ai_analyzed_jobs": len(results),
        "recommended_jobs": len(recommended_jobs),
        "errors": errors,
        "results": results
    }
