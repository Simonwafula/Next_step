"""TODO-F01: CV upload, deterministic extraction, and reviewed import."""

from io import BytesIO
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile
from xml.sax.saxutils import escape

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.api.user_routes import router as user_router
from app.db.database import get_db
from app.db.models import (
    CandidateEvidence,
    User,
    UserProfile,
    VerificationProvenance,
)
from app.services.auth_service import auth_service
from app.services.cv_import_service import (
    CV_IMPORT_VERSION,
    MAX_CV_BYTES,
    CvImportError,
    extract_cv_text,
    parse_cv_text,
)

FRONTEND = Path(__file__).resolve().parents[2] / "frontend"

SAMPLE_CV = """JANE WANJIKU DOE
Current Role: Data Analyst
Location: Nairobi, Kenya
LinkedIn: https://www.linkedin.com/in/janedoe
Portfolio: https://github.com/janedoe

Professional Summary
Detail-oriented analyst with 4 years of experience turning data into decisions.

Skills
Proficient in Python and SQL with strong Excel skills
Power BI (advanced), Communication

Work Experience
Data Analyst
Acme Analytics Ltd | Jan 2022 - Present
- Built dashboards in Power BI and Excel
- Wrote SQL queries for reporting
Junior Analyst | Beta Consulting | Jun 2020 - Dec 2021
Cleaned data with Python and Excel

Education
BSc Economics, University of Nairobi (2016 - 2020)

Projects
Sales Dashboard
Built an interactive Power BI dashboard for regional sales.

Certifications
Google Data Analytics Certificate - Coursera
"""


def _make_pdf(lines: list[str]) -> bytes:
    def esc(value: str) -> str:
        return value.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")

    parts = ["BT", "/F1 11 Tf", "72 760 Td"]
    for index, line in enumerate(lines):
        if index:
            parts.append("0 -14 Td")
        parts.append(f"({esc(line)}) Tj")
    parts.append("ET")
    stream = "\n".join(parts).encode("latin-1")
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        (
            b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            b"/Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>"
        ),
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        (
            b"<< /Length "
            + str(len(stream)).encode()
            + b" >>\nstream\n"
            + stream
            + b"\nendstream"
        ),
    ]
    out = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for number, obj in enumerate(objects, start=1):
        offsets.append(len(out))
        out.extend(f"{number} 0 obj\n".encode())
        out.extend(obj)
        out.extend(b"\nendobj\n")
    xref_pos = len(out)
    out.extend(f"xref\n0 {len(objects) + 1}\n".encode())
    out.extend(b"0000000000 65535 f \n")
    for offset in offsets[1:]:
        out.extend(f"{offset:010d} 00000 n \n".encode())
    out.extend(
        (
            f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\n"
            f"startxref\n{xref_pos}\n%%EOF\n"
        ).encode()
    )
    return bytes(out)


def _make_docx(lines: list[str]) -> bytes:
    namespace = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
    paragraphs = "".join(
        (f'<w:p><w:r><w:t xml:space="preserve">{escape(line)}</w:t></w:r></w:p>')
        for line in lines
    )
    document = (
        f'<?xml version="1.0" encoding="UTF-8"?>'
        f'<w:document xmlns:w="{namespace}"><w:body>{paragraphs}</w:body></w:document>'
    )
    out = BytesIO()
    with ZipFile(out, "w", ZIP_DEFLATED) as archive:
        archive.writestr(
            "[Content_Types].xml",
            '<?xml version="1.0"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"/>',
        )
        archive.writestr("word/document.xml", document)
    return out.getvalue()


def _seed_user(
    db_session_factory,
    *,
    email: str,
    full_name: str,
    current_role: str | None = None,
    skills: dict | None = None,
    locations: list[str] | None = None,
) -> int:
    db = db_session_factory()
    user = User(
        uuid=f"cv-{email}",
        email=email,
        hashed_password="not-used",
        full_name=full_name,
        subscription_tier="basic",
        is_active=True,
        is_verified=True,
    )
    db.add(user)
    db.flush()
    db.add(
        UserProfile(
            user_id=user.id,
            current_role=current_role,
            skills=skills or {},
            preferred_locations=locations or [],
        )
    )
    db.commit()
    user_id = user.id
    db.close()
    return user_id


