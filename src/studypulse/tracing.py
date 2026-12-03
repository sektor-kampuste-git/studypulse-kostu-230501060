"""Yerel iz (trace) kaydı: her kullanıcı işlemi ve içindeki model çağrıları.

Kavramlar Langfuse / OpenTelemetry ile aynıdır (ders Hafta 8, ``yerel_iz.py``):
    trace = bir kullanıcı işlemi (ör. "sınav hazırla")
    span  = o işlemdeki tek model çağrısı (üretim, yeniden deneme, doğrulama)

``TracingClient`` herhangi bir ``LLMClient``'ı sarar (dekoratör); iş mantığı izden habersizdir.
Her işlem bittiğinde ``izler/<tarih>.jsonl`` dosyasına bir satır yazılır. Kayıtta model, prompt
sürümü (sistem isteminin özeti), token, süre, maliyet ve hata bulunur; kullanıcı metninin yalnızca
maskelenmiş ilk 200 karakteri tutulur (KVKK: veri en aza indirme). Arayüz son işlemin özetini
(süre · çağrı · token · maliyet) sonuçların altında gösterir.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import threading
import time
import uuid
from contextlib import contextmanager
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from studypulse.llm.base import LLMClient, LLMResponse, Message, ProviderError
from studypulse.privacy import redact

log = logging.getLogger("studypulse.trace")

# USD / 1M token (girdi, çıktı). Kaynak: Google Gemini API ve Groq fiyat sayfaları, Aralık 2026.
# Tabloda olmayan model için birincil modelin fiyatı tahmin olarak kullanılır.
PRICES = {
    "gemini-3.1-flash-lite": (0.25, 1.50),
    "gemini-3-flash-preview": (0.50, 3.00),
    "openai/gpt-oss-120b": (0.15, 0.60),  # Groq
    "openai/gpt-oss-20b": (0.075, 0.30),  # Groq
}
DEFAULT_PRICE = PRICES["gemini-3.1-flash-lite"]

def mask(text: str, limit: int = 200) -> str:
    """Kişisel veri kalıplarını (e-posta, TCKN, telefon, IBAN) maskeler ve kısaltır."""
    return redact(text)[:limit]


def cost_usd(model: str, input_tokens: int, output_tokens: int) -> float:
    """Tahmini çağrı maliyeti."""
    price_in, price_out = PRICES.get(model.removeprefix("models/"), DEFAULT_PRICE)
    return input_tokens / 1e6 * price_in + output_tokens / 1e6 * price_out


@dataclass
class Span:
    """Tek model çağrısı."""

    model: str
    prompt_version: str
    input_tokens: int = 0
    output_tokens: int = 0
    ms: int = 0
    cost_usd: float = 0.0
    error: str | None = None
    retry_reason: str | None = None  # bu çağrı bir yeniden denemeyse, önceki çıktının neden reddedildiği


RETRY_PREFIX = "Çıktın kurallara uymuyor:"  # llm/structured.py'nin modele geri bildirimi


@dataclass
class Trace:
    """Bir kullanıcı işlemi ve çağrıları."""

    name: str
    id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])
    started: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat(timespec="seconds"))
    user_input: str = ""
    spans: list[Span] = field(default_factory=list)
    ms: int = 0
    error: str | None = None

    @property
    def tokens(self) -> int:
        return sum(s.input_tokens + s.output_tokens for s in self.spans)

    @property
    def cost(self) -> float:
        return sum(s.cost_usd for s in self.spans)

    def summary(self) -> str:
        """Arayüzde gösterilen tek satır: ``4,2 sn · 2 çağrı · 8.120 token · ≈ $0,0061``."""
        seconds = f"{self.ms / 1000:.1f}".replace(".", ",")
        tokens = f"{self.tokens:,}".replace(",", ".")
        return f"{seconds} sn · {len(self.spans)} çağrı · {tokens} token · ≈ ${self.cost:.4f}".replace("$0.", "$0,")


class TracingClient:
    """Model çağrılarını açık olan işleme (trace) span olarak ekleyen sarmalayıcı.

    Args:
        inner: Sarılan istemci (ör. ``FallbackClient``).
        directory: JSONL dosyalarının klasörü; None ise dosyaya yazılmaz (yalnızca bellek).
    """

    def __init__(self, inner: LLMClient, directory: Path | None = None) -> None:
        self.inner = inner
        self.directory = directory
        self._local = threading.local()  # arka plan işlemleri (ör. doğrulama) kendi izini tutar

    @property
    def current(self) -> Trace | None:
        """Bu iş parçacığında açık olan işlem."""
        return getattr(self._local, "current", None)

    @property
    def last(self) -> Trace | None:
        """Bu iş parçacığında son biten işlem (arayüzdeki süre/token satırı için)."""
        return getattr(self._local, "last", None)

    @contextmanager
    def trace(self, name: str, user_input: str = ""):
        """``with client.trace("sinav", konu):`` bloğundaki bütün çağrıları tek işlemde toplar."""
        trace = Trace(name, user_input=mask(user_input))
        self._local.current, started = trace, time.perf_counter()
        try:
            yield trace
        except Exception as err:
            trace.error = type(err).__name__
            raise
        finally:
            trace.ms = round((time.perf_counter() - started) * 1000)
            self._local.current, self._local.last = None, trace
            self._write(trace)

    def complete(self, messages: list[Message], *, json_mode: bool = False) -> LLMResponse:
        system = next((m["content"] for m in messages if m["role"] == "system"), "")
        span = Span(model="?", prompt_version=hashlib.sha1(system.encode()).hexdigest()[:8])
        last = messages[-1]["content"] if messages else ""
        if isinstance(last, str) and last.startswith(RETRY_PREFIX):
            span.retry_reason = last.removeprefix(RETRY_PREFIX).strip()[:200]
        started = time.perf_counter()
        try:
            response = self.inner.complete(messages, json_mode=json_mode)
        except ProviderError as err:
            span.error = f"ProviderError {err.status or ''}".strip()
            raise
        finally:
            span.ms = round((time.perf_counter() - started) * 1000)
            if self.current is not None:
                self.current.spans.append(span)
        span.model = response.model
        span.input_tokens, span.output_tokens = response.input_tokens, response.output_tokens
        span.cost_usd = round(cost_usd(response.model, response.input_tokens, response.output_tokens), 6)
        return response

    def _write(self, trace: Trace) -> None:
        if self.directory is None:
            return
        try:
            self.directory.mkdir(parents=True, exist_ok=True)
            path = self.directory / f"{trace.started[:10]}.jsonl"
            record = asdict(trace) | {"tokens": trace.tokens, "cost_usd": round(trace.cost, 6)}
            with path.open("a", encoding="utf-8") as f:
                f.write(json.dumps(record, ensure_ascii=False) + "\n")
        except OSError as err:  # iz yazılamaması kullanıcı işlemini bozmamalı
            log.warning("İz yazılamadı: %s", err)


def trace_dir_from_env() -> Path | None:
    """``TRACE_DIR`` (varsayılan ``izler``); ``TRACE_DIR=off`` ise dosyaya yazılmaz."""
    value = os.getenv("TRACE_DIR", "izler").strip()
    return None if value.lower() in ("", "off", "0", "false") else Path(value)
