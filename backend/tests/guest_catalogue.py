"""Run with PYTHONPATH=backend DATABASE_URL=sqlite:// NEXTSTEP_DISABLE_TRANSFORMERS=1."""

import json
from datetime import datetime, timedelta

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.api.redirect_routes import router
from app.db.database import get_db
from app.db.models import Base, JobPost, Location
from app.services.search import search_jobs

# Independent relevance labels: title, requested skill and city must all match.
CASES = [
    ("economics degree, Excel, Nairobi", "Data Analyst", "Excel", "Nairobi"),
    ("statistics graduate, SQL, Kisumu", "Data Scientist", "SQL", "Kisumu"),
    ("degree in finance, CPA, Mombasa", "Accountant", "CPA", "Mombasa"),
    (
        "computer science degree, Python, Nakuru",
        "Software Developer",
        "Python",
        "Nakuru",
    ),
    (
        "public health degree, DHIS2, Eldoret",
        "Health Program Officer",
        "DHIS2",
        "Eldoret",
    ),
    ("marketing graduate, SEO, Nairobi", "Marketing Coordinator", "SEO", "Nairobi"),
    ("education degree, Moodle, Thika", "Training Specialist", "Moodle", "Thika"),
    ("psychology graduate, HRIS, Machakos", "Recruiter", "HRIS", "Machakos"),
    ("auditor, Excel, Mombasa", "Auditor", "Excel", "Mombasa"),
    ("data analyst, SQL, Nairobi", "Data Analyst", "SQL", "Nairobi"),
]


def catalogue(db):
    labels = {}
    destinations = {}
    for group, (query, title, skill, city) in enumerate(CASES, 1):
        labels[query] = set()
        for slot in range(10):
            job_id = 100 * group + slot
            advert = f"https://jobs.example.org/jobs/{job_id}"
            form = f"https://apply.example.org/form/{job_id}" if slot % 2 else None
            # Five exact matches, three newer skill misses, two newer city misses.
            if slot < 5:
                labels[query].add(job_id)
            db.add(
                JobPost(
                    id=job_id,
                    title_raw=title,
                    source="fixture",
                    url=advert,
                    application_url=form,
                    location=Location(city=city if slot < 8 else "Meru"),
                    description_raw=skill if slot < 5 or slot >= 8 else "Communication",
                    first_seen=datetime(2026, 1, 1) + timedelta(hours=job_id),
                )
            )
            destinations[job_id] = {advert, form} - {None}
    db.commit()
    return labels, destinations


def measure():
    engine = create_engine(
        "sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False}
    )
    Base.metadata.create_all(engine)
    app = FastAPI()
    app.include_router(router)
    with Session(engine) as db, TestClient(app) as client:
        app.dependency_overrides[get_db] = lambda: db
        labels, destinations = catalogue(db)
        for query, relevant in labels.items():
            jobs = search_jobs(db, q=query, limit=5)["results"]
            ids = [job["id"] for job in jobs]
            checked = reached = 0
            for job in jobs:
                link = job.get("apply_url") or job.get("url")
                if not link:
                    continue
                checked += 1
                if link.startswith("/r/apply/"):
                    response = client.get(link, follow_redirects=False)
                    link = response.headers.get("location")
                reached += int(link in destinations[job["id"]])
            print(
                "GUEST_RESULT",
                json.dumps(
                    [query, ids, len(relevant.intersection(ids)), reached, checked]
                ),
            )


if __name__ == "__main__":
    measure()