def _auth_headers(user_id: int) -> dict[str, str]:
    token = auth_service.create_access_token({"sub": str(user_id)})
    return {"Authorization": f"Bearer {token}"}


def _create_app(db_session_factory) -> FastAPI:
    app = FastAPI()
    app.include_router(user_router, prefix="/api/users")

    def override_get_db():
        db = db_session_factory()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    return app


def _upload(client: TestClient, headers: dict[str, str], filename: str, content: bytes):
    return client.post(
        "/api/users/cv/preview",
        files={"file": (filename, content, "application/octet-stream")},
        headers=headers,
    )


def test_parse_sample_cv_extracts_profile_skills_education_and_evidence():
    parsed = parse_cv_text(SAMPLE_CV)

    profile = parsed["profile"]
    assert profile["full_name"] == "Jane Wanjiku Doe"
    assert profile["current_role"] == "Data Analyst"
    assert profile["experience_level"] == "mid"
    assert "BSc Economics, University of Nairobi" in profile["education"]
    assert profile["preferred_locations"] == ["Nairobi"]
    assert profile["linkedin_url"] == "https://www.linkedin.com/in/janedoe"
    assert profile["portfolio_url"] == "https://github.com/janedoe"
    assert "analyst" in profile["career_goals"].lower()
    assert {
        "python",
        "sql",
        "excel",
        "power bi",
        "communication",
    } <= set(profile["skills"])
    assert all(0 < value <= 1 for value in profile["skills"].values())

    evidence = parsed["evidence"]
    work = [item for item in evidence if item["evidence_type"] == "informal_work"]
    projects = [item for item in evidence if item["evidence_type"] == "project"]
    certs = [item for item in evidence if item["evidence_type"] == "certification"]
    assert len(work) == 2
    assert work[0]["title"] == "Data Analyst | Acme Analytics Ltd"
    assert work[0]["start_date"] == "2022-01"
    assert work[0]["end_date"] == "present"
    assert {"power bi", "excel", "sql"} <= set(work[0]["skills_demonstrated"])
    assert work[1]["start_date"] == "2020-06"
    assert work[1]["end_date"] == "2021-12"
    assert [item["title"] for item in projects] == ["Sales Dashboard"]
    assert {"sales", "power bi"} <= set(projects[0]["skills_demonstrated"])
    assert certs[0]["title"] == "Google Data Analytics Certificate - Coursera"

    # A contact link is a profile URL, not a fabricated portfolio evidence item.
    assert all("github.com" not in item["title"].lower() for item in evidence)

    # Every suggestion has a confidence and a source span for review.
    assert parsed["field_evidence"]["skills"]["confidence"] == 0.85
    assert "Python" in parsed["field_evidence"]["skills"]["evidence"]
    assert parsed["field_evidence"]["education"]["evidence"]
    assert all(item["evidence_span"] for item in evidence)
    assert parsed["warnings"] == []


def test_parse_handles_based_in_parenthesised_dates_and_inherited_skills():
    text = """Jane Doe
Based in Mombasa
Skills
Proficient in Python and SQL with strong Excel skills
Customer Service, Microsoft Office, Monitoring & Evaluation

Experience
Data Analyst at Acme Ltd (Jan 2022 - Present)
- Built monthly reports

Business Analyst | Beta Ltd
Jan 2021 - Dec 2021
- Collected requirements
"""
    parsed = parse_cv_text(text)
    profile = parsed["profile"]
    assert profile["full_name"] == "Jane Doe"
    assert profile["preferred_locations"] == ["Mombasa"]
    assert {
        "python",
        "sql",
        "excel",
        "customer service",
        "microsoft office",
        "monitoring & evaluation",
    } <= set(profile["skills"])
    assert all("with" not in skill for skill in profile["skills"])

    evidence = parsed["evidence"]
    assert [item["title"] for item in evidence] == [
        "Data Analyst at Acme Ltd",
        "Business Analyst | Beta Ltd",
    ]
    assert evidence[0]["end_date"] == "present"
    assert evidence[0]["description"] == "Built monthly reports"
    assert evidence[1]["start_date"] == "2021-01"
    assert evidence[1]["end_date"] == "2021-12"


