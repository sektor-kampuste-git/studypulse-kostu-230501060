"""Arayüzün konuştuğu tek kapı (facade).

Arayüz; PDF okuma, gömme, model çağrısı, veritabanı gibi ayrıntıları bilmez, yalnızca bu
sınıfın metotlarını çağırır. Böylece Streamlit yerine başka bir arayüz aynı iş mantığını
değiştirmeden kullanabilir.

Üç kaynak modu vardır:
    * ``notes``  : seçili dersin kalıcı kaynakları (pgvector), cevaplar sayfa kaynaklı
    * ``paste``  : kullanıcının yapıştırdığı metin (yalnızca bu oturumda), kaynaklı
    * ``general``: modelin genel bilgisi, kaynaksız; arayüzde "kontrol et" etiketiyle
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

from studypulse.features.chat import ask
from studypulse.features.english import Streak, english_streak, generate_english_quiz
from studypulse.features.flashcards import generate_flashcards
from studypulse.features.general import general_answer, general_flashcards
from studypulse.features.plan import PlanDay, extract_topics, schedule
from studypulse.features.quiz import generate_general_quiz, generate_topic_quiz
from studypulse.features.summary import summarize
from studypulse.llm import LLMClient, StructuredResult
from studypulse.rag import (
    Chunk,
    DocumentError,
    Embedder,
    Page,
    Retriever,
    SearchHit,
    chunk_pages,
    load_document,
)
from studypulse.schemas import ChatAnswer, FlashcardSet, GeneralAnswer, Quiz, Summary, TopicList
from studypulse.storage import Course, Exam, Repository
from studypulse.storage.vector import CourseVectorStore

MODES = ("notes", "paste", "general")
PASTE_NAME = "yapıştırılan metin"
PASTE_LIMITS = (50, 20_000)


@dataclass
class IndexReport:
    """Kaynak ekleme sonucu: hangi dosyadan kaç sayfa ve parça alındı."""

    files: dict[str, int] = field(default_factory=dict)
    chunks: int = 0
    errors: list[str] = field(default_factory=list)


class StudyService:
    """Bir tarayıcı oturumunun çalışma hizmeti."""

    def __init__(self, client: LLMClient, embedder: Embedder) -> None:
        """Hizmeti, dışarıdan verilen istemcilerle kurar (testte sahteleri verilir)."""
        self._client = client
        self._embedder = embedder
        self._retriever = Retriever(embedder)
        self._paste: Retriever | None = None  # yapıştırılan metin bir kez gömülür, tekrar kullanılır
        self.mode = "general"

    # Kaynak modu ------------------------------------------------------------------------
    @property
    def has_notes(self) -> bool:
        """Kaynaklı modda aranacak en az bir parça var mı?"""
        return self.mode != "general" and len(self._retriever.store) > 0

    def use_notes(self, repo: Repository, course: Course, files: list[str] | None = None) -> None:
        """Seçili dersin kalıcı kaynaklarını kullan (``files`` = yalnızca işaretli dosyalar)."""
        self._retriever = Retriever(self._embedder, CourseVectorStore(repo, course.id, files))
        self.mode = "notes"

    def use_paste(self, text: str) -> int:
        """Yapıştırılan metni bu oturum için aranabilir yapar; parça sayısını döndürür.

        Raises:
            ValueError: Metin çok kısa ya da çok uzunsa.
        """
        text = text.strip()
        low, high = PASTE_LIMITS
        if not low <= len(text) <= high:
            raise ValueError(f"Yapıştırılan metin {low}-{high} karakter olmalı.")
        self._paste = Retriever(self._embedder)
        chunks = chunk_pages([Page(PASTE_NAME, 1, text)])
        self._paste.index(chunks)
        self._retriever = self._paste
        self.mode = "paste"
        return len(chunks)

    def use_pasted(self) -> bool:
        """Daha önce yapıştırılan metne geri döner (yeniden gömmeden); metin yoksa False."""
        if self._paste is None:
            return False
        self._retriever = self._paste
        self.mode = "paste"
        return True

    def use_general(self) -> None:
        """Notlar olmadan, genel bilgiyle çalış."""
        self.mode = "general"

    # Kaynaklar --------------------------------------------------------------------------
    @staticmethod
    def _parse(files: list[tuple[str, bytes]]) -> tuple[IndexReport, list[Chunk]]:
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
        report.chunks = len(all_chunks)
        return report, all_chunks

    def add_sources(
        self, repo: Repository, course: Course, files: list[tuple[str, bytes]]
    ) -> IndexReport:
        """Derse kaynak ekler; aynı adlı dosya varsa yenisiyle değiştirilir."""
        report, chunks = self._parse(files)
        if chunks:
            existing = {s.file for s in repo.list_sources(course.id)}
            for name in report.files:
                if name in existing:
                    repo.delete_source(course.id, name)
            repo.add_chunks(course.id, chunks, self._embedder.embed([c.text for c in chunks]))
        return report

    # Çalışma araçları ----------------------------------------------------------------------
    def summarize(self, topic: str = "") -> tuple[StructuredResult[Summary], list[SearchHit]]:
        """Kaynaklı özet (genel bilgi modunda yoktur; özetin kaynağa dayanması gerekir).

        Raises:
            ValueError: Genel bilgi modundaysa.
        """
        if self.mode == "general":
            raise ValueError("Özet için not seç ya da metin yapıştır; özet her zaman kaynağa dayanır.")
        return summarize(self._client, self._retriever, topic)

    def ask(
        self, question: str
    ) -> tuple[StructuredResult[ChatAnswer] | StructuredResult[GeneralAnswer] | None, list[SearchHit]]:
        """Soru sorar: kaynaklı modda notlarda, genel modda modelin bilgisiyle."""
        if self.mode == "general":
            return general_answer(self._client, question), []
        return ask(self._client, self._retriever, question)

    def quiz(self, topic: str, count: int = 10) -> StructuredResult[Quiz]:
        """10 soruluk kısa sınav."""
        if self.mode == "general":
            return generate_general_quiz(self._client, topic, count=count)
        return generate_topic_quiz(self._client, self._retriever, topic, count=count)

    def flashcards(self, topic: str = "", count: int = 12) -> StructuredResult[FlashcardSet]:
        """Bilgi kartı destesi."""
        if self.mode == "general":
            return general_flashcards(self._client, topic, count=count)
        return generate_flashcards(self._client, self._retriever, topic, count=count)

    def study_plan(
        self, repo: Repository, course: Course, exam: Exam, today: date
    ) -> tuple[StructuredResult[TopicList], list[PlanDay]]:
        """Konuları modelle çıkarır, sınava kadar günlere kodla dağıtır.

        Raises:
            ValueError: Derste kaynak yoksa veya sınav bugün/geçmişteyse.
        """
        chunks = repo.list_chunks(course.id)
        if not chunks:
            raise ValueError("Plan için önce derse kaynak ekle.")
        if exam.exam_date <= today:
            raise ValueError("Plan için ileri tarihli bir sınav seç.")
        result = extract_topics(self._client, chunks)
        return result, schedule(result.value.topics, today, exam.exam_date)

    # İngilizce ve alev --------------------------------------------------------------------
    def english_quiz(self, level: str, day: date) -> StructuredResult[Quiz]:
        """Günün 10 İngilizce sorusu."""
        return generate_english_quiz(self._client, level, day)

    @staticmethod
    def submit_english(
        repo: Repository, day: date, level: str, quiz: Quiz, choices: list[int]
    ) -> int:
        """Cevapları puanlar ve günü kaydeder (alev yanar); doğru sayısını döndürür."""
        correct = sum(c == q.correct_index for q, c in zip(quiz.questions, choices))
        repo.record_english(day, level, len(quiz.questions), correct)
        return correct

    @staticmethod
    def streak(repo: Repository, today: date) -> Streak:
        """İngilizce alevi."""
        return english_streak(repo.list_english_days(), today)
