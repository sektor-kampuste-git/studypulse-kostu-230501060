"""Kalıcı veri katmanının arayüzü ve veri sınıfları.

Uygulama yalnızca ``Repository`` arayüzünü tanır. Gerçek ortamda Supabase,
girişsiz modda ve testlerde bellek içi sürüm kullanılır; iş mantığı ikisini ayırt etmez.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time
from typing import Protocol
from zoneinfo import ZoneInfo

import numpy as np

from studypulse.rag.documents import Chunk
from studypulse.rag.store import SearchHit

TURKEY = ZoneInfo("Europe/Istanbul")
EXAM_KINDS = ("Vize", "Final", "Quiz", "Sunum", "Bütünleme", "Diğer")
WEEKDAYS = ("Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma", "Cumartesi", "Pazar")


def today_tr() -> date:
    """Türkiye saatine göre bugünün tarihi; alev gece yarısı İstanbul saatiyle döner."""
    return datetime.now(TURKEY).date()


@dataclass(frozen=True)
class Course:
    """Bir ders (dönem boyu kullanılır)."""

    id: str
    name: str


@dataclass(frozen=True)
class Exam:
    """Sınav takvimindeki bir sınav."""

    id: str
    course_id: str
    kind: str
    exam_date: date


@dataclass(frozen=True)
class ScheduleEntry:
    """Haftalık ders programındaki bir ders saati (0 = Pazartesi)."""

    id: str
    course_id: str
    weekday: int
    start: time
    end: time
    room: str


@dataclass(frozen=True)
class SourceInfo:
    """Bir derse eklenmiş kaynak dosya."""

    file: str
    pages: int
    chunks: int


@dataclass(frozen=True)
class SavedItem:
    """Kaydedilmiş çalışma: özet, sınav sonucu, bilgi kartları, plan."""

    id: str
    course_id: str
    kind: str
    title: str
    payload: dict
    created_at: str


def validate_exam(kind: str, exam_date: date, today: date) -> None:
    """Sınav türü ve tarihi geçerli mi? (Veritabanı kurallarının kod tarafı.)"""
    if kind not in EXAM_KINDS:
        raise ValueError(f"Sınav türü şunlardan biri olmalı: {', '.join(EXAM_KINDS)}")
    if exam_date < today:
        raise ValueError("Geçmiş tarihli sınav eklenemez.")


def validate_schedule(weekday: int, start: time, end: time, room: str) -> None:
    """Ders saati geçerli mi?"""
    if not 0 <= weekday <= 6:
        raise ValueError("Geçersiz gün.")
    if end <= start:
        raise ValueError("Bitiş saati başlangıçtan sonra olmalı.")
    if len(room) > 40:
        raise ValueError("Derslik adı en fazla 40 karakter olabilir.")


class Repository(Protocol):
    """Kalıcı veri işlemleri. Uygulamalar yalnızca oturumdaki kullanıcının verisini görür."""

    # Dersler
    def list_courses(self) -> list[Course]:
        """Kullanıcının dersleri, ada göre sıralı."""
        ...

    def create_course(self, name: str) -> Course:
        """Yeni ders oluşturur."""
        ...

    # Sınav takvimi
    def list_exams(self) -> list[Exam]:
        """Bütün sınavlar, tarihe göre sıralı."""
        ...

    def add_exam(self, course_id: str, kind: str, exam_date: date) -> Exam:
        """Sınav ekler."""
        ...

    def delete_exam(self, exam_id: str) -> None:
        """Sınavı siler."""
        ...

    # Ders programı
    def list_schedule(self) -> list[ScheduleEntry]:
        """Haftalık program, gün ve saate göre sıralı."""
        ...

    def add_schedule(
        self, course_id: str, weekday: int, start: time, end: time, room: str
    ) -> ScheduleEntry:
        """Ders saati ekler."""
        ...

    def delete_schedule(self, entry_id: str) -> None:
        """Ders saatini siler."""
        ...

    # İngilizce serisi
    def record_english(self, day: date, level: str, total: int, correct: int) -> None:
        """Günün İngilizce sonucunu yazar (aynı gün tekrar çözülürse günceller)."""
        ...

    def list_english_days(self) -> set[date]:
        """İngilizce testinin bitirildiği günler."""
        ...

    # Kaynaklar (pgvector)
    def add_chunks(self, course_id: str, chunks: list[Chunk], vectors: np.ndarray) -> int:
        """Not parçalarını vektörleriyle saklar."""
        ...

    def match_chunks(
        self, course_id: str, query: np.ndarray, k: int, files: list[str] | None = None
    ) -> list[SearchHit]:
        """Soruya en benzer parçaları (isteğe bağlı olarak yalnızca seçili dosyalarda) bulur."""
        ...

    def list_sources(self, course_id: str) -> list[SourceInfo]:
        """Dersin kaynak dosyaları."""
        ...

    def delete_source(self, course_id: str, file: str) -> None:
        """Bir kaynağı ve bütün parçalarını siler."""
        ...

    def list_chunks(self, course_id: str) -> list[Chunk]:
        """Dersin bütün parçaları (vektörsüz), dosya ve sayfa sırasıyla."""
        ...

    # Kaydedilen çalışmalar
    def save_item(self, course_id: str, kind: str, title: str, payload: dict) -> SavedItem:
        """Bir çalışmayı kaydeder."""
        ...

    def list_items(self, course_id: str | None = None) -> list[SavedItem]:
        """Kayıtlı çalışmalar, en yeniden eskiye (ders verilmezse bütün dersler)."""
        ...

    def delete_items(self, item_ids: list[str]) -> None:
        """Seçilen kayıtları siler (yalnızca kullanıcının kendi kayıtları; RLS)."""
        ...
