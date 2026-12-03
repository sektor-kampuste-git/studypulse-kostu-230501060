"""Günlük test seçimi ve alev (seri) hesabı.

Burada model çağrısı yoktur; her şey veritabanındaki kayıtlardan deterministik olarak
hesaplanır. Bu yüzden kurallar birim testlerle tam olarak doğrulanabilir.
"""

from __future__ import annotations

import random
from dataclasses import dataclass
from datetime import date, timedelta
from enum import Enum

from studypulse.storage import Attempt, Course, DailyResult, StoredQuestion

DAILY_QUESTION_COUNT = 10


def pick_daily_questions(
    questions: list[StoredQuestion],
    attempts: list[Attempt],
    *,
    n: int = DAILY_QUESTION_COUNT,
    rng: random.Random | None = None,
) -> list[StoredQuestion]:
    """Günün sorularını seçer.

    Öncelik sırası:
        1. Son cevabı yanlış olan sorular (yanlışlar tekrar gelir),
        2. Hiç sorulmamış sorular,
        3. En uzun süredir sorulmamış sorular.
    """
    rng = rng or random.Random()
    last: dict[str, Attempt] = {}
    for a in sorted(attempts, key=lambda a: a.answered_on):
        last[a.question_id] = a

    wrong = [q for q in questions if q.id in last and not last[q.id].is_correct]
    fresh = [q for q in questions if q.id not in last]
    seen_ok = sorted(
        (q for q in questions if q.id in last and last[q.id].is_correct),
        key=lambda q: last[q.id].answered_on,
    )
    rng.shuffle(wrong)
    rng.shuffle(fresh)
    chosen = (wrong + fresh + seen_ok)[:n]
    rng.shuffle(chosen)
    return chosen


class FlameState(str, Enum):
    """Alevin durumu."""

    NOT_STARTED = "başlamadı"
    BURNING = "yanıyor"  # bugünkü test çözüldü
    WAITING = "bekliyor"  # dün çözüldü, bugün henüz çözülmedi
    OUT = "söndü"  # en az bir gün kaçırıldı
    FINISHED = "tamamlandı"  # sınav günü geldi/geçti


@dataclass(frozen=True)
class FlameStatus:
    """Ekranda gösterilecek alev bilgisi."""

    state: FlameState
    streak: int
    days_left: int
    completed_days: int
    total_days: int
    completed_today: bool


def flame_status(course: Course, results: list[DailyResult], today: date) -> FlameStatus:
    """Sınav takvimine ve günlük sonuçlara göre alevi hesaplar.

    Kural (geçici, kullanıcıyla kararlaştırıldı): o gün testi **bitirmek** alevi yakar;
    puan şartı yoktur. Alev ``streak_start`` gününden sınav gününe kadar sürer.
    """
    done = {r.day for r in results if r.total > 0}
    total_days = max((course.exam_date - course.streak_start).days, 1)
    days_left = (course.exam_date - today).days
    completed_today = today in done
    completed_days = len({d for d in done if course.streak_start <= d < course.exam_date})

    streak = 0
    day = today if completed_today else today - timedelta(days=1)
    while day >= course.streak_start and day in done:
        streak += 1
        day -= timedelta(days=1)

    if today < course.streak_start:
        state = FlameState.NOT_STARTED
    elif today >= course.exam_date:
        state = FlameState.FINISHED
    elif completed_today:
        state = FlameState.BURNING
    elif today == course.streak_start or (today - timedelta(days=1)) in done:
        state = FlameState.WAITING
    else:
        state = FlameState.OUT

    return FlameStatus(state, streak, days_left, completed_days, total_days, completed_today)


def recent_accuracy(results: list[DailyResult], last: int = 4) -> int | None:
    """Son ``last`` günlük testteki doğru yüzdesi; hiç test yoksa None."""
    recent = sorted(results, key=lambda r: r.day)[-last:]
    total = sum(r.total for r in recent)
    return round(100 * sum(r.correct for r in recent) / total) if total else None
