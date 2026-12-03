"""Anahtar kelime araması (BM25) ve hibrit birleştirme (Reciprocal Rank Fusion).

Vektör araması anlamı yakalar ama özel adları, kısaltmaları ve formülleri ("Lenz", "IaaS",
"V2/V1") kaçırabilir; anahtar kelime araması tam tersidir. İkisinin sıralamaları RRF ile
birleştirilir (ders Hafta 5, ``rag.py``'deki yöntem). Ek bağımlılık yoktur.

Türkçe sondan eklemeli olduğu için kelimeler ilk 5 harfe kısaltılır ("F5 kökleme": yasası,
yasasına → yasas). Basit ama Türkçe bilgi erişiminde etkili olduğu bilinen bir yöntemdir.
"""

from __future__ import annotations

import math
import re
from collections import Counter

STEM = 5
STOP = {"ve", "veya", "ile", "bir", "bu", "şu", "da", "de", "mi", "mı", "mu", "mü", "ne", "nedir",
        "nasıl", "için", "gibi", "olan", "olarak", "daha", "en", "ki", "hangi", "kadar", "neden"}


def tokenize(text: str) -> list[str]:
    """Türkçe büyük/küçük harf kurallarıyla küçültür, kelimelere ayırır, F5 ile kökler."""
    text = text.replace("I", "ı").replace("İ", "i").lower()
    return [w[:STEM] for w in re.findall(r"[0-9a-zçğıöşü]+", text) if w not in STOP and len(w) > 1]


class BM25:
    """Okapi BM25 (k1=1.5, b=0.75)."""

    def __init__(self, documents: list[str], k1: float = 1.5, b: float = 0.75) -> None:
        self.k1, self.b = k1, b
        self.docs = [Counter(tokenize(d)) for d in documents]
        self.lengths = [sum(d.values()) for d in self.docs]
        self.avg = (sum(self.lengths) / len(self.lengths)) if self.docs else 0.0
        df = Counter(term for d in self.docs for term in d)
        n = len(self.docs)
        self.idf = {t: math.log(1 + (n - f + 0.5) / (f + 0.5)) for t, f in df.items()}

    def scores(self, query: str) -> list[float]:
        """Her belge için puan (0 = sorgu kelimesi geçmiyor)."""
        terms = tokenize(query)
        result = []
        for doc, length in zip(self.docs, self.lengths):
            s = 0.0
            for t in terms:
                tf = doc.get(t, 0)
                if tf:
                    s += self.idf[t] * tf * (self.k1 + 1) / (tf + self.k1 * (1 - self.b + self.b * length / (self.avg or 1)))
            result.append(s)
        return result


def rrf(rankings: list[list[str]], k: int = 60) -> list[str]:
    """Reciprocal Rank Fusion: birden çok sıralamayı tek sıralamada birleştirir."""
    score: dict[str, float] = {}
    for ranking in rankings:
        for rank, key in enumerate(ranking):
            score[key] = score.get(key, 0.0) + 1 / (k + rank + 1)
    return sorted(score, key=lambda key: -score[key])
