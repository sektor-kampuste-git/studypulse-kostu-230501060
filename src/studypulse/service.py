"""Arayüzün konuştuğu tek kapı (facade).

Arayüz; PDF okuma, gömme, model çağrısı, veritabanı gibi ayrıntıları bilmez, yalnızca bu
sınıfın metotlarını çağırır. Böylece Streamlit yerine başka bir arayüz aynı iş mantığını
değiştirmeden kullanabilir.

İki kaynak modu vardır:
    * ``notes``  : Kitaplığım'da seçili belge (PDF ya da kaydedilmiş metin; pgvector),
                   çıktılar sayfa kaynaklı
    * ``general``: modelin genel bilgisi, kaynaksız; arayüzde "kontrol et" etiketiyle

Kullanıcı ders adı girmek zorunda değildir: yüklenen belgeler gizli bir "Kitaplığım"
dersine kaydedilir. Ders adları yalnızca sınav takvimi ve ders programı için kullanılır.
"""

from __future__ import annotations

import functools
from dataclasses import dataclass, field
from datetime import date, time

from studypulse.features.chat import ask
from studypulse.features.english import DailyQuizCache, Streak, english_streak, generate_english_quiz
from studypulse.features.flashcards import generate_flashcards
from studypulse.features.general import general_answer, general_flashcards
from studypulse.features.methods import generate_cornell, generate_mind_map
from studypulse.features.plan import PlanDay, extract_topics, schedule
from studypulse.features.quiz import generate_general_quiz, topic_quiz_with_context
from studypulse.features.report import TopicStat, attempt_payload, weak_topics
from studypulse.features.verify import verify
from studypulse.features.summary import summarize
from studypulse.llm import LLMClient, StructuredResult
from studypulse.llm.routing import task
from studypulse.privacy import redact
from studypulse.rag import (
    Chunk,
    DocumentError,
    Embedder,
    Retriever,
    SearchHit,
    chunk_pages,
    load_document,
)
from studypulse.schemas import CornellNote, FlashcardSet, MindMap, Quiz, Summary, TopicList
from studypulse.storage import Course, Exam, Repository, ScheduleEntry
from studypulse.storage.vector import CourseVectorStore

LIBRARY_NAME = "Kitaplığım"
DAILY_ENGLISH = DailyQuizCache()  # süreç genelinde paylaşılır: aynı seviyeye günde aynı 10 soru


def routed(name: str):
    """Metodun model çağrılarını ``name`` görevine bağlar (görev bazlı yönlendirme, ``llm.routing``)."""
    def wrap(method):
        @functools.wraps(method)
        def inner(*args, **kwargs):
            with task(name):
                return method(*args, **kwargs)
        return inner
    return wrap
TEXT_LIMITS = (50, 20_000)


@dataclass(frozen=True)
class Document:
    """Kitaplıktaki bir belge (PDF ya da kaydedilmiş metin)."""

    course_id: str
    file: str
    pages: int


@dataclass(frozen=True)
class AssistantReply:
    """Asistan cevabı. ``general`` ise kaynak yoktur ve arayüzde etiketlenir."""

    answer: str
    sources: list[dict]
    explanation: str | None
    general: bool
    confident: bool = True


@dataclass
class IndexReport:
    """Kaynak ekleme sonucu: hangi dosyadan kaç sayfa ve parça alındı."""

    files: dict[str, int] = field(default_factory=dict)
    chunks: int = 0
    errors: list[str] = field(default_factory=list)


