import io
import zipfile

import pytest

pytest.importorskip("bs4")

from app.db.models import JobPost
from app.ingestion import gov_quality
from app.ingestion.connectors import gov_careers


def test_job_page_filter_rejects_generic_opportunities_pages():
    assert (
        gov_careers._looks_like_job_page(
            "https://meru.go.ke/opportunities/news-updates/",
            "News Updates",
            "Latest county updates and notices.",
            is_doc=False,
        )
        is False
    )


def test_job_page_filter_accepts_vacancy_like_pages():
    assert (
        gov_careers._looks_like_job_page(
            "https://example.go.ke/vacancies/",
            "Vacancies",
            "View current vacancies and how to apply. Closing date 2026-03-01.",
            is_doc=False,
        )
        is True
    )


def test_canonicalize_url_strips_fragments_and_tracking_parameters():
    raw = (
        "HTTPS://WWW.Example.go.ke/Jobs/Advert.pdf"
        "?utm_source=mail&ver=1&fbclid=abc#apply-section"
    )
    assert gov_quality.canonicalize_url(raw) == (
        "https://www.example.go.ke/Jobs/Advert.pdf?ver=1"
    )
    assert gov_quality.url_dedupe_key(raw) == ("https://example.go.ke/jobs/advert.pdf")


@pytest.mark.parametrize(
    "url",
    [
        "http://10.10.10.14/PSC/",
        "http://127.0.0.1/admin",
        "http://169.254.169.254/latest/meta-data",
        "http://localhost/",
        "http://[::1]/",
        "http://user:pass@example.go.ke/vacancies",
        "file:///etc/passwd",
    ],
)
def test_unsafe_public_urls_are_rejected(url):
    assert gov_quality.is_safe_public_url(url) is False


def test_dns_resolution_blocks_private_addresses(monkeypatch):
    gov_quality._resolved_host_is_public.cache_clear()
    monkeypatch.setattr(
        gov_quality.socket,
        "getaddrinfo",
        lambda host, port: [(2, 1, 6, "", ("10.0.0.5", 0))],
    )
    try:
        assert (
            gov_quality.is_safe_public_url(
                "https://internal.example.go.ke/jobs", resolve=True
            )
            is False
        )
    finally:
        gov_quality._resolved_host_is_public.cache_clear()


def test_auth_social_and_listing_url_classification():
    assert gov_quality.is_auth_url("https://psckjobs.go.ke/IdentityVerification.aspx")
    assert gov_quality.is_auth_url("https://jobs.example.go.ke/loginPage.aspx")
    assert not gov_quality.is_auth_url(
        "https://example.go.ke/vacancies/registration-officer"
    )
    assert gov_quality.is_social_or_share_url(
        "https://www.facebook.com/sharer/sharer.php?u=https://example.go.ke"
    )
    assert gov_quality.is_listing_or_archive_url(
        "https://www.parliament.go.ke/Vacancies"
    )
    assert gov_quality.is_listing_or_archive_url(
        "https://www.klrc.go.ke/index.php/vacancies"
    )
    assert gov_quality.is_listing_or_archive_url(
        "https://example.go.ke/category/vacancies/"
    )
    assert gov_quality.is_listing_or_archive_url(
        "https://www.kemri.go.ke/resources/library?type=vacancy"
    )
    assert gov_quality.is_listing_or_archive_url(
        "https://psckjobs.go.ke/ActiveAdvertsInternsInternshipExt.aspx"
    )
    assert gov_quality.is_listing_or_archive_url("https://www.kemri.go.ke/training")
    assert not gov_quality.is_listing_or_archive_url(
        "https://example.go.ke/vacancies/723-vacancy-announcement"
    )


