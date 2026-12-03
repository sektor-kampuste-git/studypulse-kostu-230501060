"""Zayıf konu raporu: çözülen sınavlardan hangi konularda yanlış yapıldığını çıkarır.

Model çağrısı yoktur; hesap tamamen koddadır. Her çözüm (deneme) ``attempt`` türünde
kaydedilir; rapor bütün denemeleri konu konu toplar. Doğrulayıcının şüpheli bulduğu
sorular rapora katılmaz: yanlış işaretlenmiş bir cevap öğrenciyi haksız yere "zayıf"
göstermemeli.
"""

from __future__ import annotations

from dataclasses import dataclass

from studypulse.schemas import Quiz

MIN_QUESTIONS = 2  # bir konunun raporda "zayıf" sayılması için en az soru sayısı
WEAK_BELOW = 0.6   # başarı oranı bunun altındaysa konu zayıf sayılır


@dataclass(frozen=True)
class TopicStat:
    """Bir konudaki toplam sonuç."""

    topic: str
    correct: int
    total: int
    doc_key: str | None  # konunun en son çalışıldığı belge ("bu konudan sınav" için)

    @property
    def rate(self) -> float:
        return self.correct / self.total if self.total else 0.0

    @property
    def weak(self) -> bool:
        return self.total >= MIN_QUESTIONS and self.rate < WEAK_BELOW


def question_topic(question, fallback: str) -> str:
    """Sorunun konusu: modelin yazdığı etiket, yoksa sınavın konusu."""
    return (question.topic or fallback).strip()[:60] or fallback


def attempt_payload(quiz: Quiz, choices: list[int | None], doc_key: str | None) -> dict:
    """Bir çözümün kaydedilecek özeti (soru metni saklanmaz; konu ve doğru/yanlış yeter)."""
    answers = [
        {"topic": question_topic(q, quiz.topic), "correct": c == q.correct_index, "suspect": q.flag is not None}
        for q, c in zip(quiz.questions, choices)
    ]
    return {
        "quiz_topic": quiz.topic,
        "doc_key": doc_key,
        "answers": answers,
        "score": sum(a["correct"] for a in answers),
        "total": len(answers),
    }


def weak_topics(attempts: list[dict]) -> list[TopicStat]:
    """Denemeleri konu konu toplar; en zayıf konu en üstte.

    Args:
        attempts: ``attempt_payload`` çıktıları, en yeniden eskiye.
    """
    stats: dict[str, list] = {}
    for attempt in reversed(attempts):  # eskiden yeniye: son belge anahtarı kalır
        for answer in attempt.get("answers", []):
            if answer.get("suspect"):
                continue
            key = answer["topic"].casefold()
            entry = stats.setdefault(key, [answer["topic"], 0, 0, None])
            entry[1] += bool(answer["correct"])
            entry[2] += 1
            entry[3] = attempt.get("doc_key") or entry[3]
    result = [TopicStat(name, correct, total, doc) for name, correct, total, doc in stats.values()]
    return sorted(result, key=lambda s: (s.rate, -s.total, s.topic))
