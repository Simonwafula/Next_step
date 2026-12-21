from app.db.models import JobPost
from app.services.gov_quarantine_service import quarantine_government_nonjobs


def test_quarantine_marks_non_job_pages_inactive(db_session_factory):
    db = db_session_factory()

    good = JobPost(
        source="gov_careers",
        url="https://example.go.ke/vacancies/role-1",
        title_raw="Research Officer",
        description_raw="How to apply. Closing date 2026-03-01. Qualifications: degree.",
        quality_score=0.7,
    )
    bad = JobPost(
        source="gov_careers",
        url="https://example.go.ke/opportunities/news-updates/",
        title_raw="News Updates",
        description_raw="Latest updates and resources.",
        quality_score=0.3,
    )
    db.add_all([good, bad])
    db.commit()
    db.refresh(good)
    db.refresh(bad)

    result = quarantine_government_nonjobs(db, limit=50, dry_run=False)
    assert result["status"] == "success"
    assert result["quarantined"] == 1

    bad2 = db.query(JobPost).filter(JobPost.id == bad.id).one()
    good2 = db.query(JobPost).filter(JobPost.id == good.id).one()
    assert bad2.is_active is False
    assert good2.is_active is True


def test_quarantine_uses_url_content_spam_and_duplicate_rules(db_session_factory):
    db = db_session_factory()
    valid_desc = (
        "Applications are invited for the position of Research Officer. "
        "Qualifications: degree in statistics. Duties: collect and analyse data. "
        "Closing date 30 January 2026."
    )
    rows = [
        JobPost(
            source="gov_careers",
            url="http://10.10.10.14/PSC/",
            title_raw="Click to View Open Vacancies",
            description_raw=valid_desc,
            quality_score=0.9,
        ),
        JobPost(
            source="gov_careers",
            url="https://www.facebook.com/sharer/sharer.php?u=x",
            title_raw="Share",
            description_raw=valid_desc,
            quality_score=0.9,
        ),
        JobPost(
            source="gov_careers",
            url="https://psckjobs.go.ke/IdentityVerification.aspx",
            title_raw="Login",
            description_raw=valid_desc,
            quality_score=0.9,
        ),
        JobPost(
            source="gov_careers",
            url="https://www.parliament.go.ke/Vacancies",
            title_raw="Parliament Vacancies",
            description_raw=valid_desc,
            quality_score=0.9,
        ),
        JobPost(
            source="gov_careers",
            url="https://example.go.ke/jobs/pastory",
            title_raw="Pastory - parental control app",
            description_raw="Download the app.",
            quality_score=0.9,
        ),
        JobPost(
            source="gov_careers",
            url="https://example.go.ke/files/tender.pdf",
            title_raw="Tender Notice",
            description_raw=(
                "TENDER FOR SUPPLY OF GOODS. Request for proposals and "
                "price schedule. Closing date 30 January 2026."
            ),
            attachment_flag=True,
            quality_score=0.9,
        ),
        JobPost(
            source="gov_careers",
            url="https://example.go.ke/opportunities/apply-now",
            title_raw="Careers",
            description_raw=valid_desc,
            quality_score=0.9,
        ),
        JobPost(
            source="gov_careers",
            url="https://example.go.ke/vacancies/research-officer?utm_source=x",
            title_raw="Research Officer",
            description_raw=valid_desc,
            quality_score=0.9,
        ),
        JobPost(
            source="gov_careers",
            url="https://www.example.go.ke/vacancies/research-officer#apply",
            title_raw="Research Officer",
            description_raw=valid_desc,
            quality_score=0.4,
        ),
        JobPost(
            source="gov_careers",
            url="https://example.go.ke/vacancies/clerk-1",
            title_raw="Clerk",
            description_raw="Short text",
            quality_score=0.3,
        ),
        JobPost(
            source="gov_careers",
            url="https://example.go.ke/vacancies/clerk-2",
            title_raw="Clerk",
            description_raw="Short text",
            quality_score=0.8,
        ),
        JobPost(
            source="gov_careers",
            url="https://example.go.ke/vacancies/data-analyst-2",
            title_raw="Data Analyst",
            description_raw=valid_desc,
            quality_score=0.9,
        ),
    ]
    db.add_all(rows)
    db.commit()

    result = quarantine_government_nonjobs(db, limit=100, dry_run=False)
    assert result["status"] == "success"
    assert result["scanned"] == 12
    assert result["quarantined"] == 9
    assert result["reasons"] == {
        "unsafe_url": 1,
        "social_or_share": 1,
        "auth_page": 1,
        "listing_page": 1,
        "spam_content": 1,
        "non_job_signal": 1,
        "generic_title": 1,
        "duplicate_url": 1,
        "no_job_signals": 1,
    }
    assert result["soft_skipped_high_quality"] == 1

    active_urls = {
        row.url for row in db.query(JobPost).filter(JobPost.is_active.is_(True)).all()
    }
    assert active_urls == {
        "https://example.go.ke/vacancies/research-officer?utm_source=x",
        "https://example.go.ke/vacancies/clerk-2",
        "https://example.go.ke/vacancies/data-analyst-2",
    }
