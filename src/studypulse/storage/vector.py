"""Bir dersin kalıcı parçalarını ``VectorStore`` olarak sunan köprü.

Getirici (``Retriever``) deponun bellekte mi veritabanında mı olduğunu bilmez;
bu sınıf aramayı ``Repository.match_chunks`` çağrısına, yani pgvector'a yönlendirir.
"""

from __future__ import annotations

import numpy as np

from studypulse.rag.documents import Chunk
from studypulse.rag.store import SearchHit
from studypulse.storage.base import Repository


class CourseVectorStore:
    """Tek bir dersin (isteğe bağlı olarak seçili dosyalarının) parçaları."""

    def __init__(self, repo: Repository, course_id: str, files: list[str] | None = None) -> None:
        """Depoyu bir derse ve dosya seçimine bağlar."""
        self._repo, self._course_id, self._files = repo, course_id, files

    def __len__(self) -> int:
        """Seçili kaynaklardaki parça sayısı."""
        return sum(
            s.chunks
            for s in self._repo.list_sources(self._course_id)
            if self._files is None or s.file in self._files
        )

    def add(self, chunks: list[Chunk], vectors: np.ndarray) -> None:
        """Parçaları veritabanına yazar."""
        self._repo.add_chunks(self._course_id, chunks, vectors)

    def all_chunks(self) -> list[Chunk]:
        """Seçili kaynakların bütün parçaları (anahtar kelime araması için; okumalar önbellekte)."""
        return [c for c in self._repo.list_chunks(self._course_id) if self._files is None or c.file in self._files]

    def search(self, query_vector: np.ndarray, k: int = 5) -> list[SearchHit]:
        """Aramayı veritabanında yapar."""
        return self._repo.match_chunks(self._course_id, query_vector, k, self._files)
