"""AUD-34: the JWT signing key never falls back to a public value."""

import pytest

from app.core.config import resolve_secret_key, settings

STRONG = "k" * 48


@pytest.mark.parametrize("env", ["production", "prod", " Production "])
@pytest.mark.parametrize(
    "value",
    [
        None,
        "",
        "   ",
        "your-secret-key-change-in-production",
        "your-secret-key-change-in-production-make-it-long-and-random",
        "short-key",
    ],
)
def test_production_refuses_weak_or_missing_key(env, value):
    with pytest.raises(RuntimeError, match="SECRET_KEY"):
        resolve_secret_key(value, env)


def test_production_error_does_not_echo_the_key():
    with pytest.raises(RuntimeError) as exc:
        resolve_secret_key("tiny-secret", "production")
    assert "tiny-secret" not in str(exc.value)


def test_production_keeps_strong_key():
    assert resolve_secret_key(STRONG, "production") == STRONG


@pytest.mark.parametrize("value", [None, "your-secret-key-change-in-production"])
def test_dev_uses_random_key_not_placeholder(value):
    first = resolve_secret_key(value, "dev")
    second = resolve_secret_key(value, "dev")
    assert len(first) >= 32
    assert "change-in-production" not in first
    assert first != second


def test_dev_keeps_strong_key():
    assert resolve_secret_key(STRONG, "dev") == STRONG


def test_loaded_settings_never_use_placeholder():
    assert "change-in-production" not in settings.SECRET_KEY
    assert len(settings.SECRET_KEY) >= 32