def test_extract_pdf_docx_and_txt():
    lines = [
        "Jane Doe",
        "Current Role: Data Analyst",
        "Skills",
        "Python, SQL, Excel, Communication",
        "Work Experience",
        "Data Analyst | Acme Ltd",
        "Jan 2022 - Present",
        "- Built dashboards with Excel",
        "Education",
        "BSc Computer Science, University of Nairobi",
    ]
    for filename, content in (
        ("cv.txt", "\n".join(lines).encode("utf-8")),
        ("cv.pdf", _make_pdf(lines)),
        ("cv.docx", _make_docx(lines)),
    ):
        text, file_type = extract_cv_text(filename, content)
        assert text
        assert file_type == filename.rsplit(".", 1)[-1]
        assert "Jane Doe" in text
        parsed = parse_cv_text(text)
        assert parsed["profile"]["full_name"] == "Jane Doe"
        assert parsed["profile"]["current_role"] == "Data Analyst"
        assert {
            "python",
            "sql",
            "excel",
            "communication",
        } <= set(parsed["profile"]["skills"].keys())
        assert "BSc Computer Science" in parsed["profile"]["education"]
        assert parsed["evidence"][0]["title"] == "Data Analyst | Acme Ltd"


def test_extract_txt_decodes_latin1_and_truncates_long_text():
    latin1_text, _ = extract_cv_text(
        "cv.txt", "Skill: Caf\xe9 analytics\nPython".encode("latin-1")
    )
    assert "Caf\xe9" in latin1_text

    long_text, _ = extract_cv_text("cv.txt", b"a" * 60_000)
    assert len(long_text) == 50_000


def test_extract_rejects_unsupported_empty_oversized_and_malformed_files():
    with pytest.raises(CvImportError) as exc:
        extract_cv_text("cv.exe", b"MZ")
    assert (exc.value.status_code, "Unsupported" in exc.value.detail) == (415, True)

    with pytest.raises(CvImportError) as exc:
        extract_cv_text("cv.txt", b"")
    assert exc.value.status_code == 422

    with pytest.raises(CvImportError) as exc:
        extract_cv_text("cv.txt", b"a" * (MAX_CV_BYTES + 1))
    assert exc.value.status_code == 413

    with pytest.raises(CvImportError) as exc:
        extract_cv_text("cv.pdf", b"not a pdf")
    assert exc.value.status_code == 415

    with pytest.raises(CvImportError) as exc:
        extract_cv_text("cv.pdf", b"%PDF-1.7\nbroken")
    assert exc.value.status_code == 415

    # Scanned / blank PDFs have no extractable text.
    from pypdf import PdfWriter

    writer = PdfWriter()
    writer.add_blank_page(width=612, height=792)
    blank_pdf = BytesIO()
    writer.write(blank_pdf)
    with pytest.raises(CvImportError) as exc:
        extract_cv_text("cv.pdf", blank_pdf.getvalue())
    assert exc.value.status_code == 422
    assert "Scanned PDFs" in exc.value.detail

    # Password-protected PDFs fail with an actionable message.
    locked = PdfWriter()
    locked.add_blank_page(width=612, height=792)
    locked.encrypt("secret")
    locked_pdf = BytesIO()
    locked.write(locked_pdf)
    with pytest.raises(CvImportError) as exc:
        extract_cv_text("cv.pdf", locked_pdf.getvalue())
    assert exc.value.status_code == 422
    assert "Password-protected" in exc.value.detail


