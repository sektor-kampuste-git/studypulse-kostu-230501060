"""Modelden beklenen tipli çıktı şemaları.

Modelin ürettiği her JSON bu sınıflardan birine dönüştürülür. Şemaya uymayan çıktı
kullanıcıya hiç gösterilmez; ``llm.structured`` modülü hatayı modele geri bildirip
yeniden dener.
"""

from __future__ import annotations

import re

from pydantic import BaseModel, Field, field_validator, model_validator


class SourceRef(BaseModel):
    """Bir bilginin geldiği dosya ve sayfa."""

    file: str = Field(min_length=1, description="Yüklenen dosyanın adı")
    page: int = Field(ge=1, description="1'den başlayan sayfa numarası")


class Summary(BaseModel):
    """Belge ve modelin bilgisi harmanlanarak yazılmış tek, akıcı özet.

    ``body`` Markdown'dır (paragraf, ``##`` alt başlık, madde işareti); HTML içeremez.
    ``sources`` özetin dayandığı belge sayfalarıdır ve arayüzde en altta tek satır gösterilir.
    """

    title: str = Field(min_length=1, max_length=120)
    body: str = Field(min_length=200, max_length=6000)
    sources: list[SourceRef] = Field(min_length=1, max_length=20)

    @field_validator("body")
    @classmethod
    def _no_html(cls, body: str) -> str:
        """Model çıktısında HTML etiketi olmamalı (arayüzde düz Markdown olarak gösterilir)."""
        if re.search(r"<\s*/?\s*[a-zA-Z][^>]*>", body):
            raise ValueError("özet HTML etiketi içermemeli; yalnızca Markdown kullan")
        return body.strip()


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
    topic: str | None = Field(default=None, max_length=60, description="Sorunun ölçtüğü kavram (1-4 kelime)")
    flag: str | None = Field(default=None, max_length=300, description="Doğrulayıcının notu; kod doldurur")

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
    """Kısa sınav. Doğru şıkkın hep en uzun şık olması gibi ipuçlarını engeller.

    ``verified``: doğrulama çağrısı yapıldıysa True, yapılamadıysa False, eski kayıtlarda None.
    """

    topic: str = Field(min_length=1)
    questions: list[QuizQuestion] = Field(min_length=1, max_length=20)
    verified: bool | None = None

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
                "şık uzunluklarını dengele: çeldiricileri doğru şık kadar ayrıntılı yaz ya da doğru şıkkı kısalt"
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


class CornellRow(BaseModel):
    """Cornell sayfasının bir satırı: solda ipucu/soru, sağda not."""

    cue: str = Field(min_length=3, max_length=140, description="Sol sütun: soru ya da anahtar kelime")
    note: str = Field(min_length=10, max_length=500, description="Sağ sütun: kısa, öz not")
    source: SourceRef | None = None  # model bilgisinden eklenen satırda boş


class CornellNote(BaseModel):
    """Üçe bölünmüş Cornell sayfası: ipuçları, notlar ve alttaki kısa özet.

    Tekrar ederken notlar gizlenir, öğrenci yalnızca ipuçlarına bakarak hatırlamaya çalışır.
    """

    title: str = Field(min_length=1, max_length=120)
    rows: list[CornellRow] = Field(min_length=4, max_length=12)
    summary: str = Field(min_length=60, max_length=700, description="Altta 2-4 cümlelik özet")

    @model_validator(mode="after")
    def _unique_cues(self) -> CornellNote:
        """Aynı ipucu iki kez yazılmamalı (tekrar sırasında karışıklık yaratır)."""
        cues = [r.cue.strip().casefold() for r in self.rows]
        if len(set(cues)) != len(cues):
            raise ValueError("aynı ipucu/soru iki kez yazılmış")
        return self


class MindBranch(BaseModel):
    """Zihin haritasında merkezden çıkan ana dal ve ona bağlı kavramlar."""

    name: str = Field(min_length=2, max_length=60)
    children: list[str] = Field(min_length=1, max_length=6)
    source: SourceRef | None = None

    @field_validator("children")
    @classmethod
    def _short_children(cls, children: list[str]) -> list[str]:
        """Alt dallar kısa ve dolu olmalı; haritada uzun cümle okunmaz."""
        cleaned = [c.strip() for c in children]
        if any(not 2 <= len(c) <= 80 for c in cleaned):
            raise ValueError("alt dallar 2-80 karakter olmalı (kısa kavram, cümle değil)")
        return cleaned


class MindMap(BaseModel):
    """Merkez konu ve 3-7 ana daldan oluşan zihin haritası."""

    center: str = Field(min_length=2, max_length=60)
    branches: list[MindBranch] = Field(min_length=3, max_length=7)

    @model_validator(mode="after")
    def _unique_branches(self) -> MindMap:
        names = [b.name.strip().casefold() for b in self.branches]
        if len(set(names)) != len(names):
            raise ValueError("aynı ana dal iki kez yazılmış")
        return self


class QuestionCheck(BaseModel):
    """Doğrulayıcının tek soru hakkındaki kararı."""

    index: int = Field(ge=0, description="0'dan başlayan soru sırası")
    ok: bool
    problem: str | None = Field(default=None, max_length=300)

    @model_validator(mode="after")
    def _problem_when_not_ok(self) -> QuestionCheck:
        """Şüpheli bulunan sorunun gerekçesi yazılmalı; kullanıcıya bu gerekçe gösterilir."""
        if not self.ok and not (self.problem or "").strip():
            raise ValueError("şüpheli bulunan sorunun 'problem' alanı dolu olmalı")
        return self


class QuizReview(BaseModel):
    """Doğrulama çağrısının çıktısı: her soru için bir karar."""

    checks: list[QuestionCheck] = Field(min_length=1, max_length=20)

    @model_validator(mode="after")
    def _unique_indices(self) -> QuizReview:
        indices = [c.index for c in self.checks]
        if len(set(indices)) != len(indices):
            raise ValueError("aynı soru için iki karar var")
        return self
