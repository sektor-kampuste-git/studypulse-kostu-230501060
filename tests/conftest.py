"""Testlerde ortak kullanılan sahte bileşenler. Hiçbiri ağa çıkmaz."""

import hashlib
import re
from pathlib import Path

import numpy as np
import pytest

from studypulse.llm import LLMResponse

FIXTURES = Path(__file__).parent / "fixtures"


class FakeEmbedder:
    """Kelime torbası + karma ile deterministik vektör üretir; aynı kelimeler benzer çıkar."""

    DIM = 256

    def embed(self, texts):
        rows = np.zeros((len(texts), self.DIM), dtype=np.float32)
        for i, text in enumerate(texts):
            for word in re.findall(r"\w+", text.casefold()):
                idx = int(hashlib.md5(word.encode()).hexdigest(), 16) % self.DIM
                rows[i, idx] += 1.0
        return rows


class FakeLLM:
    """Sırayla önceden yazılmış cevapları döndüren sahte model."""

    def __init__(self, replies):
        self.replies = list(replies)
        self.received = []

    def complete(self, messages, *, json_mode=False):
        self.received.append(list(messages))
        return LLMResponse(text=self.replies.pop(0), model="fake", input_tokens=10, output_tokens=5)


@pytest.fixture
def sample_pdf_bytes():
    return (FIXTURES / "ornek_ders.pdf").read_bytes()


def notes_service(replies, pdf_bytes):
    """Bellek içi depoda bir ders + örnek PDF kaynağı; hizmet bu dersin notlarını kullanır."""
    from studypulse.service import StudyService
    from studypulse.storage import InMemoryRepository

    llm = FakeLLM(replies)
    service, repo = StudyService(llm, FakeEmbedder()), InMemoryRepository()
    course = repo.create_course("Bulut Bilişim")
    report = service.add_sources(repo, course, [("ornek_ders.pdf", pdf_bytes)])
    assert report.files == {"ornek_ders.pdf": 2}
    service.use_notes(repo, course)
    return service, llm, repo, course
