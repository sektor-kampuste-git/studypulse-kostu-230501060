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

    BATCH_SIZE = 50

    def __init__(self, settings: Settings) -> None:
        """Gömme sağlayıcısını ayarlardan kurar (varsayılan: sohbet sağlayıcısı)."""
        from openai import OpenAI

        self._model = settings.embedding_model
        self._client = OpenAI(
            base_url=settings.effective_embedding_base_url,
            api_key=settings.effective_embedding_api_key,
            timeout=60,
            max_retries=2,
        )
        self.tokens_used = 0

    def embed(self, texts: list[str]) -> np.ndarray:
        """Metinleri sağlayıcının sınırına uygun gruplar hâlinde gömer."""
        import openai

        rows: list[list[float]] = []
        for i in range(0, len(texts), self.BATCH_SIZE):
            batch = texts[i : i + self.BATCH_SIZE]
            try:
                response = self._client.embeddings.create(model=self._model, input=batch)
            except openai.APIStatusError as err:
                raise ProviderError(
                    "Notlar işlenirken arama servisi yanıt vermedi; biraz sonra tekrar dene.",
                    transient=err.status_code in {408, 429, 500, 502, 503, 504},
                    status=err.status_code,
                ) from err
            except (openai.APIConnectionError, openai.APITimeoutError) as err:
                raise ProviderError(
                    "Arama servisine ulaşılamadı; bağlantını kontrol et.", transient=True
                ) from err
            rows.extend(item.embedding for item in response.data)
            usage = getattr(response, "usage", None)
            self.tokens_used += getattr(usage, "total_tokens", 0) or 0
        return np.asarray(rows, dtype=np.float32)
