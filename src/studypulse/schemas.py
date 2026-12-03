"""Modelden beklenen tipli çıktı şemaları.

Modelin ürettiği her JSON bu sınıflardan birine dönüştürülür. Şemaya uymayan çıktı
kullanıcıya hiç gösterilmez; ``llm.structured`` modülü hatayı modele geri bildirip
yeniden dener.
"""

from __future__ import annotations

from pydantic import BaseModel, Field, field_validator, model_validator


class SourceRef(BaseModel):
    """Bir bilginin geldiği dosya ve sayfa."""

    file: str = Field(min_length=1, description="Yüklenen dosyanın adı")
    page: int = Field(ge=1, description="1'den başlayan sayfa numarası")


class SummaryPoint(BaseModel):
    """Özetin tek bir maddesi.

    ``sources`` boşsa madde modelin kendi bilgisinden gelir (arayüzde "kontrol et" etiketi);
    belgeye dayanma oranı ``features.grounding.check_grounding`` ile denetlenir.
    ``explanation`` isteğe bağlıdır: modelin genel bilgisiyle yazdığı, anlamayı
    kolaylaştıran açıklama veya benzetmedir; arayüzde "notlarda yok" etiketiyle
    ayrı gösterilir ki öğrenci sınav bilgisini ek açıklamadan ayırt edebilsin.
    """

    text: str = Field(min_length=10, max_length=400)
    sources: list[SourceRef] = Field(default_factory=list, max_length=4)
    explanation: str | None = Field(default=None, max_length=350)


class Summary(BaseModel):
    """Bir konu veya dosya için kaynak gösteren özet."""

    title: str = Field(min_length=1, max_length=120)
    points: list[SummaryPoint] = Field(min_length=3, max_length=10)


class QuizQuestion(BaseModel):
    """Dört şıklı, tek doğru cevaplı soru.

    ``source`` notlardan üretilen sorularda zorunludur (kodda ``check_question_sources``
    ile denetlenir); genel bilgi modunda ve İngilizce sorularında boştur.
    """

    question: str = Field(min_length=10)
    options: list[str] = Field(min_length=4, max_length=4)
    correct_index: int = Field(ge=0, le=3)
    explanation: str = Field(min_length=10)
    source: SourceRef | None = None

    @field_validator("options")
    @classmethod
    def _options_unique_and_filled(cls, options: list[str]) -> list[str]:
        """Şıklar boş olamaz ve birbirinin aynısı olamaz."""
        cleaned = [opt.strip() for opt in options]
        if any(not opt for opt in cleaned):
            raise ValueError("boş şık var")
        if len({opt.casefold() for opt in cleaned}) != len(cleaned):
            raise ValueError("aynı şık birden fazla kez yazılmış")
        return cleaned

    @property
    def correct_is_longest(self) -> bool:
        """Doğru şık, diğer bütün şıklardan kesin olarak daha uzunsa True."""
        correct_len = len(self.options[self.correct_index])
        others = [len(o) for i, o in enumerate(self.options) if i != self.correct_index]
        return correct_len > max(others)


class Quiz(BaseModel):
    """Kısa sınav. Doğru şıkkın hep en uzun şık olması gibi ipuçlarını engeller."""

    topic: str = Field(min_length=1)
    questions: list[QuizQuestion] = Field(min_length=1, max_length=20)

    @model_validator(mode="after")
    def _no_longest_answer_pattern(self) -> Quiz:
        """Sınavın yarısından fazlasında doğru şık en uzun şıksa reddedilir.

        Öğrenciler "en uzun şık doğrudur" kalıbını hızla fark eder; bu kural
        sınavın gerçekten bilgiyi ölçmesini sağlar.
        """
        if len(self.questions) < 3:
            return self
        longest = sum(q.correct_is_longest for q in self.questions)
        if longest > len(self.questions) / 2:
            raise ValueError(
                f"{len(self.questions)} sorunun {longest} tanesinde doğru şık en uzun şık; "
                "şık uzunluklarını dengele"
            )
        return self


class ChatAnswer(BaseModel):
    """Sohbet cevabı. Notlarda cevap yoksa ``found`` False olur ve kaynak gerekmez."""

    found: bool
    answer: str = Field(min_length=1, max_length=1500)
    sources: list[SourceRef] = Field(default_factory=list, max_length=6)
    explanation: str | None = Field(default=None, max_length=350)

    @model_validator(mode="after")
    def _found_needs_sources(self) -> ChatAnswer:
        """Notlardan gelen her cevap en az bir sayfaya dayanmalıdır."""
        if self.found and not self.sources:
            raise ValueError("notlardan verilen cevabın en az bir kaynağı olmalı")
        return self


class Flashcard(BaseModel):
    """Bilgi kartı: ön yüz kavram/soru, arka yüz kısa tanım/cevap."""

    front: str = Field(min_length=2, max_length=120)
    back: str = Field(min_length=5, max_length=300)
    source: SourceRef | None = None  # genel bilgi modunda boş


class FlashcardSet(BaseModel):
    """Bir konu için bilgi kartı destesi; aynı ön yüz iki kez olamaz."""

    topic: str = Field(min_length=1, max_length=120)
    cards: list[Flashcard] = Field(min_length=3, max_length=20)

    @model_validator(mode="after")
    def _unique_fronts(self) -> FlashcardSet:
        fronts = [c.front.strip().casefold() for c in self.cards]
        if len(set(fronts)) != len(fronts):
            raise ValueError("aynı kavram için iki kart var")
        return self


class Topic(BaseModel):
    """Notlardaki bir konu ve geçtiği sayfalar."""

    name: str = Field(min_length=2, max_length=80)
    file: str = Field(min_length=1)
    pages: list[int] = Field(min_length=1, max_length=40)
    weight: int = Field(ge=1, le=3, description="1 = kısa, 3 = uzun/zor konu")


class TopicList(BaseModel):
    """Çalışma planı için konu listesi (notlardaki sırayla)."""

    topics: list[Topic] = Field(min_length=2, max_length=15)


class GeneralAnswer(BaseModel):
    """Genel bilgi modunda cevap: kaynak yoktur, arayüzde "kontrol et" etiketiyle gösterilir."""

    answer: str = Field(min_length=1, max_length=1500)
    confident: bool = Field(description="Model cevabından emin değilse false")
    explanation: str | None = Field(default=None, max_length=350)
