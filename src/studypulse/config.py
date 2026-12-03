"""Uygulama ayarları.

Tüm gizli bilgiler ve sağlayıcıya özel değerler ortam değişkenlerinden okunur.
Kodun hiçbir yerinde API anahtarı, model adı ya da sağlayıcı adresi sabit yazılmaz;
böylece aynı kod OpenRouter, Gemini, Groq veya Ollama ile değişiklik yapmadan çalışır.
"""

from __future__ import annotations

import os
from collections.abc import Mapping
from typing import Literal

from pydantic import BaseModel, Field, HttpUrl, SecretStr, ValidationError, field_validator


class ConfigError(RuntimeError):
    """Ortam değişkenleri eksik veya hatalı olduğunda fırlatılır."""


class Settings(BaseModel):
    """Uygulamanın çalışması için gereken tüm ayarlar.

    Attributes:
        llm_base_url: OpenAI uyumlu sağlayıcının taban adresi.
        llm_api_key: Sağlayıcı anahtarı. ``SecretStr`` olduğu için loglarda görünmez.
        llm_model: Kullanılacak model adı (ör. ``google/gemini-2.5-flash``).
        llm_max_tokens: Tek bir cevapta üretilecek en fazla token; maliyet sınırıdır.
        llm_temperature: Cevapların ne kadar yaratıcı olacağı (0 = tutarlı).
    """

    llm_base_url: HttpUrl
    llm_api_key: SecretStr
    llm_model: str = Field(min_length=1)
    llm_max_tokens: int = Field(default=1024, ge=64, le=8192)
    llm_temperature: float = Field(default=0.2, ge=0.0, le=1.0)
    llm_fallback_model: str | None = None
    llm_reasoning_effort: Literal["none", "minimal", "low", "medium", "high"] | None = None
    # Yedek model başka bir sağlayıcıda olabilir (ör. birincil Groq, yedek Gemini).
    # Verilmezse yedek, birincil sağlayıcının adresini ve anahtarını kullanır.
    llm_fallback_base_url: HttpUrl | None = None
    llm_fallback_api_key: SecretStr | None = None
    llm_fallback_reasoning_effort: Literal["none", "minimal", "low", "medium", "high"] | None = None
    # Görev bazlı yönlendirme, ör. "ozet=yedek,asistan=ana" (bkz. llm/routing.py); boşsa hepsi ana
    llm_routes: str | None = None
    embedding_model: str = Field(default="gemini-embedding-001", min_length=1)
    embedding_base_url: HttpUrl | None = None
    embedding_api_key: SecretStr | None = None
    supabase_url: HttpUrl | None = None
    supabase_key: SecretStr | None = None

    @property
    def database_enabled(self) -> bool:
        """Supabase ayarları verilmişse True; değilse uygulama yalnızca oturumluk çalışır."""
        return self.supabase_url is not None and self.supabase_key is not None

    @property
    def effective_embedding_base_url(self) -> str:
        """Gömme sağlayıcısının adresi; ayrıca verilmemişse sohbet sağlayıcısınınki."""
        return str(self.embedding_base_url or self.llm_base_url)

    @property
    def effective_embedding_api_key(self) -> str:
        """Gömme anahtarı; ayrıca verilmemişse sohbet anahtarı kullanılır."""
        return (self.embedding_api_key or self.llm_api_key).get_secret_value()

    @field_validator("llm_routes")
    @classmethod
    def _routes_valid(cls, value: str | None) -> str | None:
        """Hatalı yönlendirme ayarı uygulama açılırken bildirilir, sessizce yok sayılmaz."""
        from studypulse.llm.routing import parse_routes

        parse_routes(value)
        return value

    @field_validator("llm_api_key")
    @classmethod
    def _key_not_placeholder(cls, value: SecretStr) -> SecretStr:
        """`.env.example` içindeki örnek değerin yanlışlıkla kullanılmasını engeller."""
        raw = value.get_secret_value().strip()
        if not raw or raw.startswith("buraya-"):
            raise ValueError("LLM_API_KEY boş ya da örnek değerde bırakılmış")
        return value

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None) -> Settings:
        """Ayarları ortam değişkenlerinden oluşturur.

        Args:
            env: Test için verilebilecek sözlük. Verilmezse ``os.environ`` kullanılır.

        Raises:
            ConfigError: Zorunlu bir değişken eksik ya da geçersizse.
        """
        source = os.environ if env is None else env
        raw = {
            "llm_base_url": source.get("LLM_BASE_URL"),
            "llm_api_key": source.get("LLM_API_KEY"),
            "llm_model": source.get("LLM_MODEL"),
            "llm_max_tokens": source.get("LLM_MAX_TOKENS", 1024),
            "llm_temperature": source.get("LLM_TEMPERATURE", 0.2),
        }
        missing = [name.upper() for name, val in raw.items() if val is None]
        optional = {
            "llm_fallback_model": source.get("LLM_FALLBACK_MODEL"),
            "llm_reasoning_effort": source.get("LLM_REASONING_EFFORT"),
            "llm_fallback_base_url": source.get("LLM_FALLBACK_BASE_URL"),
            "llm_fallback_api_key": source.get("LLM_FALLBACK_API_KEY"),
            "llm_fallback_reasoning_effort": source.get("LLM_FALLBACK_REASONING_EFFORT"),
            "llm_routes": source.get("LLM_ROUTES"),
            "embedding_model": source.get("EMBEDDING_MODEL"),
            "embedding_base_url": source.get("EMBEDDING_BASE_URL"),
            "embedding_api_key": source.get("EMBEDDING_API_KEY"),
            "supabase_url": source.get("SUPABASE_URL"),
            "supabase_key": source.get("SUPABASE_KEY"),
        }
        raw.update({k: v for k, v in optional.items() if v})
        # .env'de yanlışlıkla bırakılan boşluk ve tırnakları temizle
        raw = {k: v.strip().strip('"').strip("'") if isinstance(v, str) else v for k, v in raw.items()}
        if missing:
            raise ConfigError(f"Eksik ortam değişkenleri: {', '.join(missing)}")
        try:
            return cls(**raw)
        except ValidationError as exc:
            err = exc.errors()[0]
            field = str(err["loc"][0]).upper() if err["loc"] else "?"
            raise ConfigError(f"{field} geçersiz ({err['msg']})") from exc
