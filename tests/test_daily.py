"""Günlük soru seçimi ve alev kuralları (model ve ağ yok)."""

import random
from datetime import date, timedelta

from studypulse.features.daily import FlameState, flame_status, pick_daily_questions
from studypulse.schemas import QuizQuestion
from studypulse.storage import Attempt, Course, DailyResult, StoredQuestion

D0 = date(2026, 12, 1)
COURSE = Course("c1", "Fizik", exam_date=D0 + timedelta(days=7), streak_start=D0)


def q(i):
    question = QuizQuestion(
        question=f"Soru numarası {i} nedir?",
        options=["A şıkkı", "B şıkkı", "C şıkkı", "D şıkkı"],
        correct_index=i % 4,
        explanation="Açıklama metni burada.",
        source={"file": "f.pdf", "page": 1},
    )
    return StoredQuestion(f"q{i}", "c1", question)


BANK = [q(i) for i in range(30)]


def done(*offsets):
    return [DailyResult(D0 + timedelta(days=o), 10, 7) for o in offsets]


def test_daily_test_has_ten_unique_questions():
    picked = pick_daily_questions(BANK, [], rng=random.Random(1))
    assert len(picked) == 10 and len({p.id for p in picked}) == 10


def test_wrong_answers_come_back_first():
    attempts = [Attempt("q3", D0, False), Attempt("q4", D0, True)]
    picked = {p.id for p in pick_daily_questions(BANK, attempts, rng=random.Random(2))}
    assert "q3" in picked
    assert "q4" not in picked  # doğru cevaplanan, sorulmamışlar bitene kadar beklemeli


def test_corrected_answer_is_no_longer_treated_as_wrong():
    attempts = [Attempt("q3", D0, False), Attempt("q3", D0 + timedelta(days=1), True)]
    picked = {p.id for p in pick_daily_questions(BANK, attempts, rng=random.Random(3))}
    assert "q3" not in picked


def test_flame_waits_on_first_day_and_burns_after_test():
    assert flame_status(COURSE, [], D0).state is FlameState.WAITING
    status = flame_status(COURSE, done(0), D0)
    assert status.state is FlameState.BURNING and status.streak == 1


def test_streak_counts_consecutive_days_and_survives_until_midnight():
    status = flame_status(COURSE, done(0, 1, 2), D0 + timedelta(days=3))
    assert status.state is FlameState.WAITING
    assert status.streak == 3
    assert status.days_left == 4


def test_missing_a_day_puts_the_flame_out():
    status = flame_status(COURSE, done(0, 1), D0 + timedelta(days=3))
    assert status.state is FlameState.OUT
    assert status.streak == 0


def test_flame_is_finished_on_exam_day():
    status = flame_status(COURSE, done(*range(7)), COURSE.exam_date)
    assert status.state is FlameState.FINISHED
    assert status.completed_days == 7 == status.total_days


def test_recent_accuracy_uses_last_tests_only():
    from studypulse.features.daily import recent_accuracy

    results = [DailyResult(D0 + timedelta(days=i), 10, c) for i, c in enumerate([0, 10, 5, 5, 10])]
    assert recent_accuracy(results, last=4) == 75
    assert recent_accuracy([]) is None
