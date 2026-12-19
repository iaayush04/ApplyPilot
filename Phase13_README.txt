ApplyPilot 13 | Windows setup and controls

This is an add-on for a working Phase 11.1 + 12 installation including the previous resume export module. Extract into the project folder containing daily_jobs.py. No migrations, profile changes or live applications occur during installation. Run commands from that folder in the active venv.

In dashboard Settings set Skill threshold (%) to 80 and save before arming. The scheduled runner enforces at least 80 even with older saved settings.

1. Connect Gmail first

python -m pip install google-auth-oauthlib pywin32
python -m unittest test_pilot13
New-Item -ItemType Directory -Force "$env:LOCALAPPDATA\ApplyPilot"
Start-Process "$env:LOCALAPPDATA\ApplyPilot"

At https://console.cloud.google.com/ select or create a personal project. Enable Gmail API. Under Google Auth Platform set Branding, choose External audience for personal Gmail, add your own address as a test user and add the Gmail read-only scope under Data Access. Under Clients create OAuth client ID of type Desktop app. Download the JSON and save as credentials.json in the folder opened above. Check that the extension isn't doubled. Do not paste secrets into chat or commit them.
Google setup guide https://developers.google.com/workspace/gmail/api/quickstart/python

python pilot13.py --gmail
Start-Process .\daily_reports\gmail13.html

Sign in to your intended Google account in the browser and review the consent. The scope permits mailbox-wide reading. The code requests up to 80 recent matching messages from the last seven days. It cannot send mail. It stores the refresh token protected by Windows DPAPI under your Windows user in LOCALAPPDATA\ApplyPilot. A Google project in external Testing may require reauthorization after seven days. Re-run --gmail to reconnect. For multiple signed-in Google accounts open the corresponding mailbox first. Links assume Gmail account slot 0. Treat mail as unverified. No email modifies your application records.

Set up email alerts on LinkedIn, Indeed and Internshala where available for the desired roles and locations. Include internships separately. These sources depend on incoming mail, with no login automation or direct platform scrape. Direct links with recognized role names are filtered by saved role, seniority and known job type. Email titles often lack location and pay. Verify these manually. Other alerts can contain tracking links or unrelated messages. Some formats, digests and messages may be missed. A received date does not imply a new posting.

2. Preview searches and PDFs

Start Ollama with your existing llama3.2 model available. Windows Chrome and your existing Playwright setup are required for live runs. Saved rows in applypilot.db and existing job_matcher.py, resume_export.py are used directly. You can leave the API running.

python pilot13.py --preview
Start-Process .\daily_reports\pilot13.html

Preview never opens employer forms or submits. Review the searchable report, generated_resumes\AP13_*.pdf, original public search in daily_reports\latest.html and dashboard history. Drafts rank saved skills and projects using the match. Check resume_details.json for accuracy. Do not publish daily_reports, generated_resumes, databases, credentials, or tokens. Local reports contain email snippets and personal details and persist until you delete them. Use Log as applied in the dashboard for applications completed elsewhere. Avoid simultaneous manual and automated batches.

3. Switch the existing scheduled task

python pilot13.py --enable 09:00
python pilot13.py --status

This updates the existing task for this project folder. Local Windows time applies. Set Windows to India time, stay signed in, allow wake timers, have internet and keep the computer available. Wake from sleep depends on hardware and power settings. No power-on from shutdown. The task requests wake and starts when available if missed. It runs in review mode by default. The first real run is only verified after the next scheduled time. Latest combined report is daily_reports\pilot13.html. Dated versions are retained. On failure see daily_reports\pilot13.log and run --preview in the terminal. One hour is budgeted for sequential scoring. Unscored listings remain manual.

4. Optional unattended applications

Enable this only after checking the company accepts automation and reviewing your profile, qualifications, PDF contents and preferences. This permits real uploads and final submissions on future matching listings without asking each time. Sites can retain information as soon as fields are filled. The dashboard batch checkbox is independent. The dashboard Stop batch button does not control this separate scheduled process.

With the backend running on 8001, update saved preferences from PowerShell while keeping the other fields intact.

$p = Invoke-RestMethod http://127.0.0.1:8001/my-preferences
$p.auto_apply = $true
$p.resume_tailoring = $true
Invoke-RestMethod -Method Put -Uri http://127.0.0.1:8001/save-preferences -ContentType 'application/json' -Body ($p | ConvertTo-Json -Depth 12)

Then choose allowed company identifiers from Lever or Greenhouse in backend\services\boards111.json. Replace COMPANY_SLUG with the permitted company. You can list multiple space-separated names. Enter the complete set each time.

python pilot13.py --arm COMPANY_SLUG
python pilot13.py --status

Type ENABLE when prompted only if you intend to authorize future submissions. The next scheduled run uses those settings. No need to execute --run manually. --run is potentially LIVE. Changing profile, preferences or resume_details.json invalidates that authorization. Gmail errors or a capped scan pause automatic submission for that run.

Auto requires a score of at least 80 or your higher minimum, an explicit 0-year entry opportunity, clear class year and India location, known job type, matching skills, supported direct form and explicit INR pay meeting saved nonzero minimums. Narrower work mode settings require manual verification. Conservative rules can yield zero submissions. Text heuristics and AI can still misread listings. Eligibility cannot be guaranteed. Review mode is best if uncertain. Only simple contact and resume forms are eligible. Unknown fields, consent, registration, redirect, CAPTCHA and sign-in stay manual. There is no automatic registration. An uncertain attempt remains Unconfirmed and stops the batch. Check the employer and Gmail before changing it. Duplicates use the dashboard history and normalized job URLs. Cross-platform duplicates can be missed. The daily maximum is the lower of your configured limit and 20.

5. Stop and roll back

python pilot13.py --disarm
python pilot13.py --disable

Disarm removes submission permission. Disable also removes the schedule. Neither reverses an upload or click already made. To restore the old search-only task run python daily_jobs.py --enable 09:00. To delete the local Gmail token and disarm run python pilot13.py --forget and revoke access in your Google account at https://myaccount.google.com/connections . Delete credentials.json and old reports separately if desired.
