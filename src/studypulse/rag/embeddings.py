"""Metni anlam vektörüne çeviren gömme (embedding) katmanı."""

from __future__ import annotations

from typing import Protocol

import numpy as np

from studypulse.config import Settings
from studypulse.llm.base import ProviderError


class Embedder(Protocol):
    """Metin listesini ``(n, boyut)`` biçiminde bir matrise çeviren her şey."""

    def embed(self, texts: list[str]) -> np.ndarray:
        """Her metin için bir satır döndürür."""
        ...


class OpenAICompatibleEmbedder:
    """OpenAI uyumlu ``/embeddings`` uç noktasını kullanan gömme istemcisi."""

    # Gemini ücretsiz katmanında gömme için dakikada token sınırı var; büyük bir PDF'in parçaları
    # tek seferde gönderilince 429 alınıyordu (24 Ara). Küçük gruplar + bekleyip yeniden deneme.
    BATCH_SIZE = 20
    RETRY_WAITS = (5, 15, 30, 45)  # saniye; 429/5xx'te sırayla beklenir (toplam ≤ ~1,5 dk)
    TRANSIENT = frozenset({408, 429, 500, 502, 503, 504})

    def __init__(self, settings: Settings, *, sleep=None) -> None:
        """Gömme sağlayıcısını ayarlardan kurar (varsayılan: sohbet sağlayıcısı)."""
        import time

        from openai import OpenAI

        self._model = settings.embedding_model
        self._client = OpenAI(
            base_url=settings.effective_embedding_base_url,
            api_key=settings.effective_embedding_api_key,
            timeout=60,
            max_retries=0,  # yeniden denemeyi burada, daha uzun bekleyerek yapıyoruz
        )
        self._sleep = sleep or time.sleep
        self.tokens_used = 0

    def _create(self, batch: list[str]):
        import openai

        for attempt in range(len(self.RETRY_WAITS) + 1):
            try:
                return self._client.embeddings.create(model=self._model, input=batch)
            except openai.APIStatusError as err:
                if err.status_code not in self.TRANSIENT or attempt == len(self.RETRY_WAITS):
                    raise ProviderError(
                        "Notlar işlenirken arama servisi yanıt vermedi; biraz sonra tekrar dene "
                        f"(kod {err.status_code}).",
                        transient=err.status_code in self.TRANSIENT,
                        status=err.status_code,
                    ) from err
            except (openai.APIConnectionError, openai.APITimeoutError) as err:
                if attempt == len(self.RETRY_WAITS):
                    raise ProviderError(
                        "Arama servisine ulaşılamadı; bağlantını kontrol et.", transient=True
                    ) from err
            self._sleep(self.RETRY_WAITS[attempt])
        raise AssertionError("ulaşılmaz")  # pragma: no cover

    def embed(self, texts: list[str]) -> np.ndarray:
        """Metinleri sağlayıcının sınırına uygun küçük gruplar hâlinde gömer; geçici hatada bekler."""
        rows: list[list[float]] = []
        for i in range(0, len(texts), self.BATCH_SIZE):
            response = self._create(texts[i : i + self.BATCH_SIZE])
            rows.extend(item.embedding for item in response.data)
            usage = getattr(response, "usage", None)
            self.tokens_used += getattr(usage, "total_tokens", 0) or 0
        return np.asarray(rows, dtype=np.float32)
