"""Supabase (PostgreSQL) üzerinde ``Repository``.

İstemci, giriş yapmış kullanıcının oturum anahtarıyla çalışır; RLS politikaları
sayesinde sorgular yalnızca o kullanıcının satırlarını görür. ``user_id`` sütunları
veritabanında ``auth.uid()`` ile otomatik doldurulur, koddan gönderilmez.
"""

from __future__ import annotations

from datetime import date

from studypulse.schemas import QuizQuestion, SourceRef
from studypulse.storage.base import Answer, Attempt, Course, DailyResult, StoredQuestion


def _d(value: str) -> date:
    return date.fromisoformat(value[:10])


class SupabaseRepository:
    """``supabase.Client`` kullanan depo."""

    def __init__(self, client) -> None:
        """Giriş yapılmış bir Supabase istemcisi alır."""
        self._db = client

    def list_courses(self) -> list[Course]:
        """Kullanıcının dersleri."""
        rows = self._db.table("courses").select("*").order("exam_date").execute().data
        return [Course(r["id"], r["name"], _d(r["exam_date"]), _d(r["streak_start"])) for r in rows]

    def create_course(self, name: str, exam_date: date, streak_start: date) -> Course:
        """Yeni ders ekler."""
        row = (
            self._db.table("courses")
            .insert(
                {
                    "name": name,
                    "exam_date": exam_date.isoformat(),
                    "streak_start": streak_start.isoformat(),
                }
            )
            .execute()
            .data[0]
        )
        return Course(row["id"], row["name"], _d(row["exam_date"]), _d(row["streak_start"]))

    def add_questions(self, course_id: str, questions: list[QuizQuestion]) -> int:
        """Soruları tek istekte ekler."""
        if not questions:
            return 0
        payload = [
            {
                "course_id": course_id,
                "question": q.question,
                "options": q.options,
                "correct_index": q.correct_index,
                "explanation": q.explanation,
                "source_file": q.source.file,
                "source_page": q.source.page,
            }
            for q in questions
        ]
        return len(self._db.table("questions").insert(payload).execute().data)

    def list_questions(self, course_id: str) -> list[StoredQuestion]:
        """Dersin soru bankası."""
        rows = (
            self._db.table("questions").select("*").eq("course_id", course_id).execute().data
        )
        return [
            StoredQuestion(
                r["id"],
                r["course_id"],
                QuizQuestion(
                    question=r["question"],
                    options=r["options"],
                    correct_index=r["correct_index"],
                    explanation=r["explanation"],
                    source=SourceRef(file=r["source_file"], page=r["source_page"]),
                ),
            )
            for r in rows
        ]

    def list_attempts(self, course_id: str) -> list[Attempt]:
        """Dersteki cevaplar."""
        rows = (
            self._db.table("attempts")
            .select("question_id, answered_on, is_correct")
            .eq("course_id", course_id)
            .execute()
            .data
        )
        return [Attempt(r["question_id"], _d(r["answered_on"]), r["is_correct"]) for r in rows]

    def list_daily_results(self, course_id: str) -> list[DailyResult]:
        """Dersteki günlük sonuçlar."""
        rows = (
            self._db.table("daily_results")
            .select("day, total, correct")
            .eq("course_id", course_id)
            .order("day")
            .execute()
            .data
        )
        return [DailyResult(_d(r["day"]), r["total"], r["correct"]) for r in rows]

    def record_test(self, course_id: str, day: date, answers: list[Answer]) -> None:
        """Cevapları ve günlük sonucu yazar; aynı gün tekrar çözülürse sonuç güncellenir."""
        if not answers:
            return
        self._db.table("attempts").insert(
            [
                {
                    "course_id": course_id,
                    "question_id": a.question_id,
                    "answered_on": day.isoformat(),
                    "chosen_index": a.chosen_index,
                    "is_correct": a.is_correct,
                }
                for a in answers
            ]
        ).execute()
        self._db.table("daily_results").upsert(
            {
                "course_id": course_id,
                "day": day.isoformat(),
                "total": len(answers),
                "correct": sum(a.is_correct for a in answers),
            },
            on_conflict="course_id,day",
        ).execute()
