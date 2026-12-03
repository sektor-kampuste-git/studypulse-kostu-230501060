"""Görev bazlı model yönlendirme: her görev, o işte daha iyi ölçülen sağlayıcıya gider.

Hizmet katmanı her model işinden önce görevin adını bildirir (``with task("sinav"):``).
``RoutingClient`` bu ada bakarak çağrıyı ilgili istemciye verir. Hangi görevin hangi
sağlayıcıya gideceği ``LLM_ROUTES`` ortam değişkeniyle belirlenir (ör. ``ozet=yedek,asistan=ana``)
ve iki sağlayıcının eval sonuçları karşılaştırılarak seçilir (``evals/saglayici_karsilastir.py``).

Her rota yine bir ``FallbackClient``'tır: seçilen sağlayıcı meşgulse diğerine geçilir.
Görev adı ``contextvars`` ile taşınır; böylece arka plan iş parçacıkları (doğrulama) kendi
görevini bildirir ve birbirine karışmaz.
"""

from __future__ import annotations

from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from contextvars import ContextVar

from studypulse.llm.base import LLMClient, LLMResponse, Message

TASKS = ("ozet", "sinav", "dogrulama", "kart", "cornell", "harita", "asistan", "plan", "ingilizce")
CHOICES = ("ana", "yedek")

_current_task: ContextVar[str | None] = ContextVar("studypulse_task", default=None)


@contextmanager
def task(name: str) -> Iterator[None]:
    """Bu bloktaki model çağrılarının hangi göreve ait olduğunu bildirir."""
    token = _current_task.set(name)
    try:
        yield
    finally:
        _current_task.reset(token)


def current_task() -> str | None:
    """Açık olan görevin adı (yoksa None)."""
    return _current_task.get()


def parse_routes(text: str | None) -> dict[str, str]:
    """``"ozet=yedek, asistan=ana"`` → ``{"ozet": "yedek", "asistan": "ana"}``.

    Raises:
        ValueError: Bilinmeyen görev ya da seçim varsa (hatalı ayar sessizce yok sayılmaz).
    """
    routes: dict[str, str] = {}
    for part in (text or "").split(","):
        if not part.strip():
            continue
        name, _, choice = part.partition("=")
        name, choice = name.strip().lower(), choice.strip().lower()
        if name not in TASKS:
            raise ValueError(f"bilinmeyen görev '{name}' (geçerli: {', '.join(TASKS)})")
        if choice not in CHOICES:
            raise ValueError(f"'{name}' için seçim 'ana' ya da 'yedek' olmalı")
        routes[name] = choice
    return routes


class RoutingClient:
    """Görev adına göre doğru istemciyi seçen ``LLMClient``."""

    def __init__(self, routes: Mapping[str, LLMClient], default: LLMClient) -> None:
        self.routes = dict(routes)
        self.default = default

    def client_for(self, name: str | None) -> LLMClient:
        return self.routes.get(name, self.default) if name else self.default

    def complete(self, messages: list[Message], *, json_mode: bool = False) -> LLMResponse:
        return self.client_for(current_task()).complete(messages, json_mode=json_mode)
