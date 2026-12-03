"""Bellek içi vektör deposu ve getirici.

Notlar oturum boyunca bellekte tutulur, hiçbir sunucuya kaydedilmez (KVKK açısından
en az veri saklama). Depo ``VectorStore`` arayüzünün arkasında olduğu için ileride
Qdrant veya pgvector ile değiştirilebilir.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

import numpy as np

from studypulse.rag.documents import Chunk
from studypulse.rag.embeddings import Embedder


@dataclass(frozen=True)
class SearchHit:
    """Arama sonucu: parça ve soruya benzerliği (−1 ile 1 arası)."""

    chunk: Chunk
    score: float


def _normalize(matrix: np.ndarray) -> np.ndarray:
    norms = np.linalg.norm(matrix, axis=1, keepdims=True)
    norms[norms == 0] = 1.0
    return matrix / norms


class InMemoryVectorStore:
    """Kosinüs benzerliğiyle arama yapan basit depo."""

    def __init__(self) -> None:
        """Boş bir depo oluşturur."""
        self._chunks: list[Chunk] = []
        self._vectors: np.ndarray | None = None

    def __len__(self) -> int:
        """Depodaki parça sayısı."""
        return len(self._chunks)

    def add(self, chunks: list[Chunk], vectors: np.ndarray) -> None:
        """Parçaları vektörleriyle birlikte ekler."""
        if len(chunks) != len(vectors):
            raise ValueError("parça ve vektör sayısı eşit olmalı")
        if not chunks:
            return
        normalized = _normalize(np.asarray(vectors, dtype=np.float32))
        self._vectors = (
            normalized if self._vectors is None else np.vstack([self._vectors, normalized])
        )
        self._chunks.extend(chunks)

    def search(self, query_vector: np.ndarray, k: int = 5) -> list[SearchHit]:
        """Soruya en benzer ``k`` parçayı, en benzerden başlayarak döndürür."""
        if self._vectors is None or k <= 0:
            return []
        query = _normalize(np.asarray(query_vector, dtype=np.float32).reshape(1, -1))[0]
        scores = self._vectors @ query
        top = np.argsort(-scores)[:k]
        return [SearchHit(self._chunks[i], float(scores[i])) for i in top]

    @property
    def chunks(self) -> list[Chunk]:
        """Depodaki bütün parçaların kopyası."""
        return list(self._chunks)

    @property
    def vectors(self) -> np.ndarray:
        """Normalize edilmiş vektörler (boş depoda 0 satırlık matris)."""
        return self._vectors if self._vectors is not None else np.zeros((0, 0), dtype=np.float32)


class VectorStore(Protocol):
    """Parça vektörlerini saklayıp benzerlik araması yapan her depo."""

    def __len__(self) -> int:
        """Depodaki parça sayısı."""
        ...

    def add(self, chunks: list[Chunk], vectors: np.ndarray) -> None:
        """Parçaları ekler."""
        ...

    def search(self, query_vector: np.ndarray, k: int = 5) -> list[SearchHit]:
        """En benzer ``k`` parça."""
        ...


class Retriever:
    """Gömme istemcisi ile depoyu birleştirir: dizinle ve sorgula."""

    def __init__(self, embedder: Embedder, store: VectorStore | None = None) -> None:
        """Getiriciyi kurar."""
        self._embedder = embedder
        self.store = store or InMemoryVectorStore()

    def index(self, chunks: list[Chunk]) -> None:
        """Parçaları gömüp depoya ekler."""
        if chunks:
            self.store.add(chunks, self._embedder.embed([c.text for c in chunks]))

    def retrieve(self, query: str, k: int = 5, min_score: float = 0.0) -> list[SearchHit]:
        """Sorguya en yakın parçaları getirir; ``min_score`` altındakileri eler."""
        if not query.strip() or len(self.store) == 0:
            return []
        hits = self.store.search(self._embedder.embed([query])[0], k)
        return [h for h in hits if h.score >= min_score]
