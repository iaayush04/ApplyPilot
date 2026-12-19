"""Run from the ApplyPilot project. This helper never clicks Submit."""
import json
import re
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import urlopen
from playwright.sync_api import sync_playwright, Error

ROOT = Path(__file__).resolve().parents[2]


def api(endpoint):
    with urlopen("http://127.0.0.1:8001/" + endpoint, timeout=180) as resp:
        return json.load(resp)


def portal(url):
    u = urlsplit(url)
    if u.scheme != "https":
        return None
    if u.netloc in ("jobs.lever.co", "jobs.eu.lever.co") and re.fullmatch(
            r"/[\w.-]+/[a-fA-F0-9-]{36}/apply/?", u.path):
        return "Lever"
    if u.netloc in ("job-boards.greenhouse.io", "boards.greenhouse.io",
                    "job-boards.eu.greenhouse.io") and re.fullmatch(
            r"/[\w.-]+/jobs/\d+/?", u.path):
        return "Greenhouse"
    return None


def check(page, url):
    if page.url.split("#")[0] != url.split("#")[0]:
        raise ValueError("The page redirected. Verify the new address manually.")
    if page.locator("form").count() == 0:
        raise ValueError("No supported application form found.")


def fill(page, url, profile, pdf):
    check(page, url)
    first, _, last = profile["name"].strip().partition(" ")
    if portal(url) == "Lever":
        fields = [("input[name=name]",profile["name"]),("input[name=email]",profile["email"]),
                  ("input[name=phone]",profile["phone"])]
        upload = 'input[type=file][name=resume],input[type=file]#resume-upload-input'
    elif portal(url) == "Greenhouse":
        fields = [("input#first_name",first),("input#last_name",last),
                  ("input#email",profile["email"]),("input#phone",profile["phone"])]
        upload = 'input[type=file]#resume,input[type=file][name="job_application[resume]"]'
    else:
        raise ValueError("Unsupported job board.")
    for selector, value in fields:
        check(page, url)
        field = page.locator("form "+selector)
        if (value and field.count()==1 and field.is_visible() and field.is_editable()
                and not field.input_value()):
            field.fill(value,timeout=4000)
            print("Filled", selector)
        else:
            print("Check manually", selector)
    check(page, url)
    file_input = page.locator("form").locator(upload)
    if (file_input.count()==1 and file_input.is_enabled()
            and file_input.evaluate("el => el.files.length === 0")):
        file_input.set_input_files(str(pdf),timeout=6000)
        print("PDF selected. Check the upload status on the form.")
    else:
        print("Please check the resume field manually.")


def choose(items, label):
    for i, item in enumerate(items,1):
        print(i, label(item))
    s = input("Number (Enter to cancel): ").strip()
    if not s.isdigit() or not 1 <= int(s) <= len(items):
        raise SystemExit("Cancelled.")
    return items[int(s)-1]


def main():
    print("Looking up listings from ApplyPilot...")
    response = api("search-jobs")
    jobs = [j for j in response["jobs"] if portal(j["apply_link"])]
    if response.get("source_errors"):
        print("Some boards failed. See /search-jobs for details.")
    if not jobs:
        raise SystemExit("No supported direct forms among filtered jobs. Custom company sites and embedded forms need manual review.")
    job = choose(jobs, lambda j: f"{j['company']} | {j['title']} | {j['location']}")
    url = job["apply_link"]
    print(url)
    files = sorted((ROOT/"generated_resumes").glob("*.pdf"))
    if not files:
        raise SystemExit("Put a reviewed PDF in generated_resumes first.")
    pdf = choose(files,lambda p:p.name)
    with pdf.open("rb") as f:
        if f.read(5)!=b"%PDF-":
            raise ValueError("Invalid PDF header.")
    with sync_playwright() as p:
        browser=p.chromium.launch(channel="chrome",headless=False)
        try:
            page=browser.new_page()
            page.goto(url,wait_until="domcontentloaded",timeout=60000)
            print("Verify the employer, role, location, eligibility and PDF in the browser.")
            print("Selected PDF:", pdf.name)
            print("The website may receive personal details and the PDF immediately.")
            print("Continue only if the site permits form automation. Complete any login or CAPTCHA yourself.")
            if input("Type FILL to enter details and attach this file: ").strip()=="FILL":
                try:
                    fill(page,url,api("my-profile"),pdf)
                except (Error,ValueError) as exc:
                    print("Stopped:",exc)
                print("Review all fields and unanswered questions. No Submit action was taken by this script.")
                input("Press Enter here only when finished. This closes Chrome.")
        finally:
            browser.close()


if __name__=="__main__":
    main()
