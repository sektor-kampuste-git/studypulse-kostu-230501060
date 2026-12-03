"""Okuma önbelleği: her tıklamada veritabanına tekrar gitmemek için.

Streamlit her etkileşimde sayfayı baştan çalıştırır; sayfa ders, belge, sınav, program ve
kayıt listelerini okur. Bu sarmalayıcı ``list_*`` okumalarını oturumda saklar; herhangi bir
yazma işlemi (ekleme, silme, kaydetme) önbelleği temizler. Böylece tıklamalar veritabanı
gecikmesi olmadan çizilir. Başka cihazdan yapılan değişiklikler ``ttl`` saniye içinde görünür.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from typing import Any

READ_PREFIX = "list_"


class CachingRepository:
    """Herhangi bir ``Repository``'yi saran, okumaları önbelleğe alan vekil (proxy)."""

    def __init__(self, inner: Any, ttl: float = 60.0, clock: Callable[[], float] = time.monotonic) -> None:
        """Sarılacak depo, önbellek süresi (saniye) ve test için saat fonksiyonu."""
        self._inner, self._ttl, self._clock = inner, ttl, clock
        self._cache: dict[tuple, tuple[float, Any]] = {}

    def clear(self) -> None:
        """Önbelleği boşaltır."""
        self._cache.clear()

    def __getattr__(self, name: str) -> Any:
        attr = getattr(self._inner, name)
        if not callable(attr):
            return attr
        if name.startswith(READ_PREFIX):

            def cached(*args: Any, **kwargs: Any) -> Any:
                key = (name, args, tuple(sorted(kwargs.items())))
                hit = self._cache.get(key)
                if hit is not None and self._clock() - hit[0] < self._ttl:
                    return hit[1]
                value = attr(*args, **kwargs)
                self._cache[key] = (self._clock(), value)
                return value

            return cached
        if name.startswith("match_"):
            return attr  # arama sorguları her seferinde farklıdır, önbelleğe alınmaz

        def writing(*args: Any, **kwargs: Any) -> Any:
            try:
                return attr(*args, **kwargs)
            finally:
                self.clear()  # yazma sonrası eski listeler gösterilmesin

        return writing
