"""İngilizce günlük çalışma ve alev (seri).

Alev uygulamada yalnızca burada vardır: kullanıcı bir gün 10 soruluk İngilizce testini
bitirirse o gün "yanmış" sayılır. Seri hesabı model çağrısı içermez; birim testlerle doğrulanır.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

from studypulse.features.quiz import check_count
from studypulse.llm import LLMClient, StructuredResult, generate_structured
from studypulse.schemas import Quiz

LEVELS = ("A2", "B1", "B2", "C1")
DAILY_COUNT = 10

PROMPT = """You write daily English practice for Turkish university students.
Rules:
1. Write exactly 10 multiple-choice questions at CEFR level {level}:
   4 vocabulary, 4 grammar, 2 short reading (a 2-3 sentence passage inside the question).
2. Questions and options in English; the "explanation" field in TURKISH, one or two sentences.
3. 4 options, one correct answer; the correct option must not be identifiable by length;
   vary its position.
4. Leave "source" null. Set "topic" to "{level} günlük İngilizce".
5. Use everyday and academic contexts; avoid sensitive topics.
6. Day seed: {day} (vary the content from day to day)."""


def generate_english_quiz(client: LLMClient, level: str, day: date) -> StructuredResult[Quiz]:
    """Günün 10 İngilizce sorusunu seçilen seviyede üretir.

    Raises:
        ValueError: Seviye A2/B1/B2/C1 dışındaysa.
    """
    if level not in LEVELS:
        raise ValueError(f"Seviye şunlardan biri olmalı: {', '.join(LEVELS)}")
    return generate_structured(
        client,
        Quiz,
        PROMPT.format(level=level, day=day.isoformat()),
        "Today's 10 questions.",
        extra_check=lambda q: check_count(q, DAILY_COUNT)
        or ("source must be null" if any(x.source for x in q.questions) else None),
    )


@dataclass(frozen=True)
class Streak:
    """Alev bilgisi."""

    days: int  # ardışık gün sayısı
    done_today: bool
    week: list[tuple[date, bool]]  # bu haftanın (Pzt–Paz) günleri ve çözülüp çözülmediği

    @property
    def lit(self) -> bool:
        """Alev yanıyor mu? (Bugün çözüldüyse ya da dünden gelen seri hâlâ sürüyorsa.)"""
        return self.days > 0


def english_streak(done_days: set[date], today: date) -> Streak:
    """Seri: bugün çözüldüyse bugünden, çözülmediyse dünden geriye ardışık günler.

    Bugün henüz çözülmemesi seriyi bozmaz (gece yarısına kadar vakit var); bir gün
    tamamen kaçırılırsa seri 0'dan başlar.
    """
    done_today = today in done_days
    day = today if done_today else today - timedelta(days=1)
    count = 0
    while day in done_days:
        count += 1
        day -= timedelta(days=1)
    monday = today - timedelta(days=today.weekday())
    week = [(monday + timedelta(days=i), (monday + timedelta(days=i)) in done_days) for i in range(7)]
    return Streak(count, done_today, week)