def test_job_advert_requires_real_signals_and_rejects_non_job_documents():
    valid_desc = (
        "Applications are invited for the position of Senior Accountant. "
        "Qualifications: CPA(K), three years experience. Duties: prepare "
        "monthly management accounts. Closing date 30 January 2026."
    )
    assert gov_quality.looks_like_job_advert(
        "https://www.knchr.org/Portals/0/JobAdverts/Advert.pdf",
        "Click Here to Download Advert",
        valid_desc,
        is_doc=True,
    )
    assert gov_quality.looks_like_job_advert(
        "https://example.go.ke/vacancies/senior-accountant",
        "Senior Accountant",
        valid_desc,
        is_doc=False,
    )
    assert not gov_quality.looks_like_job_advert(
        "https://example.go.ke/tenders/Tender-Notice.pdf",
        "Tender Notice",
        "TENDER FOR SUPPLY OF GOODS. Bill of quantities and price schedule. "
        "Request for proposals closing date 30 January 2026.",
        is_doc=True,
    )
    assert not gov_quality.looks_like_job_advert(
        "https://example.go.ke/vacancies/",
        "Careers",
        "Welcome to our careers page. Read about our values and benefits.",
        is_doc=False,
    )
    assert gov_quality.is_listing_or_archive_url("https://example.go.ke/news/careers")
    knbs_desc = (
        "Advertisement of Vacancies September 2026 The Bureau invites "
        "applications from suitably qualified and experienced individuals "
        "to fill the following positions. Interested and qualified persons "
        "are requested to fill the employment application form and submit "
        "an online Employment Application Form."
    )
    assert gov_quality.looks_like_job_advert(
        "https://www.knbs.or.ke/advertisement-of-vacancies-september-2026/",
        "Advertisement of Vacancies September 2026",
        knbs_desc,
        is_doc=False,
    )
    assert not gov_quality.looks_like_job_advert(
        "https://www.parliament.go.ke/the-national-assembly/committees/"
        "committee-on-appointments",
        "Committee on Appointments | The Kenyan Parliament Website",
        "The Committee on Appointments is established under the Standing Orders. "
        "It consists of the Speaker as Chairperson and Members nominated by the House.",
        is_doc=False,
    )
    assert not gov_quality.looks_like_job_advert(
        "https://www.kemri.go.ke/wp-content/uploads/2024/11/"
        "REVISED-KEMRI-SERVICE-CHARTER-ENGLISH-APPROVED-STRATEGIC-PLAN.pdf",
        "KEMRI Service Charter",
        "QUALITY POLICY STATEMENT The Kenya Medical Research Institute is committed "
        "to improving quality of health through research and capacity building.",
        is_doc=True,
    )
    assert not gov_quality.looks_like_job_advert(
        "https://psckjobs.go.ke/ActiveJobsAdverts.aspx",
        "PUBLIC SERVICE COMMISSION",
        "ACTIVE ADVERTS Sorry there are no job vacancies at the moment, "
        "please keep checking with us. Copyright Public Service Commission.",
        is_doc=False,
    )


def test_generic_titles_are_identified():
    assert gov_quality.is_generic_title("Careers")
    assert gov_quality.is_generic_title("Click Here to Download Advert")
    assert gov_quality.is_generic_title("Vacancies | Example Commission")
    assert not gov_quality.is_generic_title("Senior Accountant")
    assert not gov_quality.is_generic_title(
        "COMMISSION SECRETARY/CHIEF EXECUTIVE OFFICER - KNCHR"
    )


def test_docx_text_extraction():
    xml = (
        '<w:document xmlns:w="http://schemas.openxmlformats.org/'
        'wordprocessingml/2006/main"><w:body><w:p><w:r>'
        "<w:t>Applications are invited for the position of Driver.</w:t>"
        "</w:r></w:p></w:body></w:document>"
    )
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("word/document.xml", xml)
    text = gov_careers._extract_document_text_from_bytes(
        "https://example.go.ke/JobAdverts/driver.docx", buffer.getvalue()
    )
    assert "Applications are invited" in text


class _FakeResponse:
    def __init__(self, url, status_code=200, text=""):
        self.url = url
        self.status_code = status_code
        self.text = text
        self.content = text.encode("utf-8")


class _FakeClient:
    def __init__(self, pages):
        self.pages = pages

    def get(self, url):
        page = self.pages.get(url)
        if page is None:
            return _FakeResponse(url, status_code=404, text="not found")
        if isinstance(page, Exception):
            raise page
        return page

    def close(self):
        pass


