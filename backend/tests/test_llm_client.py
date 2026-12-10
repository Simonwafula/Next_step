"""AI-01: Gemini (Google AI Studio) / OpenAI chat client."""

from types import SimpleNamespace

import pytest

from app.services import ai_service as ai_module
from app.services import llm_client


@pytest.fixture(autouse=True)
def _clean_env(monkeypatch):
    for key in (
        "GEMINI_API_KEY",
        "GROQ_API_KEY",
        "OPENAI_API_KEY",
        "LLM_PROVIDER",
        "LLM_MODEL",
        "GROQ_MODEL",
    ):
        monkeypatch.delenv(key, raising=False)
    llm_client._client.cache_clear()


class _FakeCompletions:
    def __init__(self, sink, content="Practical advice."):
        self.sink, self.content = sink, content

    async def create(self, **kwargs):
        self.sink.append(kwargs)
        msg = SimpleNamespace(content=self.content)
        return SimpleNamespace(choices=[SimpleNamespace(message=msg)])


def _fake_openai(monkeypatch, sink, content="Practical advice."):
    created = []

    class FakeAsyncOpenAI:
        def __init__(self, **kwargs):
            created.append(kwargs)
            self.chat = SimpleNamespace(completions=_FakeCompletions(sink, content))

    import openai

    monkeypatch.setattr(openai, "AsyncOpenAI", FakeAsyncOpenAI)
    return created


def test_no_key_means_unconfigured():
    assert llm_client.llm_config() is None
    assert llm_client.llm_configured() is False


def test_gemini_is_default_when_key_present(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "g-key")
    monkeypatch.setenv("OPENAI_API_KEY", "o-key")
    cfg = llm_client.llm_config()
    assert cfg.provider == "gemini"
    assert cfg.base_url == llm_client.GEMINI_BASE_URL
    assert cfg.model == "gemini-flash-latest"


def test_provider_and_model_overrides(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "g-key")
    monkeypatch.setenv("OPENAI_API_KEY", "o-key")
    monkeypatch.setenv("LLM_PROVIDER", "openai")
    monkeypatch.setenv("LLM_MODEL", "gpt-4o")
    cfg = llm_client.llm_config()
    assert (cfg.provider, cfg.model, cfg.base_url) == ("openai", "gpt-4o", None)


@pytest.mark.asyncio
async def test_chat_calls_gemini_openai_compatible_endpoint(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "g-key")
    sink = []
    created = _fake_openai(monkeypatch, sink)

    text = await llm_client.chat("system", "user", max_tokens=100, temperature=0.2)

    assert text == "Practical advice."
    assert created[0]["base_url"] == llm_client.GEMINI_BASE_URL
    assert created[0]["api_key"] == "g-key"
    call = sink[0]
    assert call["model"] == "gemini-flash-latest"
    assert call["messages"][0] == {"role": "system", "content": "system"}
    assert call["max_tokens"] == 400  # reasoning headroom for Gemini


@pytest.mark.asyncio
async def test_chat_empty_response_raises(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "g-key")
    _fake_openai(monkeypatch, [], content="")
    with pytest.raises(llm_client.LLMUnavailable):
        await llm_client.chat("s", "u")


@pytest.mark.asyncio
async def test_career_advice_uses_configured_llm(monkeypatch):
    profile = SimpleNamespace(
        current_role="Accountant",
        experience_level="mid",
        education="BCom",
        skills={"excel": 1},
        career_goals="Finance manager",
        preferred_locations=["Nairobi"],
    )
    service = ai_module.AIService.__new__(ai_module.AIService)

    unconfigured = await service.generate_career_advice(profile, "Next step?")
    assert "not configured" in unconfigured

    monkeypatch.setenv("GEMINI_API_KEY", "g-key")
    sink = []
    _fake_openai(monkeypatch, sink, content="Get CPA Section 5.")
    advice = await service.generate_career_advice(profile, "Next step?")
    assert advice == "Get CPA Section 5."
    assert "Accountant" in sink[0]["messages"][1]["content"]


