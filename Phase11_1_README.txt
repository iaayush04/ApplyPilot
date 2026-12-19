ApplyPilot 11.1 | Internships and recent postings
Requires the existing working Phase 10 or 11 project with its React runtime, portal_agent.py,
job_matcher.py, resume_tailor.py and resume_export.py. No new dependencies.
Extract this ZIP in the project root. No original files are replaced.
Keep your FastAPI service at 127.0.0.1:8001 running. Finish open reviews and stop
the prior dashboard before starting the new one.

PowerShell from the project root with the virtual environment active
python test_applypilot111.py
python -m backend.services.desk111
Open http://127.0.0.1:8031/ and click Find jobs.
Optional live public feed test: python check_boards111.py
To roll back stop desk111 and run python -m backend.services.desk10 or desk11.

Click Internships, then Latest 24h or Last 7 days to combine filters. Use All to clear.
The dashboard reads your existing profile and preferences. Internship must be enabled
in job_types on the backend. All does not override those preferences. Click Find jobs
to refresh. No scheduled search or submission starts automatically.
The new dashboard reads 20 configured employer boards and five remote queries in
backend/services/boards111.json. Add board identifiers there if you added custom companies
elsewhere. It does not change the older /search-jobs or /ai-match-jobs endpoints.
Results are samples, not a complete index. SmartRecruiters scans three pages per company
at most. Himalayas returns the first page per recent India search, including worldwide.
Himalayas results link to the original Himalayas application page. Additional LinkedIn,
Indeed, Naukri, Unstop and Internshala shortcuts open external searches only.
Source report includes query errors. Some boards can change, close or have no listings.
Totals count distinct URLs. Employers can cross-post the same role on different platforms.

Dates use source publication timestamps where supplied. A board may republish jobs.
Only known past publication times count toward recent windows. Dates use IST for display.
Lever creation and Himalayas update times do not establish publication. Undated results
are placed last. New since last search flags first-time URLs after the first nonempty
search using local discovery111 history in applications.db. Filters or a restored
feed can introduce old jobs. No personal profile data is sent to discovery feeds.
Scores and Draft PDF use the local match and resume services. Check all role, location,
salary, work authorization and graduation requirements. Confirm actual availability.
Only supported direct Lever and Greenhouse forms use browser automation. Review mode is
the default. Check history for unconfirmed attempts before retrying. Keep databases and
personal files out of Git.
