"""Bellek içi ``Repository``: girişsiz deneme modu ve testler için.

Veritabanındaki kuralları (sınav türü, saat sırası, aynı güne tek İngilizce sonucu)
aynı şekilde uygular; böylece testler Supabase olmadan gerçek davranışı sınar.
"""

from __future__ import annotations

import uuid
from datetime import date, datetime, time

import numpy as np

from studypulse.rag.documents import Chunk
from studypulse.rag.store import InMemoryVectorStore, SearchHit
from studypulse.storage.base import (
    Course,
    Exam,
    SavedItem,
    ScheduleEntry,
    SourceInfo,
    today_tr,
    validate_exam,
    validate_schedule,
)


def _id() -> str:
    return str(uuid.uuid4())


class InMemoryRepository:
    """Supabase ile aynı davranışı bellekte taklit eder."""

    def __init__(self) -> None:
        """Boş depo."""
        self.courses: dict[str, Course] = {}
        self.exams: dict[str, Exam] = {}
        self.schedule: dict[str, ScheduleEntry] = {}
        self.english: dict[date, tuple[str, int, int]] = {}
        self.stores: dict[str, InMemoryVectorStore] = {}
        self.items: list[SavedItem] = []

    def list_courses(self) -> list[Course]:
        """Ada göre sıralı."""
        return sorted(self.courses.values(), key=lambda c: c.name.casefold())

    def create_course(self, name: str) -> Course:
        """Ders ekler."""
        name = name.strip()
        if not 1 <= len(name) <= 80:
            raise ValueError("Ders adı 1-80 karakter olmalı.")
        course = Course(_id(), name)
        self.courses[course.id] = course
        return course

    def list_exams(self) -> list[Exam]:
        """Tarihe göre sıralı."""
        return sorted(self.exams.values(), key=lambda e: e.exam_date)

    def add_exam(self, course_id: str, kind: str, exam_date: date) -> Exam:
        """Sınav ekler."""
        validate_exam(kind, exam_date, today_tr())
        exam = Exam(_id(), course_id, kind, exam_date)
        self.exams[exam.id] = exam
        return exam

    def delete_exam(self, exam_id: str) -> None:
        """Sınavı siler."""
        self.exams.pop(exam_id, None)

    def list_schedule(self) -> list[ScheduleEntry]:
        """Gün ve saate göre sıralı."""
        return sorted(self.schedule.values(), key=lambda s: (s.weekday, s.start))

    def add_schedule(
        self, course_id: str, weekday: int, start: time, end: time, room: str
    ) -> ScheduleEntry:
        """Ders saati ekler."""
        validate_schedule(weekday, start, end, room)
        entry = ScheduleEntry(_id(), course_id, weekday, start, end, room.strip())
        self.schedule[entry.id] = entry
        return entry

    def delete_schedule(self, entry_id: str) -> None:
        """Ders saatini siler."""
        self.schedule.pop(entry_id, None)

    def record_english(self, day: date, level: str, total: int, correct: int) -> None:
        """Aynı gün tekrar çözülürse sonucu günceller."""
        self.english[day] = (level, total, correct)

    def list_english_days(self) -> set[date]:
        """Testin bitirildiği günler."""
        return set(self.english)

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
        info: dict[str, tuple[set[int], int]] = {}
        for c in self.list_chunks(course_id):
            pages, count = info.get(c.file, (set(), 0))
            info[c.file] = (pages | {c.page}, count + 1)
        return [SourceInfo(f, len(p), n) for f, (p, n) in sorted(info.items())]

    def delete_source(self, course_id: str, file: str) -> None:
        """Dosyanın parçalarını kaldırır (depoyu kalanlarla yeniden kurar)."""
        store = self.stores.get(course_id)
        if store is None or len(store) == 0:
            return
        keep = [i for i, c in enumerate(store.chunks) if c.file != file]
        rebuilt = InMemoryVectorStore()
        rebuilt.add([store.chunks[i] for i in keep], store.vectors[keep])
        self.stores[course_id] = rebuilt

    def list_chunks(self, course_id: str) -> list[Chunk]:
        """Dosya ve sayfa sırasıyla parçalar."""
        store = self.stores.get(course_id)
        return sorted(store.chunks, key=lambda c: (c.file, c.page)) if store else []

    def save_item(self, course_id: str, kind: str, title: str, payload: dict) -> SavedItem:
        """Çalışmayı kaydeder."""
        item = SavedItem(_id(), course_id, kind, title[:200], payload, datetime.now().isoformat())
        self.items.insert(0, item)
        return item

    def delete_items(self, item_ids: list[str]) -> None:
        """Seçilen kayıtları siler."""
        drop = set(item_ids)
        self.items = [i for i in self.items if i.id not in drop]

    def list_items(self, course_id: str | None = None) -> list[SavedItem]:
        """En yeniden eskiye."""
        return [i for i in self.items if course_id is None or i.course_id == course_id]