def test_groq_defaults_and_fallback_order(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "g-key")
    monkeypatch.setenv("GROQ_API_KEY", "q-key")
    monkeypatch.setenv("LLM_MODEL", "gemini-2.5-pro")
    configs = llm_client.llm_configs()
    assert [c.provider for c in configs] == ["gemini", "groq"]
    # LLM_MODEL applies to the primary only.
    assert configs[0].model == "gemini-2.5-pro"
    assert configs[1].model == "openai/gpt-oss-120b"
    assert configs[1].base_url == llm_client.GROQ_BASE_URL
    assert configs[1].api_key == "q-key"


def test_groq_can_be_primary_with_model_override(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "g-key")
    monkeypatch.setenv("GROQ_API_KEY", "q-key")
    monkeypatch.setenv("LLM_PROVIDER", "groq")
    monkeypatch.setenv("GROQ_MODEL", "llama-x")
    assert [c.provider for c in llm_client.llm_configs()] == ["groq", "gemini"]
    assert llm_client.llm_config().model == "llama-x"


def test_unknown_or_unkeyed_preferred_provider_is_ignored(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "q-key")
    monkeypatch.setenv("LLM_PROVIDER", "openai")
    assert [c.provider for c in llm_client.llm_configs()] == ["groq"]


def _routing_openai(monkeypatch, behaviour, sink):
    """Fake client whose result depends on the base_url (i.e. provider)."""

    class Completions:
        def __init__(self, base_url):
            self.base_url = base_url

        async def create(self, **kwargs):
            sink.append((self.base_url, kwargs))
            outcome = behaviour[self.base_url]
            if isinstance(outcome, Exception):
                raise outcome
            msg = SimpleNamespace(content=outcome)
            return SimpleNamespace(choices=[SimpleNamespace(message=msg)])

    class FakeAsyncOpenAI:
        def __init__(self, **kwargs):
            self.chat = SimpleNamespace(completions=Completions(kwargs["base_url"]))

    import openai

    monkeypatch.setattr(openai, "AsyncOpenAI", FakeAsyncOpenAI)


@pytest.mark.asyncio
async def test_region_blocked_gemini_falls_back_to_groq(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "g-key")
    monkeypatch.setenv("GROQ_API_KEY", "q-key")
    sink = []
    _routing_openai(
        monkeypatch,
        {
            llm_client.GEMINI_BASE_URL: RuntimeError("User location is not supported"),
            llm_client.GROQ_BASE_URL: "Groq answer.",
        },
        sink,
    )
    assert await llm_client.chat("s", "u", max_tokens=100) == "Groq answer."
    assert [base for base, _ in sink] == [
        llm_client.GEMINI_BASE_URL,
        llm_client.GROQ_BASE_URL,
    ]
    groq_call = sink[1][1]
    assert groq_call["model"] == "openai/gpt-oss-120b"
    assert groq_call["max_tokens"] == 400  # reasoning headroom


@pytest.mark.asyncio
async def test_empty_answer_falls_back_and_all_failures_raise(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "g-key")
    monkeypatch.setenv("GROQ_API_KEY", "q-key")
    sink = []
    _routing_openai(
        monkeypatch,
        {llm_client.GEMINI_BASE_URL: "", llm_client.GROQ_BASE_URL: "Fallback."},
        sink,
    )
    assert await llm_client.chat("s", "u") == "Fallback."

    llm_client._client.cache_clear()
    _routing_openai(
        monkeypatch,
        {
            llm_client.GEMINI_BASE_URL: RuntimeError("down"),
            llm_client.GROQ_BASE_URL: RuntimeError("429"),
        },
        [],
    )
    with pytest.raises(llm_client.LLMUnavailable):
        await llm_client.chat("s", "u")
