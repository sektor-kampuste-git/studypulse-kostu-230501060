"""Kalıcı veri katmanının arayüzü ve veri sınıfları.

Uygulama yalnızca ``Repository`` arayüzünü tanır. Gerçek ortamda Supabase,
testlerde bellek içi sürüm kullanılır; iş mantığı ikisini ayırt etmez.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from typing import Protocol
from zoneinfo import ZoneInfo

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
