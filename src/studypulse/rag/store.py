"""Vektör deposu arayüzü, bellek içi gerçeklemesi ve hibrit getirici.

İki gerçekleme var: bu dosyadaki ``InMemoryVectorStore`` testlerde ve veritabanı tanımlı
değilken kullanılır, parçalar yalnızca oturum boyunca bellekte durur. Canlıda Supabase
tanımlıdır ve parçalar ile vektörleri ``storage/vector.py`` Supabase pgvector'de (AB bölgesi,
RLS ile yalnızca sahibine açık) saklar; PDF dosyasının kendisi hiçbir yerde saklanmaz.
Getirici (``Retriever``) hangi deponun kullanıldığını bilmez, ``VectorStore`` arayüzüyle konuşur.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

import numpy as np

from studypulse.rag.documents import Chunk
from studypulse.rag.embeddings import Embedder
from studypulse.rag.keyword import BM25, rrf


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

    def all_chunks(self) -> list[Chunk]:
        """Anahtar kelime araması için bütün parçalar."""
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
    """Gömme istemcisi ile depoyu birleştirir: dizinle ve sorgula.

    ``method``: ``"hibrit"`` (varsayılan; vektör + BM25, RRF ile), ``"vektor"`` ya da ``"anahtar"``.
    Depo ``all_chunks()`` sunmuyorsa hibrit arama vektör aramasına düşer.
    """

    def __init__(self, embedder: Embedder, store: VectorStore | None = None, method: str = "hibrit") -> None:
        """Getiriciyi kurar."""
        if method not in ("hibrit", "vektor", "anahtar"):
            raise ValueError(f"bilinmeyen arama yöntemi: {method}")
        self._embedder = embedder
        self.store = store or InMemoryVectorStore()
        self.method = method

    def index(self, chunks: list[Chunk]) -> None:
        """Parçaları gömüp depoya ekler."""
        if chunks:
            self.store.add(chunks, self._embedder.embed([c.text for c in chunks]))

    def retrieve(self, query: str, k: int = 5, min_score: float = 0.0) -> list[SearchHit]:
        """Sorguya en ilgili ``k`` parçayı getirir.

        ``min_score`` vektör benzerliği eşiğidir: altında kalan parça, sorgunun bir kelimesini
        de içermiyorsa (BM25 puanı 0) elenir. Böylece ilgisiz sorulara bağlam üretilmez, ama
        özel ad / kısaltma geçen parça anlamsal puanı düşük olsa da bulunur.
        """
        if not query.strip() or len(self.store) == 0:
            return []
        all_chunks = getattr(self.store, "all_chunks", None)
        use_keywords = self.method != "vektor" and all_chunks is not None
        vector_hits = [] if self.method == "anahtar" else self.store.search(
            self._embedder.embed([query])[0], k * 3 if use_keywords else k)
        if not use_keywords:
            return [h for h in vector_hits if h.score >= min_score][:k]

        chunks = all_chunks()
        bm25 = BM25([c.text for c in chunks]).scores(query)
        keyword = sorted((i for i, s in enumerate(bm25) if s > 0), key=lambda i: -bm25[i])[: k * 3]
        by_id = {c.chunk_id: c for c in chunks}
        cosine = {h.chunk.chunk_id: h for h in vector_hits}
        matched = {chunks[i].chunk_id for i in keyword}
        vector_ok = [h.chunk.chunk_id for h in vector_hits if h.score >= min_score]
        order = rrf([vector_ok, [chunks[i].chunk_id for i in keyword]])
        hits = []
        for cid in order[:k]:
            hit = cosine.get(cid)
            chunk = hit.chunk if hit else by_id.get(cid)
            if chunk is not None and (cid in matched or (hit and hit.score >= min_score)):
                hits.append(SearchHit(chunk, hit.score if hit else 0.0))
        return hits
