"""Bellek içi ``Repository``: testler ve veritabanısız yerel deneme için."""

from __future__ import annotations

import uuid
from datetime import date

from studypulse.schemas import QuizQuestion
from studypulse.storage.base import Answer, Attempt, Course, DailyResult, StoredQuestion


class InMemoryRepository:
    """Supabase ile aynı davranışı bellekte taklit eder."""

    def __init__(self) -> None:
        """Boş depo."""
        self.courses: dict[str, Course] = {}
        self.questions: list[StoredQuestion] = []
        self.attempts: dict[str, list[Attempt]] = {}
        self.results: dict[str, dict[date, DailyResult]] = {}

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
