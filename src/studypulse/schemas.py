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

    ``text`` yalnızca notlardaki bilgiyi içerir ve en az bir kaynağa dayanır.
    ``explanation`` isteğe bağlıdır: modelin genel bilgisiyle yazdığı, anlamayı
    kolaylaştıran açıklama veya benzetmedir; arayüzde "notlarda yok" etiketiyle
    ayrı gösterilir ki öğrenci sınav bilgisini ek açıklamadan ayırt edebilsin.
    """

    text: str = Field(min_length=10, max_length=400)
    sources: list[SourceRef] = Field(min_length=1)
    explanation: str | None = Field(default=None, max_length=350)


class Summary(BaseModel):
    """Bir konu veya dosya için kaynak gösteren özet."""

    title: str = Field(min_length=1, max_length=120)
    points: list[SummaryPoint] = Field(min_length=3, max_length=10)


class QuizQuestion(BaseModel):
    """Dört şıklı, tek doğru cevaplı soru."""

    question: str = Field(min_length=10)
    options: list[str] = Field(min_length=4, max_length=4)
    correct_index: int = Field(ge=0, le=3)
    explanation: str = Field(min_length=10)
    source: SourceRef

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
