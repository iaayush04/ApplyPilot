ApplyPilot 16 | Scheduled hybrid matching

Extract into the working Phase 15 project. Keep pilot13.py (updated by Phase 14), gmail13.py, daily_jobs.py, backend and the virtual environment. No new packages. Run in PowerShell from the project folder.

python -m unittest test_pilot16
python pilot16.py --preview --limit 2
Start-Process .\daily_reports\pilot16.html

Preview never submits. Local ranking and cached scores remain available with --limit 0. A positive limit sets the maximum fresh checks per run. Timeouts count as attempts and enter a one-hour cooldown. Rankings use skill mentions, early-career terms, graduation year and recency. Neither local points nor a 100% AI score proves eligibility. Links from Gmail stay manual. Check the Gmail account, resume email and application history independently. Check the existing Zimperium attempts before trying again. Local reports and resume files contain private information.

To replace the previous daily task for this same folder with review only
python pilot16.py --enable 09:00 --limit 2
python pilot16.py --status

Check that Arguments shows pilot16.py --preview --limit 2. Windows uses local time. Stay signed in, allow wake timers and keep internet and Ollama available. No wake from power off. The daily report is pilot16.html plus a dated copy in daily_reports. The dashboard history database is shared. If Gmail fails use python pilot13.py --gmail to reconnect. Check pilot16.log for fatal errors. Confirm the next actual run by checking --status and report timestamp.

OPTIONAL LIVE MODE
Use only for employers you have confirmed permit automation, with your saved preferences, resume details, contact information and PDFs verified. Real uploads may occur before clicking submit. Your dashboard settings and batch stop button do not control this independent process. AI and text rules can miss restrictions. Check sensitive or unusual applications manually.

1. Follow Phase13_README.txt section 4 to set auto_apply and resume_tailoring true, then authorize specific Lever or Greenhouse company slugs via python pilot13.py --arm COMPANY_SLUG. This permission is shared with pilot13.py --run. Keep the scheduled command on --preview until ready.
2. To explicitly replace the review schedule with a live task, run
python pilot16.py --enable-live 09:00 --limit 2
Review the list and type SCHEDULE LIVE only to permit future submissions. Confirm the task arguments with --status. --live alone is a real run and can immediately apply.
3. Live mode prioritizes authorized direct early-career jobs and requires fresh scoring, a score of 80 or your higher saved threshold, and existing Phase 13 eligibility and simple form checks. The daily cap is the lower of 20 and your saved limit. With two fresh checks only two new submissions at most are possible per run. A Gmail error pauses submission. Unconfirmed attempts stop the batch and remain blocked in history. Existing sign-in, registration, extra-question and CAPTCHA checks remain. Most jobs may require manual review. Changes to profile or preferences may invalidate permission.
4. Stop future authorization with python pilot16.py --disarm and restore the review task using --enable 09:00. To remove the project task and disarm use python pilot16.py --disable. Neither reverses any upload or click. Restore the old search-only task with python daily_jobs.py --enable 09:00.
