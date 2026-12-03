"""OpenAI uyumlu API sunan her sağlayıcı için istemci.

OpenRouter, Gemini (OpenAI uyumlu uç nokta), Groq ve Ollama aynı protokolü konuşur;
hangisinin kullanılacağına yalnızca ortam değişkenleri karar verir.
"""

from __future__ import annotations

from studypulse.config import Settings
from studypulse.llm.base import LLMResponse, Message


class OpenAICompatibleClient:
    """``LLMClient`` arayüzünün OpenAI SDK'sı ile gerçeklenmesi."""

    def __init__(self, settings: Settings) -> None:
        """İstemciyi ayarlardan kurar. Ağ bağlantısı ilk çağrıda açılır.

        Args:
            settings: ``Settings.from_env()`` ile okunmuş ayarlar.
        """
        from openai import OpenAI  # testlerin openai kurulu olmadan çalışabilmesi için

        self._settings = settings
        self._client = OpenAI(
            base_url=str(settings.llm_base_url),
            api_key=settings.llm_api_key.get_secret_value(),
            timeout=60,
            max_retries=2,
        )

    def complete(self, messages: list[Message], *, json_mode: bool = False) -> LLMResponse:
        """Mesajları sağlayıcıya gönderir; ``max_tokens`` sınırı her çağrıda uygulanır."""
        kwargs: dict = {
            "model": self._settings.llm_model,
            "messages": messages,
            "max_tokens": self._settings.llm_max_tokens,
            "temperature": self._settings.llm_temperature,
        }
        if json_mode:
            kwargs["response_format"] = {"type": "json_object"}

        response = self._client.chat.completions.create(**kwargs)
        usage = response.usage
        return LLMResponse(
            text=response.choices[0].message.content or "",
            model=response.model or self._settings.llm_model,
            input_tokens=getattr(usage, "prompt_tokens", 0) or 0,
            output_tokens=getattr(usage, "completion_tokens", 0) or 0,
        )