class StudyService:
    """Bir tarayıcı oturumunun çalışma hizmeti."""

    def __init__(self, client: LLMClient, embedder: Embedder) -> None:
        """Hizmeti, dışarıdan verilen istemcilerle kurar (testte sahteleri verilir)."""
        self._client = client
        self._embedder = embedder
        self._retriever = Retriever(embedder)
        self.mode = "general"

    # Kaynak modu ------------------------------------------------------------------------
    def use_notes(self, repo: Repository, course: Course, files: list[str] | None = None) -> None:
        """Bir dersin kalıcı kaynaklarını kullan (``files`` = yalnızca bu dosyalar)."""
        self._retriever = Retriever(self._embedder, CourseVectorStore(repo, course.id, files))
        self.mode = "notes"

    def use_document(self, repo: Repository, doc: Document) -> None:
        """Kitaplıkta seçilen tek belgeyi kullan."""
        self.use_notes(repo, Course(doc.course_id, ""), [doc.file])

    def use_general(self) -> None:
        """Belge olmadan, genel bilgiyle çalış."""
        self.mode = "general"

    # Kitaplık ve dersler ------------------------------------------------------------------
    @staticmethod
    def course_by_name(repo: Repository, name: str) -> Course:
        """Ada göre dersi bulur, yoksa oluşturur (büyük/küçük harf duyarsız)."""
        name = name.strip()
        for course in repo.list_courses():
            if course.name.casefold() == name.casefold():
                return course
        return repo.create_course(name)

    def library(self, repo: Repository) -> Course:
        """Belgelerin kaydedildiği gizli ders."""
        return self.course_by_name(repo, LIBRARY_NAME)

    @staticmethod
    def courses(repo: Repository) -> list[Course]:
        """Kullanıcının gördüğü dersler (gizli kitaplık hariç)."""
        return [c for c in repo.list_courses() if c.name != LIBRARY_NAME]

    @staticmethod
    def documents(repo: Repository) -> list[Document]:
        """Bütün belgeler (eski derslere eklenmiş kaynaklar dahil), ada göre."""
        docs = [
            Document(c.id, s.file, s.pages)
            for c in repo.list_courses()
            for s in repo.list_sources(c.id)
        ]
        return sorted(docs, key=lambda d: d.file.casefold())

    def add_documents(self, repo: Repository, files: list[tuple[str, bytes]]) -> "IndexReport":
        """Dosyaları kitaplığa ekler."""
        return self.add_sources(repo, self.library(repo), files)

    def add_text(self, repo: Repository, title: str, text: str) -> "IndexReport":
        """Yapıştırılan metni kalıcı bir belge olarak kaydeder.

        Raises:
            ValueError: Başlık boşsa ya da metin çok kısa/uzunsa.
        """
        title, text = title.strip(), text.strip()
        low, high = TEXT_LIMITS
        if not 1 <= len(title) <= 60:
            raise ValueError("Başlık 1-60 karakter olmalı.")
        if not low <= len(text) <= high:
            raise ValueError(f"Metin {low}-{high} karakter olmalı.")
        return self.add_documents(repo, [(f"{title}.txt", text.encode("utf-8"))])

    @staticmethod
    def delete_document(repo: Repository, doc: Document) -> None:
        """Belgeyi ve bütün parçalarını siler."""
        repo.delete_source(doc.course_id, doc.file)

    # Haftalık ders programı ------------------------------------------------------------------
    @staticmethod
    def timetable(repo: Repository) -> dict[tuple[int, int], str]:
        """Programı (gün, saat) → ders adı tablosu olarak döndürür."""
        names = {c.id: c.name for c in repo.list_courses()}
        grid: dict[tuple[int, int], str] = {}
        for e in repo.list_schedule():
            for hour in range(e.start.hour, max(e.end.hour, e.start.hour + 1)):
                grid[(e.weekday, hour)] = names.get(e.course_id, "?")
        return grid

    def save_timetable(self, repo: Repository, grid: dict[tuple[int, int], str]) -> int:
        """Tabloyu programa yazar: eski kayıtlar silinir, dolu her hücre bir saatlik ders olur.

        Ders adları yoksa otomatik oluşturulur; kullanıcı ayrıca ders eklemek zorunda değildir.
        Dolu hücre sayısını döndürür.
        """
        for entry in repo.list_schedule():
            repo.delete_schedule(entry.id)
        count = 0
        for (day, hour), name in sorted(grid.items()):
            name = (name or "").strip()
            if not name:
                continue
            course = self.course_by_name(repo, name[:80])
            repo.add_schedule(course.id, day, time(hour), time(hour + 1) if hour < 23 else time(23, 59), "")
            count += 1
        return count

    @staticmethod
    def day_blocks(repo: Repository, weekday: int) -> list[tuple[str, time, time]]:
        """Bir günün dersleri; art arda gelen aynı ders saatleri tek blokta birleştirilir."""
        names = {c.id: c.name for c in repo.list_courses()}
        entries: list[ScheduleEntry] = [e for e in repo.list_schedule() if e.weekday == weekday]
        blocks: list[list] = []
        for e in entries:
            name = names.get(e.course_id, "?")
            if blocks and blocks[-1][0] == name and blocks[-1][2] == e.start:
                blocks[-1][2] = e.end
            else:
                blocks.append([name, e.start, e.end])
        return [tuple(b) for b in blocks]

    # Kaynaklar --------------------------------------------------------------------------
    @staticmethod
    def _parse(files: list[tuple[str, bytes]]) -> tuple[IndexReport, list[Chunk]]:
        report = IndexReport()
        all_chunks: list[Chunk] = []
        for name, data in files:
            try:
                pages = load_document(data, name)
            except DocumentError as err:
                report.errors.append(str(err))
                continue
            report.files[name] = len(pages)
            all_chunks.extend(chunk_pages(pages))
        report.chunks = len(all_chunks)
        return report, all_chunks

    def add_sources(
        self, repo: Repository, course: Course, files: list[tuple[str, bytes]]
    ) -> IndexReport:
        """Derse kaynak ekler; aynı adlı dosya varsa yenisiyle değiştirilir."""
        report, chunks = self._parse(files)
        if chunks:
            existing = {s.file for s in repo.list_sources(course.id)}
            for name in report.files:
                if name in existing:
                    repo.delete_source(course.id, name)
            repo.add_chunks(course.id, chunks, self._embedder.embed([c.text for c in chunks]))
        return report

    # Çalışma araçları ----------------------------------------------------------------------
    @routed("ozet")
    def summarize(self, topic: str = "") -> tuple[StructuredResult[Summary], list[SearchHit]]:
        """Kaynaklı özet (genel bilgi modunda yoktur; özetin kaynağa dayanması gerekir).

        Raises:
            ValueError: Genel bilgi modundaysa.
        """
        if self.mode == "general":
            raise ValueError("Özet için Kitaplığım'dan bir belge seç; özet her zaman kaynağa dayanır.")
        return summarize(self._client, self._retriever, topic)

    @routed("asistan")
    def assistant(self, question: str) -> AssistantReply:
        """Her soruya cevap verir: belge seçiliyse önce belgede arar (kaynaklı), belgede
        ilgili bölüm yoksa ya da cevap bulunamazsa genel bilgiyle cevaplar (etiketli)."""
        if self.mode == "notes":
            result, _ = ask(self._client, self._retriever, question)
            if result is not None and result.value.found:
                a = result.value
                return AssistantReply(
                    redact(a.answer), [s.model_dump() for s in a.sources],
                    redact(a.explanation) if a.explanation else None, general=False,
                )
        g = general_answer(self._client, question).value
        return AssistantReply(redact(g.answer), [], g.explanation, general=True, confident=g.confident)

    def quiz(self, topic: str, count: int = 10, *, check: bool = True) -> StructuredResult[Quiz]:
        """10 soruluk kısa sınav; ``check`` açıkken doğrulama çağrısıyla denetlenir.

        Doğrulayıcının şüpheli bulduğu soruların ``flag`` alanı dolar (bkz. ``features.verify``).
        """
        result, context = self.draft_quiz(topic, count)
        return self.check_quiz(result, context) if check else result

    @routed("sinav")
    def draft_quiz(self, topic: str, count: int = 10) -> tuple[StructuredResult[Quiz], str | None]:
        """Doğrulanmamış sınav ve doğrulama için kullanılacak bağlam (genel modda None).

        Arayüz sınavı hemen gösterir, ``check_quiz``'i arka planda çalıştırır: öğrenci soruları
        çözerken doğrulama biter, böylece bekleme süresi doğrulama kadar kısalır.
        """
        if self.mode == "general":
            return generate_general_quiz(self._client, topic, count=count), None
        return topic_quiz_with_context(self._client, self._retriever, topic, count=count)

    @routed("dogrulama")
    def check_quiz(self, result: StructuredResult[Quiz], context: str | None) -> StructuredResult[Quiz]:
        """Doğrulama çağrısı (``features.verify``); başarısız olursa ``verified=False`` döner."""
        return verify(self._client, result, context)

    @staticmethod
    def record_attempt(
        repo: Repository, course_id: str, quiz: Quiz, choices: list[int | None], doc_key: str | None
    ) -> int:
        """Çözülen sınavın sonucunu kaydeder (zayıf konu raporu için); doğru sayısını döndürür."""
        payload = attempt_payload(quiz, choices, doc_key)
        repo.save_item(course_id, "attempt", f"Çözüm: {quiz.topic} · {payload['score']}/{payload['total']}", payload)
        return payload["score"]

    @staticmethod
    def weak_topics(repo: Repository) -> list[TopicStat]:
        """Bütün çözümlerden konu konu başarı; en zayıf konu en üstte."""
        return weak_topics([i.payload for i in repo.list_items() if i.kind == "attempt"])

    @routed("kart")
    def flashcards(self, topic: str = "", count: int = 10) -> StructuredResult[FlashcardSet]:
        """Bilgi kartı destesi."""
        if self.mode == "general":
            return general_flashcards(self._client, topic, count=count)
        return generate_flashcards(self._client, self._retriever, topic, count=count)

    @routed("cornell")
    def cornell(self, topic: str = "") -> StructuredResult[CornellNote]:
        """Cornell notu (ipucu | not | özet). Belge yoksa konu adından, kaynaksız."""
        retriever = None if self.mode == "general" else self._retriever
        return generate_cornell(self._client, retriever, topic)

    @routed("harita")
    def mind_map(self, topic: str = "") -> StructuredResult[MindMap]:
        """Zihin haritası (merkez → ana dallar → kavramlar). Belge yoksa konu adından, kaynaksız."""
        retriever = None if self.mode == "general" else self._retriever
        return generate_mind_map(self._client, retriever, topic)

    @routed("plan")
    def study_plan(
        self, repo: Repository, course: Course, exam: Exam, today: date,
        files: list[str] | None = None,
    ) -> tuple[StructuredResult[TopicList], list[PlanDay]]:
        """Seçili belgenin konularını modelle çıkarır, sınava kadar günlere kodla dağıtır.

        Raises:
            ValueError: Belge boşsa veya sınav bugün/geçmişteyse.
        """
        chunks = [c for c in repo.list_chunks(course.id) if files is None or c.file in files]
        if not chunks:
            raise ValueError("Plan için önce bir belge seç.")
        if exam.exam_date <= today:
            raise ValueError("Plan için ileri tarihli bir sınav seç.")
        result = extract_topics(self._client, chunks)
        return result, schedule(result.value.topics, today, exam.exam_date)

    # İngilizce ve alev --------------------------------------------------------------------
    @routed("ingilizce")
    def english_quiz(self, level: str, day: date) -> StructuredResult[Quiz]:
        """Günün 10 İngilizce sorusu; seviye başına günde bir kez üretilir, herkese aynısı verilir."""
        return DAILY_ENGLISH.get(level, day, lambda: generate_english_quiz(self._client, level, day))

    @staticmethod
    def submit_english(
        repo: Repository, day: date, level: str, quiz: Quiz, choices: list[int]
    ) -> int:
        """Cevapları puanlar ve günü kaydeder (alev yanar); doğru sayısını döndürür."""
        correct = sum(c == q.correct_index for q, c in zip(quiz.questions, choices))
        repo.record_english(day, level, len(quiz.questions), correct)
        return correct

    @staticmethod
    def streak(repo: Repository, today: date) -> Streak:
        """İngilizce alevi."""
        return english_streak(repo.list_english_days(), today)
