"""Ayar katmanı testleri. Ağ bağlantısı gerektirmez."""

import pytest

from studypulse.config import ConfigError, Settings

VALID_ENV = {
    "LLM_BASE_URL": "https://openrouter.ai/api/v1",
    "LLM_API_KEY": "sk-test-123",
    "LLM_MODEL": "google/gemini-2.5-flash",
}


def test_valid_env_loads_with_defaults():
    settings = Settings.from_env(VALID_ENV)
    assert settings.llm_model == "google/gemini-2.5-flash"
    assert settings.llm_max_tokens == 1024


def test_missing_variable_is_reported_by_name():
    env = {k: v for k, v in VALID_ENV.items() if k != "LLM_MODEL"}
    with pytest.raises(ConfigError, match="LLM_MODEL"):
        Settings.from_env(env)


def test_placeholder_key_is_rejected():
    env = {**VALID_ENV, "LLM_API_KEY": "buraya-anahtarinizi-yazin"}
    with pytest.raises(ConfigError):
        Settings.from_env(env)


def test_api_key_never_appears_in_repr():
    settings = Settings.from_env(VALID_ENV)
    assert "sk-test-123" not in repr(settings)
    assert "sk-test-123" not in str(settings.model_dump())


def test_max_tokens_out_of_range_is_rejected():
    env = {**VALID_ENV, "LLM_MAX_TOKENS": "999999"}
    with pytest.raises(ConfigError):
        Settings.from_env(env)


def test_embedding_falls_back_to_chat_provider():
    settings = Settings.from_env(VALID_ENV)
    assert settings.embedding_model == "gemini-embedding-001"
    assert settings.effective_embedding_base_url.startswith("https://openrouter.ai")
    assert settings.effective_embedding_api_key == "sk-test-123"


def test_separate_embedding_provider_is_used_when_given():
    env = {**VALID_ENV, "EMBEDDING_BASE_URL": "http://localhost:11434/v1", "EMBEDDING_API_KEY": "x"}
    settings = Settings.from_env(env)
    assert settings.effective_embedding_base_url.startswith("http://localhost:11434")


def test_database_is_optional_and_detected():
    assert not Settings.from_env(VALID_ENV).database_enabled
    env = {**VALID_ENV, "SUPABASE_URL": "https://abc.supabase.co", "SUPABASE_KEY": "sb_publishable_x"}
    settings = Settings.from_env(env)
    assert settings.database_enabled
    assert "sb_publishable_x" not in repr(settings)


def test_invalid_url_error_names_the_variable():
    env = {**VALID_ENV, "SUPABASE_URL": "abc.supabase.co", "SUPABASE_KEY": "k"}
    with pytest.raises(ConfigError, match="SUPABASE_URL"):
        Settings.from_env(env)


def test_quotes_and_spaces_in_env_values_are_tolerated():
    env = {**VALID_ENV, "LLM_MODEL": ' "gemini-3.1-flash-lite" '}
    assert Settings.from_env(env).llm_model == "gemini-3.1-flash-lite"


def test_fallback_model_is_optional():
    assert Settings.from_env(VALID_ENV).llm_fallback_model is None
    env = {**VALID_ENV, "LLM_FALLBACK_MODEL": "gemini-3-flash-preview"}
    assert Settings.from_env(env).llm_fallback_model == "gemini-3-flash-preview"


def test_reasoning_effort_is_validated():
    assert Settings.from_env({**VALID_ENV, "LLM_REASONING_EFFORT": "minimal"}).llm_reasoning_effort == "minimal"
    with pytest.raises(ConfigError, match="LLM_REASONING_EFFORT"):
        Settings.from_env({**VALID_ENV, "LLM_REASONING_EFFORT": "çok"})


def test_fallback_can_live_on_another_provider():
    """Birincil Groq, yedek Gemini: yedeğin adresi, anahtarı ve düşünme ayarı ayrı okunur."""
    s = Settings.from_env({
        "LLM_BASE_URL": "https://api.groq.com/openai/v1", "LLM_API_KEY": "gsk-test",
        "LLM_MODEL": "openai/gpt-oss-120b", "LLM_REASONING_EFFORT": "low",
        "LLM_FALLBACK_MODEL": "gemini-3.1-flash-lite",
        "LLM_FALLBACK_BASE_URL": "https://generativelanguage.googleapis.com/v1beta/openai/",
        "LLM_FALLBACK_API_KEY": "AIza-test", "LLM_FALLBACK_REASONING_EFFORT": "minimal",
    })
    assert "groq" in str(s.llm_base_url) and "googleapis" in str(s.llm_fallback_base_url)
    assert s.llm_fallback_api_key.get_secret_value() == "AIza-test"
    assert "AIza-test" not in repr(s)
    assert s.llm_fallback_reasoning_effort == "minimal"
