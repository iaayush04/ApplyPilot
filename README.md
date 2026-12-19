# ApplyPilot

ApplyPilot is a local, review-first job-application assistant. It searches and ranks job postings, supports resume tailoring and PDF export, and provides a local dashboard for reviewing application activity.

## Features

- Job discovery and relevance scoring
- Resume parsing, tailoring, and PDF export
- Local dashboard and daily review reports
- Gmail-assisted job discovery and configurable job-board integrations
- Preview-first workflows for reviewing matches before any live action

## Run locally

1. Create and activate a Python virtual environment.
2. Install dependencies:

   ```bash
   pip install -r requirements.txt
   ```

3. Start the backend from the project root:

   ```bash
   uvicorn backend.main:app --reload
   ```

4. Review the phase notes, especially `Phase16_README.txt`, before using scheduled or live modes.

## Privacy and safety

This public repository intentionally excludes local configuration, databases, resumes, generated files, and daily reports. Create your own `.env` and local profile data before running the application. Use preview/review workflows by default and verify all job, employer, eligibility, and resume details before any application action.

## Project structure

- `backend/` — FastAPI application, services, matching, and dashboard code
- `pilot13.py`, `pilot15.py`, `pilot16.py` — staged workflow scripts
- `daily_jobs.py` and `gmail13.py` — scheduled search and email-assisted discovery helpers
- `Phase*_README.txt` — implementation and usage notes
