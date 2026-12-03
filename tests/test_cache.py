"""Okuma önbelleği: tekrar okumada veritabanına gidilmez, yazma önbelleği temizler."""

from studypulse.storage import InMemoryRepository
from studypulse.storage.cache import CachingRepository


class Counting(InMemoryRepository):
    def __init__(self):
        super().__init__()
        self.reads = 0

    def list_courses(self):
        self.reads += 1
        return super().list_courses()


def test_reads_are_cached_and_writes_invalidate():
    inner = Counting()
    repo = CachingRepository(inner)
    repo.list_courses()
    repo.list_courses()
    assert inner.reads == 1
    repo.create_course("Fizik II")
    assert [c.name for c in repo.list_courses()] == ["Fizik II"] and inner.reads == 2


def test_cache_expires_after_ttl():
    now = [0.0]
    inner = Counting()
    repo = CachingRepository(inner, ttl=60, clock=lambda: now[0])
    repo.list_courses()
    now[0] = 61
    repo.list_courses()
    assert inner.reads == 2


def test_deleting_items_clears_cached_list():
    from studypulse.storage import InMemoryRepository
    from studypulse.storage.cache import CachingRepository

    repo = CachingRepository(InMemoryRepository())
    course = repo.create_course("Kitaplığım")
    a = repo.save_item(course.id, "quiz", "Sınav: A", {})
    b = repo.save_item(course.id, "quiz", "Sınav: B", {})
    assert len(repo.list_items()) == 2
    repo.delete_items([a.id])
    assert [i.id for i in repo.list_items()] == [b.id]
