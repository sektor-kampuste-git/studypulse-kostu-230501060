"""OpenAI uyumlu API sunan her sağlayıcı için istemci.

OpenRouter, Gemini (OpenAI uyumlu uç nokta), Groq ve Ollama aynı protokolü konuşur;
hangisinin kullanılacağına yalnızca ortam değişkenleri karar verir.
"""

from __future__ import annotations

import logging
import time

from studypulse.config import Settings
from studypulse.llm.base import LLMResponse, Message, ProviderError

TRANSIENT_STATUS = {408, 429, 500, 502, 503, 504}
PRICE_PER_M = {"input": 0.25, "output": 1.50}  # gemini-3.1-flash-lite liste fiyatı (USD), log için
log = logging.getLogger("studypulse.llm")


class OpenAICompatibleClient:
    """``LLMClient`` arayüzünün OpenAI SDK'sı ile gerçeklenmesi."""

    def __init__(self, settings: Settings, model: str | None = None) -> None:
        """İstemciyi ayarlardan kurar. Ağ bağlantısı ilk çağrıda açılır.

        Args:
            settings: ``Settings.from_env()`` ile okunmuş ayarlar.
            model: Verilirse ``LLM_MODEL`` yerine bu model kullanılır (yedek model için).
        """
        from openai import OpenAI  # testlerin openai kurulu olmadan çalışabilmesi için

        self._settings = settings
        self.model = model or settings.llm_model
        self._client = OpenAI(
            base_url=str(settings.llm_base_url),
            api_key=settings.llm_api_key.get_secret_value(),
            timeout=60,
            max_retries=2,
        )

    def complete(self, messages: list[Message], *, json_mode: bool = False) -> LLMResponse:
        """Mesajları sağlayıcıya gönderir; ``max_tokens`` sınırı her çağrıda uygulanır."""
        kwargs: dict = {
            "model": self.model,
            "messages": messages,
            "max_tokens": self._settings.llm_max_tokens,
            "temperature": self._settings.llm_temperature,
        }
        if json_mode:
            kwargs["response_format"] = {"type": "json_object"}
        if self._settings.llm_reasoning_effort:
            # Gemini 3 modelleri cevaptan önce "düşünür"; "minimal" bu süreyi ve token
            # maliyetini en aza indirir (özet/soru üretimi için yeterli).
            kwargs["reasoning_effort"] = self._settings.llm_reasoning_effort

        import openai

        started = time.perf_counter()
        try:
            response = self._client.chat.completions.create(**kwargs)
        except openai.APIStatusError as err:
            transient = err.status_code in TRANSIENT_STATUS
            text = (
                "Yapay zekâ servisi şu an yoğun; biraz sonra tekrar dene."
                if transient
                else f"Yapay zekâ servisi isteği reddetti (kod {err.status_code})."
            )
            raise ProviderError(text, transient=transient, status=err.status_code) from err
        except (openai.APIConnectionError, openai.APITimeoutError) as err:
            raise ProviderError(
                "Yapay zekâ servisine ulaşılamadı; bağlantını kontrol edip tekrar dene.",
                transient=True,
            ) from err
        usage = response.usage
        tin = getattr(usage, "prompt_tokens", 0) or 0
        tout = getattr(usage, "completion_tokens", 0) or 0
        log.info(
            "model=%s girdi=%d çıktı=%d süre=%.1fs tahmini=$%.5f",
            self.model, tin, tout, time.perf_counter() - started,
            tin / 1e6 * PRICE_PER_M["input"] + tout / 1e6 * PRICE_PER_M["output"],
        )
        return LLMResponse(
            text=response.choices[0].message.content or "",
            model=response.model or self.model,
            input_tokens=getattr(usage, "prompt_tokens", 0) or 0,
            output_tokens=getattr(usage, "completion_tokens", 0) or 0,
        )