def test_ingest_filters_listing_links_and_resolves_application_url(
    db_session_factory, monkeypatch
):
    monkeypatch.setattr(gov_quality, "_resolved_host_is_public", lambda host: True)
    list_html = """
    <html><body>
      <a href="#main-content">Skip to content</a>
      <a href="/careers/#main-content">Careers</a>
      <a href="https://facebook.com/sharer/sharer.php?u=x">Share</a>
      <a href="/IdentityVerification.aspx">Login</a>
      <a href="/vacancies/senior-accountant">Senior Accountant</a>
    </body></html>
    """
    detail_html = """
    <html><head><title>Senior Accountant - Example Commission</title></head>
    <body><main>
      <h1>Senior Accountant</h1>
      <p>Applications are invited for the position of Senior Accountant.
      Qualifications: CPA(K), three years experience. Duties: prepare monthly
      management accounts. Closing date 30 January 2026.</p>
      <a href="https://erecruitment.example.go.ke/apply/123">Apply now</a>
    </main></body></html>
    """
    pages = {
        "https://example.go.ke/careers": _FakeResponse(
            "https://example.go.ke/careers", 200, list_html
        ),
        "https://example.go.ke/vacancies/senior-accountant": _FakeResponse(
            "https://example.go.ke/vacancies/senior-accountant", 200, detail_html
        ),
    }
    monkeypatch.setattr(gov_careers.httpx, "Client", lambda *a, **k: _FakeClient(pages))

    db = db_session_factory()
    stats = {}
    added = gov_careers.ingest_gov_careers(
        db,
        name="Example Commission",
        org="Example Commission",
        list_urls=["https://example.go.ke/careers/#main-content"],
        retries=0,
        _stats=stats,
    )
    assert added == 1
    job = db.query(JobPost).one()
    assert job.url == "https://example.go.ke/vacancies/senior-accountant"
    assert job.source_url == job.url
    assert job.application_url == "https://erecruitment.example.go.ke/apply/123"
    assert job.title_raw == "Senior Accountant"
    assert stats["attempted"] == 2
    assert stats["failed"] == 0
    assert stats["links_matched"] == 1


def test_ingest_never_stores_listing_page_as_job(db_session_factory, monkeypatch):
    monkeypatch.setattr(gov_quality, "_resolved_host_is_public", lambda host: True)
    list_html = """
    <html><head><title>Careers</title></head><body><main>
      <h1>Careers</h1>
      <p>Applications are invited for the position of Senior Accountant.
      Qualifications: CPA(K). Duties: accounting. Closing date 30 Jan 2026.</p>
      <a href="/careers/#main-content">Careers</a>
    </main></body></html>
    """
    pages = {
        "https://example.go.ke/careers": _FakeResponse(
            "https://example.go.ke/careers", 200, list_html
        )
    }
    monkeypatch.setattr(gov_careers.httpx, "Client", lambda *a, **k: _FakeClient(pages))

    db = db_session_factory()
    added = gov_careers.ingest_gov_careers(
        db,
        name="Example Commission",
        org="Example Commission",
        list_urls=["https://example.go.ke/careers"],
        retries=0,
    )
    assert added == 0
    assert db.query(JobPost).count() == 0


def test_ingest_blocks_private_ip_links_and_records_failure(
    db_session_factory, monkeypatch
):
    monkeypatch.setattr(gov_quality, "_resolved_host_is_public", lambda host: True)
    list_html = """
    <html><body>
      <a href="http://10.10.10.14/PSC/">Open Vacancies</a>
    </body></html>
    """
    pages = {
        "https://example.go.ke/careers": _FakeResponse(
            "https://example.go.ke/careers", 200, list_html
        )
    }
    monkeypatch.setattr(gov_careers.httpx, "Client", lambda *a, **k: _FakeClient(pages))

    db = db_session_factory()
    stats = {}
    added = gov_careers.ingest_gov_careers(
        db,
        name="Example Commission",
        org="Example Commission",
        list_urls=["https://example.go.ke/careers"],
        retries=0,
        _stats=stats,
    )
    assert added == 0
    assert stats["attempted"] == 1
    assert stats["succeeded"] == 1
    assert stats["links_matched"] == 0


def test_redirect_target_checked_before_second_request(monkeypatch):
    httpx = gov_careers.httpx
    visited = []

    def respond(request):
        visited.append(str(request.url))
        return httpx.Response(302, headers={"Location": "https://localhost/"})

    monkeypatch.setattr(gov_quality, "_resolved_host_is_public", lambda host: True)
    with httpx.Client(
        transport=httpx.MockTransport(respond),
        follow_redirects=True,
        event_hooks={"request": [gov_careers._validate_request_target]},
    ) as client:
        with pytest.raises(ValueError, match="Blocked non-public"):
            client.get("https://example.org/jobs")
    assert visited == ["https://example.org/jobs"]
