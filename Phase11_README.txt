ApplyPilot 11 | Expanded job search
Extract into your existing Phase 10 project. This version needs the original backend,
portal_agent.py, job_matcher.py, resume_tailor.py, updated resume_export.py with
enrich(), and the Phase 10 React files already installed. No changes to main.py.
Use the same virtual environment. Keep local personal files out of Git.

1. Finish any active review and stop the previous dashboard with Ctrl+C.
2. Keep python -m uvicorn backend.main:app --port 8001 running in terminal 1.
3. In terminal 2 run python test_applypilot11.py for offline tests.
4. Optionally run python check_boards11.py for public feed diagnostics.
5. Run python -m backend.services.desk11 and visit http://127.0.0.1:8030/
To roll back, stop desk11 and run python -m backend.services.desk10.

Find jobs combines your existing /search-jobs results with extra employer feeds.
The Swagger API on port 8001 remains unchanged. The source report groups the original
feeds together. Counts are before final type filtering and URL deduplication.
Add employer identifiers, not full URLs, to backend/services/sources11.json.
Employer pages may change. Empty or failed sources do not guarantee no vacancies.
SmartRecruiters scans up to 3 India pages of 100 listings, retrieving details only on
Score or Draft PDF. If a listing lacks details, check the employer page. Greenhouse
and Ashby are queried by board. Check the age and currency of any displayed pay.
2027 mentioned and Early career are text clues. Read all actual eligibility criteria.
Unknown dates are visible under Any age. Unspecified job types stay visible by default.
Pay, geography, remote eligibility, years of experience and graduation must be verified.
For new sources, scores and PDF drafting use the descriptions available at search time.

Direct forms remain limited to supported Greenhouse and Lever URLs. Manually verify
the exact URL and check terms before using form automation. Keep Review enabled.
Check prior Unconfirmed attempts before retrying. Manual link means apply directly
on the employer site and log it only after confirmation. No scheduled applications.
