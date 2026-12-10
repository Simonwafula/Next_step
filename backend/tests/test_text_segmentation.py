"""AUD-27: recover field boundaries in glued scraped descriptions."""

from app.normalization.entities import extract_location_detailed
from app.normalization.locations import extract_location_raw
from app.normalization.text_segmentation import (
    clean_description,
    segment_glued_fields,
)

MYJOBMAG_GLUED = (
    "AssisstnatJob TypePart Time,RemoteQualificationBA/BSc/HND,Diploma,"
    "KCSEExperience1 yearLocationNairobiJob FieldAdministration / Facilities"
    "Salary RangeKSh 16,000 - KSh 30,000/month"
)

BRIGHTERMONDAY_GLUED = (
    ":Full TimeWorking Hours:8 to 5Applicant Location:Kenya"
    "Job descriptions & requirementsDepartment: Logistics"
    "Job Title: Logistics ManagerReports To: Head of Operations"
    "Job Location:\xa0\xa0\xa0\xa0 Nairobi"
)


def test_segments_glued_myjobmag_fields():
    segmented = segment_glued_fields(MYJOBMAG_GLUED)

    assert "\nJob Type: Part Time,Remote" in segmented
    assert "\nLocation: Nairobi" in segmented
    assert "\nJob Field: Administration" in segmented


def test_segments_glued_brightermonday_fields():
    segmented = segment_glued_fields(BRIGHTERMONDAY_GLUED)

    assert "\nWorking Hours: 8 to 5" in segmented
    assert "\nApplicant Location: Kenya" in segmented
    assert "\nJob Title: Logistics Manager" in segmented
    assert "\nJob Location: Nairobi" in segmented


def test_segmentation_leaves_prose_alone():
    prose = (
        "Our team works across Kenya and the region. The location of the "
        "office is flexible and experience with Excel is required."
    )

    assert segment_glued_fields(prose) == prose
    assert clean_description(prose) == prose


def test_segmentation_is_idempotent():
    once = segment_glued_fields(MYJOBMAG_GLUED)
    assert segment_glued_fields(once) == once


def test_clean_description_keeps_lines_and_drops_blank_ones():
    cleaned = clean_description("  Location:  Nairobi \n\n\n Salary:   KSh 1 \n")

    assert cleaned == "Location: Nairobi\nSalary: KSh 1"


def test_glued_text_yields_a_location():
    assert extract_location_raw(None, MYJOBMAG_GLUED) == "Nairobi"
    assert extract_location_raw(None, BRIGHTERMONDAY_GLUED) == "Nairobi"


def test_glued_company_line_is_not_read_as_a_location():
    description = (
        "Company: Machakos County Public Service BoardState: MachakosJob type:Full-Time"
    )
    entity = extract_location_detailed("Chief Executive Officer at Board", description)

    assert entity is not None
    assert entity["value"] == "Machakos"
    assert "Company" not in entity["evidence"]