def test_extract_rejects_bad_docx_zip_xml_entities_and_size():
    with pytest.raises(CvImportError) as exc:
        extract_cv_text("cv.docx", b"not a zip")
    assert exc.value.status_code == 415

    missing = BytesIO()
    with ZipFile(missing, "w", ZIP_DEFLATED) as archive:
        archive.writestr("other.xml", "<root/>")
    with pytest.raises(CvImportError) as exc:
        extract_cv_text("cv.docx", missing.getvalue())
    assert exc.value.status_code == 415

    entity = BytesIO()
    with ZipFile(entity, "w", ZIP_DEFLATED) as archive:
        archive.writestr(
            "word/document.xml",
            '<?xml version="1.0"?><!DOCTYPE x [<!ENTITY y "boom">]><w:document/>',
        )
    with pytest.raises(CvImportError) as exc:
        extract_cv_text("cv.docx", entity.getvalue())
    assert exc.value.status_code == 415

    import app.services.cv_import_service as cv_module

    oversized = _make_docx(["Jane Doe", "x" * 200])
    original_limit = cv_module.MAX_DOCX_XML_BYTES
    cv_module.MAX_DOCX_XML_BYTES = 64
    try:
        with pytest.raises(CvImportError) as exc:
            extract_cv_text("cv.docx", oversized)
    finally:
        cv_module.MAX_DOCX_XML_BYTES = original_limit
    assert exc.value.status_code == 413


def test_preview_requires_auth_and_returns_payload_without_writing(
    db_session_factory,
):
    user_id = _seed_user(
        db_session_factory,
        email="jane.preview@example.com",
        full_name="Jane Preview",
    )
    app = _create_app(db_session_factory)

    with TestClient(app) as client:
        anonymous = client.post(
            "/api/users/cv/preview",
            files={"file": ("cv.txt", SAMPLE_CV.encode(), "text/plain")},
        )
        assert anonymous.status_code == 401

        response = _upload(
            client,
            _auth_headers(user_id),
            r"C:\Users\Jane\My CV.txt",
            SAMPLE_CV.encode(),
        )
        assert response.status_code == 200, response.text
        payload = response.json()
        assert payload["filename"] == "My CV.txt"
        assert payload["file_type"] == "txt"
        assert payload["profile"]["full_name"] == "Jane Wanjiku Doe"
        assert "python" in payload["profile"]["skills"]
        assert len(payload["evidence"]) == 4
        assert "text" not in payload
        assert SAMPLE_CV not in response.text

        bad = _upload(client, _auth_headers(user_id), "cv.txt", b"")
        assert bad.status_code == 422
        too_big = _upload(
            client,
            _auth_headers(user_id),
            "cv.txt",
            b"a" * (MAX_CV_BYTES + 1),
        )
        assert too_big.status_code == 413

    db = db_session_factory()
    profile = db.execute(
        select(UserProfile).where(UserProfile.user_id == user_id)
    ).scalar_one()
    assert profile.skills == {}
    assert profile.current_role is None
    assert db.execute(select(func.count(CandidateEvidence.id))).scalar_one() == 0
    assert db.execute(select(func.count(VerificationProvenance.id))).scalar_one() == 0
    db.close()


