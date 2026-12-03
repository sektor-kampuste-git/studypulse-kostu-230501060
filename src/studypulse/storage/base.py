"""Kalıcı veri katmanının arayüzü ve veri sınıfları.

Uygulama yalnızca ``Repository`` arayüzünü tanır. Gerçek ortamda Supabase,
testlerde bellek içi sürüm kullanılır; iş mantığı ikisini ayırt etmez.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from typing import Protocol
from zoneinfo import ZoneInfo

import numpy as np

from studypulse.rag.documents import Chunk
from studypulse.rag.store import SearchHit
from studypulse.schemas import QuizQuestion

TURKEY = ZoneInfo("Europe/Istanbul")


def today_tr() -> date:
    """Türkiye saatine göre bugünün tarihi; alev gece yarısı İstanbul saatiyle döner."""
    return datetime.now(TURKEY).date()


@dataclass(frozen=True)
class Course:
    """Bir ders ve sınav takvimi."""

    id: str
    name: str
    exam_date: date
    streak_start: date


@dataclass(frozen=True)
class StoredQuestion:
    """Veritabanındaki soru: doğrulanmış soru + kimliği."""

    id: str
    course_id: str
    question: QuizQuestion


@dataclass(frozen=True)
class Attempt:
    """Tek bir cevap kaydı."""

    question_id: str
    answered_on: date
    is_correct: bool


@dataclass(frozen=True)
class DailyResult:
    """Bir günün test sonucu; alev bu kayıtlara bakar."""

    day: date
    total: int
    correct: int


@dataclass(frozen=True)
class SourceInfo:
    """Bir derse eklenmiş kaynak dosya."""

    file: str
    pages: int
    chunks: int


@dataclass(frozen=True)
class SavedItem:
    """Kaydedilmiş çalışma: özet, sınav sonucu, bilgi kartları veya plan."""

    id: str
    kind: str
    title: str
    payload: dict
    created_at: str


@dataclass(frozen=True)
class Answer:
    """Kullanıcının bir soruya verdiği cevap."""

    question_id: str
    chosen_index: int
    is_correct: bool


class Repository(Protocol):
    """Kalıcı veri işlemleri. Uygulamalar yalnızca oturumdaki kullanıcının verisini görür."""

    def list_courses(self) -> list[Course]:
        """Kullanıcının derslerini sınav tarihine göre sıralı döndürür."""
        ...

    def create_course(self, name: str, exam_date: date, streak_start: date) -> Course:
        """Yeni ders oluşturur."""
        ...

    def add_questions(self, course_id: str, questions: list[QuizQuestion]) -> int:
        """Soruları bankaya ekler; eklenen soru sayısını döndürür."""
        ...

    def list_questions(self, course_id: str) -> list[StoredQuestion]:
        """Dersin soru bankası."""
        ...

    def list_attempts(self, course_id: str) -> list[Attempt]:
        """Dersteki bütün cevaplar."""
        ...

    def list_daily_results(self, course_id: str) -> list[DailyResult]:
        """Dersteki günlük test sonuçları."""
        ...

    def record_test(self, course_id: str, day: date, answers: list[Answer]) -> None:
        """Bir testin cevaplarını ve günlük sonucunu kaydeder."""
        ...

    def add_chunks(self, course_id: str, chunks: list[Chunk], vectors: np.ndarray) -> int:
        """Not parçalarını vektörleriyle saklar."""
        ...

    def match_chunks(
        self, course_id: str, query: np.ndarray, k: int, files: list[str] | None = None
    ) -> list[SearchHit]:
        """Soruya en benzer parçaları (isteğe bağlı olarak yalnızca seçili dosyalarda) bulur."""
        ...

    def list_sources(self, course_id: str) -> list[SourceInfo]:
        """Dersin kaynak dosyaları."""
        ...

    def delete_source(self, course_id: str, file: str) -> None:
        """Bir kaynağı ve bütün parçalarını siler."""
        ...

    def save_item(self, course_id: str, kind: str, title: str, payload: dict) -> SavedItem:
        """Bir çalışmayı kaydeder."""
        ...

    def list_items(self, course_id: str) -> list[SavedItem]:
        """Dersin kayıtlı çalışmaları, en yeniden eskiye."""
        ...

    def list_chunks(self, course_id: str) -> list[Chunk]:
        """Dersin bütün parçaları (vektörsüz), dosya ve sayfa sırasıyla."""
        ...
