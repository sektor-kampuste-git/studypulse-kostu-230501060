"""Arayüzün konuştuğu tek kapı (facade).

Arayüz; PDF okuma, gömme, model çağrısı gibi ayrıntıları bilmez, yalnızca bu sınıfın
metotlarını çağırır. Bu sayede Streamlit yerine başka bir arayüz (ör. FastAPI) aynı
iş mantığını değiştirmeden kullanabilir.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

from studypulse.features.chat import ask
from studypulse.features.daily import FlameStatus, flame_status, pick_daily_questions
from studypulse.features.flashcards import generate_flashcards
from studypulse.features.plan import PlanDay, extract_topics, schedule
from studypulse.features.question_bank import generate_question_bank, generate_topic_quiz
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
from studypulse.schemas import ChatAnswer, FlashcardSet, Quiz, Summary, TopicList
from studypulse.storage import Answer, Course, Repository, StoredQuestion
from studypulse.storage.vector import CourseVectorStore


@dataclass
class CourseReport:
    """Ders oluşturma sonucu."""

    course: Course
    index: "IndexReport"
    questions: int
    tokens: int
    errors: list[str] = field(default_factory=list)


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
        self._embedder = embedder
        self._retriever = Retriever(embedder)
        self.course_id: str | None = None

    @property
    def has_notes(self) -> bool:
        """En az bir not parçası dizinlenmiş mi?"""
        return len(self._retriever.store) > 0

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

    def _read(self, files: list[tuple[str, bytes]]) -> tuple[IndexReport, list[Chunk]]:
        report, chunks = self._parse(files)
        self._retriever.index(chunks)
        return report, chunks

    def open_course(self, repo: Repository, course: Course, files: list[str] | None = None) -> None:
        """Bundan sonraki özet, sınav ve sohbet işlemleri bu dersin kalıcı kaynaklarını kullanır.

        Args:
            files: Yalnızca bu dosyalarda ara (None = dersin bütün kaynakları).
        """
        self._retriever = Retriever(self._embedder, CourseVectorStore(repo, course.id, files))
        self.course_id = course.id

    def add_sources(
        self, repo: Repository, course: Course, files: list[tuple[str, bytes]]
    ) -> IndexReport:
        """Derse yeni kaynak ekler; aynı adlı dosya varsa yenisiyle değiştirilir."""
        report, chunks = self._parse(files)
        if chunks:
            existing = {s.file for s in repo.list_sources(course.id)}
            for name in report.files:
                if name in existing:
                    repo.delete_source(course.id, name)
            repo.add_chunks(course.id, chunks, self._embedder.embed([c.text for c in chunks]))
        return report

    def add_files(self, files: list[tuple[str, bytes]]) -> IndexReport:
        """Dosyaları okuyup dizinler. Hatalı dosya diğerlerini engellemez.

        Args:
            files: ``(dosya_adı, içerik)`` çiftleri.
        """
        return self._read(files)[0]

    def create_course(
        self,
        repo: Repository,
        name: str,
        exam_date: date,
        files: list[tuple[str, bytes]],
        today: date,
        *,
        bank_size: int = 30,
    ) -> CourseReport:
        """Ders oluşturur, notları okur ve soru bankasını bir kez üretip kaydeder.

        Raises:
            ValueError: Ad boşsa, sınav tarihi geçmişteyse veya hiç okunabilir dosya yoksa.
        """
        if not name.strip():
            raise ValueError("Ders adı boş olamaz.")
        if exam_date <= today:
            raise ValueError("Sınav tarihi bugünden sonra olmalı.")
        report, chunks = self._parse(files)
        if not chunks:
            raise ValueError("Okunabilir not bulunamadı. " + " ".join(report.errors))
        vectors = self._embedder.embed([c.text for c in chunks])
        questions, calls, errors = generate_question_bank(self._client, chunks, target=bank_size)
        if not questions:
            raise ValueError("Soru bankası üretilemedi; biraz sonra tekrar deneyin.")
        course = repo.create_course(name.strip(), exam_date, today)
        repo.add_chunks(course.id, chunks, vectors)
        saved = repo.add_questions(course.id, questions)
        self.open_course(repo, course)
        tokens = sum(c.input_tokens + c.output_tokens for c in calls)
        return CourseReport(course, report, saved, tokens, errors)

    def daily_questions(self, repo: Repository, course: Course) -> list[StoredQuestion]:
        """Günün 10 sorusu (model çağrısı yok)."""
        return pick_daily_questions(repo.list_questions(course.id), repo.list_attempts(course.id))

    def submit_daily(
        self, repo: Repository, course: Course, answers: list[Answer], today: date
    ) -> None:
        """Günlük test cevaplarını kaydeder; alev bu kayda göre yanar."""
        repo.record_test(course.id, today, answers)

    def flame(self, repo: Repository, course: Course, today: date) -> FlameStatus:
        """Dersin alev durumu."""
        return flame_status(course, repo.list_daily_results(course.id), today)

    def topic_quiz(self, topic: str, count: int = 10) -> StructuredResult[Quiz]:
        """Yüklenen notlardan konuya göre kısa sınav üretir."""
        return generate_topic_quiz(self._client, self._retriever, topic, count=count)

    def summarize(self, topic: str = "") -> tuple[StructuredResult[Summary], list[SearchHit]]:
        """Yüklenen notlardan kaynak gösteren özet üretir."""
        return summarize(self._client, self._retriever, topic)

    def ask(self, question: str) -> tuple[StructuredResult[ChatAnswer] | None, list[SearchHit]]:
        """Notlara soru sorar; notlarda ilgili bölüm yoksa model çağrılmaz."""
        return ask(self._client, self._retriever, question)

    def flashcards(self, topic: str = "", count: int = 12) -> StructuredResult[FlashcardSet]:
        """Bilgi kartı destesi üretir."""
        return generate_flashcards(self._client, self._retriever, topic, count=count)

    def study_plan(
        self, repo: Repository, course: Course, today: date
    ) -> tuple[StructuredResult[TopicList], list[PlanDay]]:
        """Konuları modelle çıkarır, günlere kodla dağıtır.

        Raises:
            ValueError: Derste kaynak yoksa veya sınav geçmişse.
        """
        chunks = repo.list_chunks(course.id)
        if not chunks:
            raise ValueError("Plan için önce derse kaynak ekle.")
        result = extract_topics(self._client, chunks)
        return result, schedule(result.value.topics, today, course.exam_date)
