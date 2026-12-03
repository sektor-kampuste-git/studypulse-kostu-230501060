"""Uygulama ayarları.

Tüm gizli bilgiler ve sağlayıcıya özel değerler ortam değişkenlerinden okunur.
Kodun hiçbir yerinde API anahtarı, model adı ya da sağlayıcı adresi sabit yazılmaz;
böylece aynı kod OpenRouter, Gemini, Groq veya Ollama ile değişiklik yapmadan çalışır.
"""

from __future__ import annotations

import os
from collections.abc import Mapping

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
        if missing:
            raise ConfigError(f"Eksik ortam değişkenleri: {', '.join(missing)}")
        try:
            return cls(**raw)
        except ValidationError as exc:
            raise ConfigError(f"Geçersiz ayar: {exc.errors()[0]['msg']}") from exc
