"""Shared CSV formula-injection sanitizer (M-02)."""

DANGEROUS_PREFIXES = ("=", "+", "-", "@")


def sanitize_csv_value(value):
    """Prefix a value with an apostrophe if it starts with a formula trigger."""
    if isinstance(value, str) and value and value[0] in DANGEROUS_PREFIXES:
        return "'" + value
    return value
