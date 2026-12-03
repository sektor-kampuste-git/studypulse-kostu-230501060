"""Modelden şemaya uygun, doğrulanmış çıktı alma.

Akış: şemayı sistem mesajına ekle → JSON iste → Pydantic ile doğrula →
hata varsa hatayı modele geri bildir ve tekrar dene. Deneme sayısı sınırlıdır;
böylece hatalı bir model sonsuz döngüye ve sınırsız maliyete yol açamaz.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from collections.abc import Callable
from typing import Generic, TypeVar

from pydantic import BaseModel, ValidationError

from studypulse.llm.base import LLMClient, LLMResponse, Message

T = TypeVar("T", bound=BaseModel)


class StructuredOutputError(RuntimeError):
    """Model, izin verilen deneme sayısında geçerli çıktı üretemediğinde fırlatılır."""


@dataclass
class StructuredResult(Generic[T]):
    """Doğrulanmış nesne ve onu üretmek için yapılan bütün çağrılar."""

    value: T
    calls: list[LLMResponse] = field(default_factory=list)

    @property
    def total_tokens(self) -> int:
        """Bütün denemelerde harcanan toplam token; maliyet hesabında kullanılır."""
        return sum(c.input_tokens + c.output_tokens for c in self.calls)


def _strip_code_fence(text: str) -> str:
    """Bazı modellerin JSON'u sardığı ```json ... ``` işaretlerini temizler."""
    text = text.strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[1] if "\n" in text else ""
        text = text.rsplit("```", 1)[0]
    return text.strip()


def generate_structured(
    client: LLMClient,
    schema: type[T],
    system_prompt: str,
    user_prompt: str,
    *,
    max_attempts: int = 3,
    extra_check: Callable[[T], str | None] | None = None,
) -> StructuredResult[T]:
    """Modelden ``schema`` sınıfına uyan bir nesne üretir.

    Args:
        client: Herhangi bir ``LLMClient`` (gerçek sağlayıcı ya da testte sahte model).
        schema: Beklenen Pydantic modeli.
        system_prompt: Görev tanımı.
        user_prompt: Kullanıcı girdisi ve bağlam.
        max_attempts: En fazla deneme sayısı (1–5).
        extra_check: Şemanın göremeyeceği kurallar için ek kontrol (ör. "atıf yapılan
            sayfa gerçekten bağlamda var mı?"). Sorun varsa hata metni, yoksa None döndürür.

    Raises:
        StructuredOutputError: Bütün denemeler geçersiz çıktı verirse.
    """
    if not 1 <= max_attempts <= 5:
        raise ValueError("max_attempts 1 ile 5 arasında olmalı")

    schema_json = json.dumps(schema.model_json_schema(), ensure_ascii=False)
    messages: list[Message] = [
        {
            "role": "system",
            "content": (
                f"{system_prompt}\n\nYalnızca şu JSON şemasına uyan tek bir JSON nesnesi döndür, "
                f"başka metin yazma:\n{schema_json}"
            ),
        },
        {"role": "user", "content": user_prompt},
    ]
    calls: list[LLMResponse] = []
    last_error = ""

    for _ in range(max_attempts):
        response = client.complete(messages, json_mode=True)
        calls.append(response)
        try:
            value = schema.model_validate_json(_strip_code_fence(response.text))
        except ValidationError as exc:
            last_error = "; ".join(
                f"{'.'.join(str(p) for p in err['loc']) or 'kök'}: {err['msg']}"
                for err in exc.errors()[:5]
            )
        else:
            problem = extra_check(value) if extra_check else None
            if problem is None:
                return StructuredResult(value=value, calls=calls)
            last_error = problem
        messages += [
            {"role": "assistant", "content": response.text},
            {
                "role": "user",
                "content": f"Çıktın kurallara uymuyor: {last_error}. Düzeltip yalnızca JSON döndür.",
            },
        ]

    raise StructuredOutputError(
        f"{max_attempts} denemede geçerli çıktı alınamadı. Son hata: {last_error}"
    )
