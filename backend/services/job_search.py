import requests


GREENHOUSE_COMPANIES = [
    "stripe",
    "airbnb",
    "cloudflare"
]

LEVER_COMPANIES = [
    "zimperium",
]


def fetch_greenhouse_jobs(company):

    url = (
        f"https://boards-api.greenhouse.io/v1/"
        f"boards/{company}/jobs"
    )

    response = requests.get(
    url,
    params={"content": "true"},
    timeout=30
    )
    response.raise_for_status()

    data = response.json()

    jobs = []

    for job in data.get("jobs", []):

        jobs.append({
            "company": company,
            "title": job.get("title", ""),
            "location": (
                job.get("location") or {}
            ).get("name", ""),
            "apply_link": job.get("absolute_url"),
            "source": "Greenhouse",
            "description": job.get("content", "")
        })

    return jobs


def fetch_lever_jobs(company):

    url = (
        f"https://api.lever.co/v0/"
        f"postings/{company}?mode=json"
    )

    response = requests.get(url, timeout=15)
    response.raise_for_status()

    data = response.json()

    jobs = []

    for job in data:

        categories = job.get("categories") or {}

        jobs.append({
            "company": company,
            "title": job.get("text", ""),
            "location": categories.get("location", ""),
            "apply_link": (
                job.get("applyUrl")
                or job.get("hostedUrl")
            ),
            "source": "Lever",
            "description": job.get("descriptionPlain", "")
        })

    return jobs


def search_all_jobs():

    all_jobs = []
    errors = []

    for company in GREENHOUSE_COMPANIES:

        try:
            jobs = fetch_greenhouse_jobs(company)
            all_jobs.extend(jobs)

        except (requests.RequestException, ValueError) as e:
            errors.append({
                "company": company,
                "source": "Greenhouse",
                "error": str(e)
            })

    for company in LEVER_COMPANIES:

        try:
            jobs = fetch_lever_jobs(company)
            all_jobs.extend(jobs)

        except (requests.RequestException, ValueError) as e:
            errors.append({
                "company": company,
                "source": "Lever",
                "error": str(e)
            })

    return all_jobs, errors
def filter_jobs(jobs, preferences):

    filtered_jobs = []

    roles = [
        role.lower()
        for role in preferences.preferred_roles
    ]

    locations = [
        location.lower()
        for location in preferences.preferred_locations
    ]

    excluded = [
        company.lower()
        for company in preferences.excluded_companies
    ]

    if "bengaluru" in locations:
        locations.append("bangalore")

    if "gurugram" in locations:
        locations.append("gurgaon")

    senior_keywords = [
        "senior",
        "sr.",
        "staff",
        "principal",
        "director",
        "manager",
        "lead"
    ]

    seen_links = set()

    for job in jobs:

        title = (job.get("title") or "").lower()
        location = (job.get("location") or "").lower()
        company = job["company"].lower()
        link = job.get("apply_link")

        if not link or link in seen_links:
            continue

        if company in excluded:
            continue

        if preferences.max_experience <= 1:
            if any(word in title for word in senior_keywords):
                continue

        role_match = any(
            role in title for role in roles
        )

        location_match = any(
            city in location for city in locations
        )

        remote_match = (
            "Remote" in preferences.work_modes
            and "remote" in location
            and "india" in location
        )

        if role_match and (location_match or remote_match):

            filtered_jobs.append(job)
            seen_links.add(link)

    return filtered_jobs