def test_apply_updates_only_current_user_and_is_idempotent(db_session_factory):
    owner_id = _seed_user(
        db_session_factory,
        email="jane.apply@example.com",
        full_name="Jane Old",
        current_role="Old Role",
        skills={"existing": 0.9, "python": 0.4},
        locations=["Mombasa"],
    )
    other_id = _seed_user(
        db_session_factory,
        email="bob.other@example.com",
        full_name="Bob Other",
        current_role="Other Role",
        skills={"b_only": 0.8},
        locations=["Kisumu"],
    )
    app = _create_app(db_session_factory)

    with TestClient(app) as client:
        preview_response = _upload(
            client,
            _auth_headers(owner_id),
            "jane-cv.txt",
            SAMPLE_CV.encode(),
        )
        assert preview_response.status_code == 200, preview_response.text
        preview = preview_response.json()
        payload = dict(preview["profile"])
        payload["full_name"] = "Jane W. Doe"
        payload["career_goals"] = "Lead analytics teams."
        payload["evidence"] = preview["evidence"]

        assert client.post("/api/users/cv/apply", json=payload).status_code == 401

        applied = client.post(
            "/api/users/cv/apply",
            json=payload,
            headers=_auth_headers(owner_id),
        )
        assert applied.status_code == 200, applied.text
        result = applied.json()
        assert result["full_name"] == "Jane W. Doe"
        assert result["evidence_created"] == 4
        assert result["evidence_skipped"] == 0
        assert {
            "full_name",
            "current_role",
            "experience_level",
            "education",
            "skills",
            "preferred_locations",
            "career_goals",
            "linkedin_url",
            "portfolio_url",
        } <= set(result["updated_fields"])
        assert result["profile_completeness"] > 0

        repeated = client.post(
            "/api/users/cv/apply",
            json=payload,
            headers=_auth_headers(owner_id),
        )
        assert repeated.status_code == 200, repeated.text
        repeat = repeated.json()
        assert repeat["updated_fields"] == []
        assert repeat["evidence_created"] == 0
        assert repeat["evidence_skipped"] == 4
        assert repeat["profile_completeness"] == result["profile_completeness"]

    db = db_session_factory()
    owner = db.get(User, owner_id)
    owner_profile = db.execute(
        select(UserProfile).where(UserProfile.user_id == owner_id)
    ).scalar_one()
    assert owner.full_name == "Jane W. Doe"
    assert owner_profile.current_role == "Data Analyst"
    assert owner_profile.experience_level == "mid"
    assert "BSc Economics" in owner_profile.education
    assert owner_profile.skills["existing"] == 0.9
    assert owner_profile.skills["python"] == 0.85
    assert owner_profile.skills["power bi"] == 0.85
    assert owner_profile.preferred_locations == ["Nairobi", "Mombasa"]
    assert owner_profile.linkedin_url == "https://www.linkedin.com/in/janedoe"
    assert owner_profile.portfolio_url == "https://github.com/janedoe"

    owner_evidence = (
        db.execute(
            select(CandidateEvidence).where(CandidateEvidence.user_id == owner_id)
        )
        .scalars()
        .all()
    )
    assert len(owner_evidence) == 4
    assert all(item.source == "cv_extracted" for item in owner_evidence)
    assert {item.evidence_type for item in owner_evidence} == {
        "informal_work",
        "project",
        "certification",
    }
    workflows = [
        item for item in owner_evidence if item.evidence_type == "informal_work"
    ]
    assert len(workflows) == 2
    provenance = (
        db.execute(
            select(VerificationProvenance).where(
                VerificationProvenance.evidence_id.in_(
                    [item.id for item in owner_evidence]
                )
            )
        )
        .scalars()
        .all()
    )
    assert len(provenance) == 4
    assert all(record.evidence_source == "cv_extracted" for record in provenance)
    assert all(record.assessment_version == CV_IMPORT_VERSION for record in provenance)
    assert all(0 < record.confidence <= 1 for record in provenance)

    other = db.get(User, other_id)
    other_profile = db.execute(
        select(UserProfile).where(UserProfile.user_id == other_id)
    ).scalar_one()
    assert other.full_name == "Bob Other"
    assert other_profile.current_role == "Other Role"
    assert other_profile.skills == {"b_only": 0.8}
    assert other_profile.preferred_locations == ["Kisumu"]
    assert (
        db.execute(
            select(func.count(CandidateEvidence.id)).where(
                CandidateEvidence.user_id == other_id
            )
        ).scalar_one()
        == 0
    )
    db.close()


