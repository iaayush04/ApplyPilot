ApplyPilot 10 for the existing Windows project
---------------------------------------------
Keep backend/services/portal_agent.py and the Phase 9 files. Unzip into the project root.
This update adds desk10.py, desk10.html, desk10.css and desk10.js in backend/services.
It uses your existing SQLite history, profile, PDF folder and matching service.
Finish any open Phase 9 review and stop that dashboard before switching.

PowerShell terminal 1, with the virtual environment activated
python -m uvicorn backend.main:app --port 8001

PowerShell terminal 2, same project directory and environment
python test_applypilot10.py
python -m backend.services.desk10

First run downloads React and ReactDOM 18.3.1 from registry.npmjs.org. It verifies
the package digests from registry metadata and stores the JS and license files locally.
No Node.js server needed. If that download fails, retry with python setup_applypilot10.py.
Use http://127.0.0.1:8020/ in Chrome. Do not expose these servers to a network.
To roll back, stop desk10 and run python -m backend.services.apply_dashboard.

Overview and Jobs
Find jobs loads your existing /search-jobs response. Counts show all discovered
postings and the subset returned by your filters. No new providers are added.
Score runs the local matcher on one job. Score visible jobs runs sequentially and
may take several minutes per opening. Stop takes effect after the current request.
Refresh resets scores. Above threshold uses your saved minimum and omits
Not Eligible results, but Needs Review still requires verification.
Scores reflect skill coverage only. Pay settings are stored, not enforced.
A manual link opens the company's website. Log as applied only after actual submission.
Only direct, supported forms can enter the queue. The saved filters can still hide jobs.
Draft PDF calls your Phase 7 backend. View draft lets you check the PDF without opening
the folder. Select a reviewed PDF for each job. The draft is never attached by default.
Confirm your details, job eligibility, permission to automate and the exact file first.

Application queue
Keep Review mode for initial tests. Confirmations are live, including Submit this application.
Do not submit separately in Chrome. Sites may save uploaded personal data before submission.
Automatic mode is optional per batch and can submit simple forms without another click.
Extra questions and unsupported forms require review. Stop cannot undo a submission.
The saved daily limit counts tracked attempts by India calendar day. Applications and
their current status are preserved in applications.db. Confirm with the employer before
marking an Unconfirmed attempt Not sent. Interview and other updates are manual.
The chart shows current statuses, not a time series. No scheduled runs are enabled.
Keep generated_resumes, databases and personal JSON files out of public source control.
