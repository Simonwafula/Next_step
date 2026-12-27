"""Tests for CSV formula-injection sanitizer (M-02)."""

from app.core.csv_sanitize import sanitize_csv_value


def test_dangerous_prefixes_get_apostrophe():
    for dangerous in ("=", "+", "-", "@"):
        assert (
            sanitize_csv_value(f"{dangerous}cmd|'calc'")
            == "'" + f"{dangerous}cmd|'calc'"
        )


def test_safe_value_unchanged():
    assert sanitize_csv_value("ordinary text") == "ordinary text"
    assert sanitize_csv_value("123") == "123"
    assert sanitize_csv_value("=1+1".strip()) == "'=1+1"


def test_empty_and_none_values_unchanged():
    assert sanitize_csv_value("") == ""
    assert sanitize_csv_value(None) is None
