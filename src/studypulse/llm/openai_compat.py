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
log = logging.getLogger("studypulse.llm")


class OpenAICompatibleClient:
    """``LLMClient`` arayüzünün OpenAI SDK'sı ile gerçeklenmesi."""

    def __init__(self, settings: Settings, model: str | None = None, *, fallback: bool = False) -> None:
        """İstemciyi ayarlardan kurar. Ağ bağlantısı ilk çağrıda açılır.

        Args:
            settings: ``Settings.from_env()`` ile okunmuş ayarlar.
            model: Verilirse ``LLM_MODEL`` yerine bu model kullanılır.
            fallback: True ise yedek sağlayıcının adresi, anahtarı ve düşünme ayarı kullanılır
                (``LLM_FALLBACK_*``; verilmemişlerse birincilinkiler).
        """
        from openai import OpenAI  # testlerin openai kurulu olmadan çalışabilmesi için

        self._settings = settings
        self.model = model or (settings.llm_fallback_model if fallback else None) or settings.llm_model
        base_url = (settings.llm_fallback_base_url if fallback else None) or settings.llm_base_url
        api_key = (settings.llm_fallback_api_key if fallback else None) or settings.llm_api_key
        self._reasoning = (
            settings.llm_fallback_reasoning_effort if fallback and settings.llm_fallback_base_url else None
        ) or settings.llm_reasoning_effort
        # Yedek varsa SDK kendi içinde beklemesin: hız sınırı (429) ya da meşguliyette hata hemen
        # FallbackClient'a dönsün, istek diğer sağlayıcıya geçsin. Groq ücretsiz katmanında dakikada
        # 8K token sınırı var; SDK'nın gizli beklemesi bir isteği 15-20 sn'ye uzatıyordu (iz kaydı, 3 Ara).
        has_backup = bool(settings.llm_fallback_model) and not fallback
        self._client = OpenAI(
            base_url=str(base_url),
            api_key=api_key.get_secret_value(),
            timeout=60,
            max_retries=0 if has_backup else 2,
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
        if self._reasoning:
            # Gemini 3 modelleri cevaptan önce "düşünür"; "minimal" bu süreyi ve token
            # maliyetini en aza indirir (özet/soru üretimi için yeterli).
            kwargs["reasoning_effort"] = self._reasoning

        import openai

        started = time.perf_counter()
        try:
            response = self._client.chat.completions.create(**kwargs)
        except openai.APIStatusError as err:
            # Groq, JSON modunda model geçersiz JSON üretirse 400 "json_validate_failed" döner;
            # bu isteğin hatası değil, üretimin hatasıdır: yeniden denenebilir (yedeğe geçilir).
            transient = err.status_code in TRANSIENT_STATUS or "json_validate_failed" in str(err)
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
        log.info("model=%s girdi=%d çıktı=%d süre=%.1fs", self.model, tin, tout, time.perf_counter() - started)
        return LLMResponse(
            text=response.choices[0].message.content or "",
            model=response.model or self.model,
            input_tokens=getattr(usage, "prompt_tokens", 0) or 0,
            output_tokens=getattr(usage, "completion_tokens", 0) or 0,
        )


def build_clients(settings: Settings) -> list[OpenAICompatibleClient]:
    """Model kademesi: birincil istemci ve (tanımlıysa) yedek istemci, sırayla."""
    clients = [OpenAICompatibleClient(settings)]
    if settings.llm_fallback_model:
        clients.append(OpenAICompatibleClient(settings, fallback=True))
    return clients


def build_router(settings: Settings):
    """Uygulamanın kullandığı istemci: görev bazlı yönlendirme + her rotada yedeğe geçiş.

    ``LLM_ROUTES`` boşsa bütün görevler ana sağlayıcıda başlar, meşgulse yedeğe geçer.
    "yedek" yazılan görevler yedek sağlayıcıda başlar, meşgulse anaya geçer.
    """
    from studypulse.llm.fallback import FallbackClient
    from studypulse.llm.routing import RoutingClient, parse_routes

    clients = build_clients(settings)
    default = FallbackClient(clients)
    if len(clients) == 1:
        return RoutingClient({}, default)
    reverse = FallbackClient(list(reversed(clients)))
    routes = {name: reverse for name, choice in parse_routes(settings.llm_routes).items() if choice == "yedek"}
    return RoutingClient(routes, default)
