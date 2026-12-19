ApplyPilot • Application desk
Windows PowerShell, inside AI-Job-Application-Agent with venv active

Keep your original backend/services/portal_agent.py. The desk imports its functions.
Extract this ZIP in the project root, preserving the backend/services folders.
Terminal 1 (skip when already running)
python -m uvicorn backend.main:app --port 8001

Terminal 2
python test_applypilot9.py
python -m backend.services.apply_dashboard

Open http://127.0.0.1:8010/ if it does not open automatically.
The server is local. Do not expose it or your profile API to a network.
Keep applications.db, generated_resumes/ and your candidate database out of Git.

Find jobs reads /search-jobs. The list uses the existing role/location search and supports
direct Lever and Greenhouse forms with matching company slugs. It skips custom company
sites and embedded forms. Search results do not certify eligibility or AI score.
Open each job link. Verify availability, job ID, graduation, experience, salary,
work authorization and permission to automate. Use Draft PDF to generate a file
for that exact listing. This refreshes the file list and clears pending selections.
Generate drafts first, open them from generated_resumes and review the contents.
For an externally added PDF, wait for refresh. Select each job and its correct PDF.
Only choose an application you have not previously submitted.

Review is the default. Chrome fills contact fields and attaches the selected file.
Sites may save information right away. Finish unanswered questions in Chrome.
Use Submit this application in the dashboard after review, or Skip and close.
Do not also submit directly in Chrome. If you do, update history yourself.

Automatic is a one-batch switch. It can send selected applications without a
second confirmation when the simple-form checks pass. Custom controls, frames,
CAPTCHAs, consent, missing fields or other unrecognized questions pause for review.
A form can change, so start with Review. No job is selected automatically.
The switch resets after a batch and is separate from the legacy auto_apply field.
Stop batch requests a stop before the next submission. It cannot undo a click.
Keep both terminals running. The console-only portal_agent.py is still available
for fill-only testing and does not share this desk's application history.

History uses applications.db in the project root. The daily limit comes from
/my-preferences, using the India calendar day when an attempt starts. Attempts
with no clear confirmation are Unconfirmed and block repeats. Verify by email or
with the portal before marking Not sent. An interrupted run may need manual review.
Only this desk's records count. Interview, shortlist and rejection updates are manual.
Site changes and non-English messages can prevent detection. No background scheduler.
