from __future__ import annotations

from app.normalization.skills import extract_skills


def test_skill_denylist_filters_known_noise():
    text = (
        "We need a data analyst with Python and SQL. "
        "Avoid noise like Scholastic Read 180 and PD 5500 Standard, plus Z39.50 Standard."
    )
    skills = [s.lower() for s in extract_skills(text)]

    assert "python" in skills
    assert "sql" in skills

    assert "scholastic read 180" not in skills
    assert "pd 5500 standard" not in skills
    assert "z39.50 standard" not in skills


def test_skillner_ngram_min_confidence_env_var_does_not_break_patterns(monkeypatch):
    # Even if SkillNER is enabled with an aggressive threshold, our deterministic
    # pattern/custom extraction should still contribute.
    monkeypatch.setenv("SKILL_EXTRACTOR_MODE", "skillner")
    monkeypatch.setenv("SKILLNER_NGRAM_MIN_CONFIDENCE", "0.99")

    text = "Looking for a data analyst with SQL, Python, and Power BI."
    skills = [s.lower() for s in extract_skills(text)]

    # These are pattern hits; they should survive regardless of SkillNER settings.
    assert "python" in skills
    assert "sql" in skills
    assert "power bi" in skills


def test_ambiguous_skill_contexts_and_later_valid_evidence():
    from app.normalization.skills import extract_skills_detailed

    noise = (
        "Submit a curriculum vitae. Study food security and issue security seals. "
        "Investigate ML/TF and ML / TF risks."
    )
    targets = {"teaching", "machine learning", "cybersecurity"}
    assert not targets.intersection(extract_skills_detailed(noise))
    text = noise + " Design a curriculum for ML models and network security."
    skills = extract_skills_detailed(text)
    for name, evidence in (
        ("teaching", "curriculum"),
        ("machine learning", "ML"),
        ("cybersecurity", "network security"),
    ):
        item = skills[name]
        assert item["start"] >= len(noise)
        assert text[item["start"] : item["end"]] == evidence
        assert item["confidence"] > 0


def test_explicit_security_terms_remain_supported():
    for term in ("cybersecurity", "cyber security", "infosec", "information security"):
        assert "cybersecurity" in extract_skills(term)
