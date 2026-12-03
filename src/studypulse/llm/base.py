"""Dil modeli istemcisinin soyut arayüzü.

Uygulamanın geri kalanı yalnızca bu arayüzü tanır (bağımlılığın tersine çevrilmesi).
Böylece gerçek sağlayıcı, testlerdeki sahte model veya ileride eklenecek başka bir
istemci birbirinin yerine kullanılabilir.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

Message = dict[str, str]
"""``{"role": "system" | "user" | "assistant", "content": "..."}`` biçiminde mesaj."""


@dataclass(frozen=True)
class LLMResponse:
    """Tek bir model çağrısının sonucu ve maliyet hesabı için token sayıları."""

    text: str
    model: str
    input_tokens: int = 0
    output_tokens: int = 0


class LLMClient(Protocol):
    """Mesaj listesi alıp metin döndüren herhangi bir dil modeli istemcisi."""

    def complete(self, messages: list[Message], *, json_mode: bool = False) -> LLMResponse:
        """Mesajları modele gönderir ve cevabı döndürür.

        Args:
            messages: Sohbet geçmişi.
            json_mode: True ise modelden yalnızca JSON üretmesi istenir.
        """
        ...
