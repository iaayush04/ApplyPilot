from pathlib import Path
from playwright.sync_api import sync_playwright
import requests


def start_browser():

    response = requests.get(
        "http://127.0.0.1:8001/my-profile",
        timeout=10
    )

    response.raise_for_status()

    profile = response.json()

    with sync_playwright() as p:

        browser = p.chromium.launch(
            channel="chrome",
            headless=False,
            slow_mo=700
        )

        page = browser.new_page()

        page.set_content("""
        <html>
        <body style="font-family:Arial; padding:40px">

        <h1>ApplyPilot AI</h1>
        <h2>Job Application Form</h2>

        <label>Full Name</label><br>
        <input id="name" size="50"><br><br>

        <label>Email Address</label><br>
        <input id="email" size="50"><br><br>

        <label>Phone Number</label><br>
        <input id="phone" size="50"><br><br>

        <label>Graduation Year</label><br>
        <input id="graduation" size="50"><br><br>

        <label>Technical Skills</label><br>
        <textarea id="skills"
        rows="6" cols="50"></textarea>

        <br><br>

        <label>Upload Resume</label><br>
        <input type="file" id="resume">

        </body>
        </html>
        """)

        page.fill("#name", profile["name"])

        page.fill("#email", profile["email"])

        page.fill("#phone", profile["phone"])

        page.fill(
            "#graduation",
            profile["graduation_year"]
        )

        page.fill(
            "#skills",
            ", ".join(profile["technical_skills"])
        )
        resume_path = (
            Path(__file__).resolve().parents[2]
            / "generated_resumes"
            / "Ayush_Mishra_Resume.pdf"
        )

        if resume_path.exists():

            page.set_input_files(
                "#resume",
                str(resume_path)
            )

            print("Resume attached successfully")

        else:

            print("Resume file not found")
            print(resume_path)

        print("Application fields filled successfully")

        input("Press Enter to close the browser...")

        browser.close()


if __name__ == "__main__":
    start_browser()