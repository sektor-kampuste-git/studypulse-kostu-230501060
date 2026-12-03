"""Model kademesi: birincil model geçici olarak yanıt veremezse yedek modele geç.

Ücretsiz katmanlarda yoğun saatlerde 503/429 sık görülür. Yedek model yalnızca geçici
hatalarda denenir; kalıcı hatalarda (ör. 401 yanlış anahtar) hemen kullanıcıya bildirilir.
"""

from __future__ import annotations

from studypulse.llm.base import LLMClient, LLMResponse, Message, ProviderError


class FallbackClient:
    """Sırayla denenen ``LLMClient`` listesi (ilk eleman birincil modeldir)."""

    def __init__(self, clients: list[LLMClient]) -> None:
        """En az bir istemci gerekir."""
        if not clients:
            raise ValueError("en az bir istemci gerekli")
        self._clients = clients
        self.fallbacks_used = 0  # izleme için: yedek modele kaç kez geçildi

    def complete(self, messages: list[Message], *, json_mode: bool = False) -> LLMResponse:
        """Geçici hata alan istemciyi atlayıp bir sonrakini dener."""
        last: ProviderError | None = None
        for i, client in enumerate(self._clients):
            try:
                response = client.complete(messages, json_mode=json_mode)
                self.fallbacks_used += i > 0
                return response
            except ProviderError as err:
                if not err.transient:
                    raise
                last = err
        raise last  # type: ignore[misc]  # liste boş olamaz, en az bir hata vardır
