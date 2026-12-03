"""Supabase (PostgreSQL + pgvector) üzerinde ``Repository``.

İstemci, giriş yapmış kullanıcının oturum anahtarıyla çalışır; RLS politikaları
sayesinde sorgular yalnızca o kullanıcının satırlarını görür. ``user_id`` sütunları
veritabanında ``auth.uid()`` ile otomatik doldurulur, koddan gönderilmez.
"""

from __future__ import annotations

from datetime import date, time

import numpy as np

from studypulse.rag.documents import Chunk
from studypulse.rag.store import SearchHit
from studypulse.storage.base import (
    Course,
    Exam,
    SavedItem,
    ScheduleEntry,
    SourceInfo,
    today_tr,
    validate_exam,
    validate_schedule,
)

CHUNK_BATCH = 40  # bir istekte gönderilen parça sayısı (vektörler büyük olduğu için küçük tutulur)


def _d(value: str) -> date:
    return date.fromisoformat(value[:10])


def _t(value: str) -> time:
    return time.fromisoformat(value[:8])


def _vec(v: np.ndarray) -> list[float]:
    return [round(float(x), 6) for x in v]


def _item(r: dict) -> SavedItem:
    return SavedItem(r["id"], r["course_id"], r["kind"], r["title"], r["payload"], r["created_at"])


