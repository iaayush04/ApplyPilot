ApplyPilot daily discovery for Windows 11 and Phase 11.1
Extract in AI-Job-Application-Agent alongside applypilot.db. Use the active project venv.
Requires backend/services/feeds111.py and boards111.json. Do not move this directory
after registration without disabling and re-enabling the task.

python test_daily12.py
python daily_jobs.py --run
Start-Process .\daily_reports\latest.html

Optional. Use your Windows local time, e.g. 9 AM.
python daily_jobs.py --enable 09:00
python daily_jobs.py --status
python daily_jobs.py --disable

The scheduled task runs as the signed-in Windows user. The computer must be on and
online. It requests catch-up after a missed start. No VS Code, Ollama or backend server
is required. Registration is separate from running a search. Enabling again updates
the same project-specific Windows task. It runs only daily_jobs.py --run.
The task uses local preferences and public feeds. It never fills or submits forms.
The first nonempty report sets a baseline. New means an unseen URL in this tool's
own report history. A listing can be old even if it was just discovered.
The dashboard has separate search history. Refresh the dashboard manually for scores.
Daily reports contain only matching listings. The time windows are relative to the
report timestamp. Check the timestamp, errors and employer page before applying.
Reports are local HTML files, not push notifications. Older snapshots are retained.
Open daily_reports/search.log for errors. Keep daily_reports/ out of Git.
