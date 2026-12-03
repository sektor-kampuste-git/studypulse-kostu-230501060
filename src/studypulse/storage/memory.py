"""Bellek içi ``Repository``: testler ve veritabanısız yerel deneme için."""

from __future__ import annotations

import uuid
from datetime import date, datetime

import numpy as np

from studypulse.rag.documents import Chunk
from studypulse.rag.store import InMemoryVectorStore, SearchHit
from studypulse.schemas import QuizQuestion
from studypulse.storage.base import (
    Answer,
    Attempt,
    Course,
    DailyResult,
    SavedItem,
    SourceInfo,
    StoredQuestion,
)


class InMemoryRepository:
    """Supabase ile aynı davranışı bellekte taklit eder."""

    def __init__(self) -> None:
        """Boş depo."""
        self.courses: dict[str, Course] = {}
        self.questions: list[StoredQuestion] = []
        self.attempts: dict[str, list[Attempt]] = {}
        self.results: dict[str, dict[date, DailyResult]] = {}
        self.stores: dict[str, InMemoryVectorStore] = {}
        self.items: dict[str, list[SavedItem]] = {}

    def list_courses(self) -> list[Course]:
        """Dersleri sınav tarihine göre sıralar."""
        return sorted(self.courses.values(), key=lambda c: c.exam_date)

    def create_course(self, name: str, exam_date: date, streak_start: date) -> Course:
        """Veritabanındaki ``exam_after_start`` kuralını burada da uygular."""
        if exam_date < streak_start:
            raise ValueError("Sınav tarihi başlangıç gününden önce olamaz.")
        course = Course(str(uuid.uuid4()), name, exam_date, streak_start)
        self.courses[course.id] = course
        return course

    def add_questions(self, course_id: str, questions: list[QuizQuestion]) -> int:
        """Soruları ekler."""
        for q in questions:
            self.questions.append(StoredQuestion(str(uuid.uuid4()), course_id, q))
        return len(questions)

    def list_questions(self, course_id: str) -> list[StoredQuestion]:
        """Dersin soruları."""
        return [q for q in self.questions if q.course_id == course_id]

    def list_attempts(self, course_id: str) -> list[Attempt]:
        """Dersin cevapları."""
        return list(self.attempts.get(course_id, []))

    def list_daily_results(self, course_id: str) -> list[DailyResult]:
        """Dersin günlük sonuçları."""
        return sorted(self.results.get(course_id, {}).values(), key=lambda r: r.day)

    def record_test(self, course_id: str, day: date, answers: list[Answer]) -> None:
        """Aynı gün ikinci test, günlük sonucu günceller (veritabanındaki upsert gibi)."""
        self.attempts.setdefault(course_id, []).extend(
            Attempt(a.question_id, day, a.is_correct) for a in answers
        )
        self.results.setdefault(course_id, {})[day] = DailyResult(
            day, len(answers), sum(a.is_correct for a in answers)
        )

    def add_chunks(self, course_id: str, chunks: list[Chunk], vectors: np.ndarray) -> int:
        """Parçaları dersin bellek içi deposuna ekler."""
        self.stores.setdefault(course_id, InMemoryVectorStore()).add(chunks, vectors)
        return len(chunks)

    def match_chunks(
        self, course_id: str, query: np.ndarray, k: int, files: list[str] | None = None
    ) -> list[SearchHit]:
        """Benzerlik araması; dosya filtresi uygulanır."""
        store = self.stores.get(course_id)
        if store is None:
            return []
        hits = store.search(query, len(store))
        if files is not None:
            hits = [h for h in hits if h.chunk.file in files]
        return hits[:k]

    def list_sources(self, course_id: str) -> list[SourceInfo]:
        """Dosya başına sayfa ve parça sayısı."""
        store = self.stores.get(course_id)
        if store is None:
            return []
        info: dict[str, tuple[set[int], int]] = {}
        for c in store.chunks:
            pages, count = info.get(c.file, (set(), 0))
            info[c.file] = (pages | {c.page}, count + 1)
        return [SourceInfo(f, len(p), n) for f, (p, n) in sorted(info.items())]

    def delete_source(self, course_id: str, file: str) -> None:
        """Dosyanın parçalarını kaldırır (depoyu kalanlarla yeniden kurar)."""
        store = self.stores.get(course_id)
        if store is None or store._vectors is None:
            return
        keep = [i for i, c in enumerate(store.chunks) if c.file != file]
        rebuilt = InMemoryVectorStore()
        rebuilt.add([store.chunks[i] for i in keep], store._vectors[keep])
        self.stores[course_id] = rebuilt

    def save_item(self, course_id: str, kind: str, title: str, payload: dict) -> SavedItem:
        """Çalışmayı kaydeder."""
        item = SavedItem(str(uuid.uuid4()), kind, title, payload, datetime.now().isoformat())
        self.items.setdefault(course_id, []).insert(0, item)
        return item

    def list_items(self, course_id: str) -> list[SavedItem]:
        """En yeniden eskiye."""
        return list(self.items.get(course_id, []))

    def list_chunks(self, course_id: str) -> list[Chunk]:
        """Dosya ve sayfa sırasıyla parçalar."""
        store = self.stores.get(course_id)
        return sorted(store.chunks, key=lambda c: (c.file, c.page)) if store else []