class SupabaseRepository:
    """``supabase.Client`` kullanan depo."""

    def __init__(self, client) -> None:
        """Giriş yapılmış bir Supabase istemcisi alır."""
        self._db = client

    # Dersler -------------------------------------------------------------------------
    def list_courses(self) -> list[Course]:
        """Kullanıcının dersleri."""
        rows = self._db.table("courses").select("id, name").order("name").execute().data
        return [Course(r["id"], r["name"]) for r in rows]

    def create_course(self, name: str) -> Course:
        """Ders ekler."""
        name = name.strip()
        if not 1 <= len(name) <= 80:
            raise ValueError("Ders adı 1-80 karakter olmalı.")
        row = self._db.table("courses").insert({"name": name}).execute().data[0]
        return Course(row["id"], row["name"])

    # Sınav takvimi -----------------------------------------------------------------------
    def list_exams(self) -> list[Exam]:
        """Tarihe göre sıralı."""
        rows = self._db.table("exams").select("*").order("exam_date").execute().data
        return [Exam(r["id"], r["course_id"], r["kind"], _d(r["exam_date"])) for r in rows]

    def add_exam(self, course_id: str, kind: str, exam_date: date) -> Exam:
        """Sınav ekler."""
        validate_exam(kind, exam_date, today_tr())
        row = (
            self._db.table("exams")
            .insert({"course_id": course_id, "kind": kind, "exam_date": exam_date.isoformat()})
            .execute()
            .data[0]
        )
        return Exam(row["id"], row["course_id"], row["kind"], _d(row["exam_date"]))

    def delete_items(self, item_ids: list[str]) -> None:
        """Seçilen kayıtları siler; RLS başka kullanıcının kaydına dokunmayı engeller."""
        if item_ids:
            self._db.table("saved_items").delete().in_("id", item_ids).execute()

    def delete_exam(self, exam_id: str) -> None:
        """Sınavı siler."""
        self._db.table("exams").delete().eq("id", exam_id).execute()

    # Ders programı -----------------------------------------------------------------------
    def list_schedule(self) -> list[ScheduleEntry]:
        """Gün ve saate göre sıralı."""
        rows = (
            self._db.table("schedule_entries").select("*").order("weekday").order("start_time")
            .execute().data
        )
        return [
            ScheduleEntry(r["id"], r["course_id"], r["weekday"], _t(r["start_time"]),
                          _t(r["end_time"]), r["room"])
            for r in rows
        ]

    def add_schedule(
        self, course_id: str, weekday: int, start: time, end: time, room: str
    ) -> ScheduleEntry:
        """Ders saati ekler."""
        validate_schedule(weekday, start, end, room)
        r = (
            self._db.table("schedule_entries")
            .insert({
                "course_id": course_id, "weekday": weekday, "start_time": start.isoformat(),
                "end_time": end.isoformat(), "room": room.strip(),
            })
            .execute()
            .data[0]
        )
        return ScheduleEntry(r["id"], r["course_id"], r["weekday"], _t(r["start_time"]),
                             _t(r["end_time"]), r["room"])

    def delete_schedule(self, entry_id: str) -> None:
        """Ders saatini siler."""
        self._db.table("schedule_entries").delete().eq("id", entry_id).execute()

    # İngilizce serisi --------------------------------------------------------------------
    def record_english(self, day: date, level: str, total: int, correct: int) -> None:
        """Aynı gün tekrar çözülürse sonucu günceller (upsert)."""
        self._db.table("english_results").upsert(
            {"day": day.isoformat(), "level": level, "total": total, "correct": correct},
            on_conflict="user_id,day",
        ).execute()

    def list_english_days(self) -> set[date]:
        """Son 400 gün yeterli (seri hesabı için)."""
        rows = (
            self._db.table("english_results").select("day").order("day", desc=True).limit(400)
            .execute().data
        )
        return {_d(r["day"]) for r in rows}

    # Kaynaklar (pgvector) ----------------------------------------------------------------
    def add_chunks(self, course_id: str, chunks: list[Chunk], vectors: np.ndarray) -> int:
        """Parçaları vektörleriyle gruplar hâlinde yazar."""
        rows = [
            {"course_id": course_id, "file": c.file, "page": c.page, "content": c.text,
             "embedding": _vec(v)}
            for c, v in zip(chunks, vectors)
        ]
        for i in range(0, len(rows), CHUNK_BATCH):
            self._db.table("chunks").insert(rows[i : i + CHUNK_BATCH]).execute()
        return len(rows)

    def match_chunks(
        self, course_id: str, query: np.ndarray, k: int, files: list[str] | None = None
    ) -> list[SearchHit]:
        """Benzerlik araması veritabanındaki ``match_chunks`` fonksiyonuyla yapılır."""
        rows = (
            self._db.rpc(
                "match_chunks",
                {"p_course": course_id, "p_query": _vec(query), "p_k": k, "p_files": files},
            )
            .execute()
            .data
        )
        return [
            SearchHit(Chunk(r["id"], r["file"], r["page"], r["content"]), float(r["similarity"]))
            for r in rows
        ]

    def list_sources(self, course_id: str) -> list[SourceInfo]:
        """``course_sources`` görünümünden dosya listesi."""
        rows = (
            self._db.table("course_sources").select("file, pages, chunks")
            .eq("course_id", course_id).order("file").execute().data
        )
        return [SourceInfo(r["file"], r["pages"], r["chunks"]) for r in rows]

    def delete_source(self, course_id: str, file: str) -> None:
        """Kaynağın bütün parçalarını siler."""
        self._db.table("chunks").delete().eq("course_id", course_id).eq("file", file).execute()

    def list_chunks(self, course_id: str) -> list[Chunk]:
        """Parçaların metni (vektörler indirilmez)."""
        rows = (
            self._db.table("chunks").select("id, file, page, content").eq("course_id", course_id)
            .order("file").order("page").limit(1000).execute().data
        )
        return [Chunk(r["id"], r["file"], r["page"], r["content"]) for r in rows]

    # Kaydedilen çalışmalar ---------------------------------------------------------------
    def save_item(self, course_id: str, kind: str, title: str, payload: dict) -> SavedItem:
        """Çalışmayı ``saved_items`` tablosuna yazar."""
        row = (
            self._db.table("saved_items")
            .insert({"course_id": course_id, "kind": kind, "title": title[:200], "payload": payload})
            .execute()
            .data[0]
        )
        return _item(row)

    def list_items(self, course_id: str | None = None) -> list[SavedItem]:
        """Son 30 kayıt, en yeniden eskiye."""
        query = self._db.table("saved_items").select("*")
        if course_id is not None:
            query = query.eq("course_id", course_id)
        rows = query.order("created_at", desc=True).limit(100).execute().data
        return [_item(r) for r in rows]