def test_apply_rejects_invalid_payload_atomically(db_session_factory):
    user_id = _seed_user(
        db_session_factory,
        email="atomic.apply@example.com",
        full_name="Keep Name",
        current_role="Keep Role",
        skills={"keep": 0.5},
        locations=["Nairobi"],
    )
    app = _create_app(db_session_factory)
    good_evidence = {
        "evidence_type": "project",
        "title": "Valid Project",
        "description": "Should not persist when another item is invalid.",
    }

    bad_payloads = [
        {
            "full_name": "Changed Name",
            "current_role": "Changed Role",
            "skills": {"new": 0.8},
            "evidence": [
                good_evidence,
                {"evidence_type": "bogus_type", "title": "Bad Type"},
            ],
        },
        {
            "full_name": "Changed Name",
            "experience_level": "wizard",
        },
        {
            "full_name": "Changed Name",
            "linkedin_url": "javascript:alert(1)",
        },
        {
            "full_name": "Changed Name",
            "evidence": [
                good_evidence,
                {
                    "evidence_type": "project",
                    "title": "Bad Date",
                    "start_date": "2024-13",
                },
            ],
        },
        {
            "full_name": "Changed Name",
            "evidence": [
                good_evidence,
                {
                    "evidence_type": "project",
                    "title": "Bad URL",
                    "url": "javascript:alert(1)",
                },
            ],
        },
    ]

    with TestClient(app) as client:
        headers = _auth_headers(user_id)
        for payload in bad_payloads:
            response = client.post("/api/users/cv/apply", json=payload, headers=headers)
            assert response.status_code == 422, (payload, response.text)

    db = db_session_factory()
    user = db.get(User, user_id)
    profile = db.execute(
        select(UserProfile).where(UserProfile.user_id == user_id)
    ).scalar_one()
    assert user.full_name == "Keep Name"
    assert profile.current_role == "Keep Role"
    assert profile.skills == {"keep": 0.5}
    assert profile.preferred_locations == ["Nairobi"]
    assert db.execute(select(func.count(CandidateEvidence.id))).scalar_one() == 0
    assert db.execute(select(func.count(VerificationProvenance.id))).scalar_one() == 0
    db.close()


def test_dashboard_cv_import_ui_contract():
    html = (FRONTEND / "dashboard.html").read_text(encoding="utf-8")
    script = (FRONTEND / "js" / "dashboard-ui.js").read_text(encoding="utf-8")

    assert "onclick=" not in html
    for element_id in (
        "cvImportPanel",
        "cvUploadForm",
        "cvFileInput",
        "cvUploadBtn",
        "cvImportStatus",
        "cvPreviewPanel",
        "cvFullName",
        "cvCurrentRole",
        "cvExperience",
        "cvEducation",
        "cvSkills",
        "cvLocation",
        "cvCareerGoals",
        "cvLinkedin",
        "cvPortfolio",
        "cvEvidenceList",
        "cvApplyBtn",
        "cvCancelBtn",
    ):
        assert f'id="{element_id}"' in html, element_id

    assert 'accept=".pdf,.docx,.txt' in html
    assert "/users/cv/preview" in script
    assert "/users/cv/apply" in script
    assert "initCvImport(profile, me)" in script
    assert script.index(
        "initProfileEditForm(profile, me, auth.access_token);"
    ) < script.index("initCvImport(profile, me)")
    # Preview fields are editable controls; extracted evidence is built as DOM
    # text nodes rather than interpolated into HTML.
    cv_script = script[
        script.index("let currentCvPreview") : script.index(
            "// Delegated handlers keep inline JS off the dashboard markup."
        )
    ]
    assert "document.createElement('label')" in cv_script
    assert "textContent" in cv_script
    assert "innerHTML" not in cv_script
    assert "FormData()" in cv_script
    assert "Authorization: `Bearer " in cv_script
