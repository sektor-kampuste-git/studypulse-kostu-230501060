"""Arayüzün konuştuğu tek kapı (facade).

Arayüz; PDF okuma, gömme, model çağrısı gibi ayrıntıları bilmez, yalnızca bu sınıfın
metotlarını çağırır. Bu sayede Streamlit yerine başka bir arayüz (ör. FastAPI) aynı
iş mantığını değiştirmeden kullanabilir.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from studypulse.features.summary import summarize
from studypulse.llm import LLMClient, StructuredResult
from studypulse.rag import (
    Chunk,
    DocumentError,
    Embedder,
    Retriever,
    SearchHit,
    chunk_pages,
    load_document,
)
from studypulse.schemas import Summary


@dataclass
class IndexReport:
    """Not yükleme sonucu: hangi dosyadan kaç sayfa ve parça alındı."""

    files: dict[str, int] = field(default_factory=dict)
    chunks: int = 0
    errors: list[str] = field(default_factory=list)


class StudyService:
    """Bir öğrencinin oturumu: yüklenen notlar ve bunlar üzerindeki işlemler."""

    def __init__(self, client: LLMClient, embedder: Embedder) -> None:
        """Hizmeti, dışarıdan verilen istemcilerle kurar (testte sahteleri verilir)."""
        self._client = client
        self._retriever = Retriever(embedder)

    @property
    def has_notes(self) -> bool:
        """En az bir not parçası dizinlenmiş mi?"""
        return len(self._retriever.store) > 0

    def add_files(self, files: list[tuple[str, bytes]]) -> IndexReport:
        """Dosyaları okuyup dizinler. Hatalı dosya diğerlerini engellemez.

        Args:
            files: ``(dosya_adı, içerik)`` çiftleri.
        """
        report = IndexReport()
        all_chunks: list[Chunk] = []
        for name, data in files:
            try:
                pages = load_document(data, name)
            except DocumentError as err:
                report.errors.append(str(err))
                continue
            report.files[name] = len(pages)
            all_chunks.extend(chunk_pages(pages))
        self._retriever.index(all_chunks)
        report.chunks = len(all_chunks)
        return report

    def summarize(self, topic: str = "") -> tuple[StructuredResult[Summary], list[SearchHit]]:
        """Yüklenen notlardan kaynak gösteren özet üretir."""
        return summarize(self._client, self._retriever, topic)
