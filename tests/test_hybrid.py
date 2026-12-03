"""Hibrit arama: BM25 + vektör, RRF ile (ağ yok)."""

import numpy as np
import pytest

from studypulse.rag import Retriever
from studypulse.rag.documents import Chunk
from studypulse.rag.keyword import BM25, rrf, tokenize


class BlindEmbedder:
    """Anlamı hiç yakalamayan gömücü: her metne ayrı bir eksen verir, yani soru hiçbir
    parçaya benzemez (vektör araması işe yaramaz; yalnızca anahtar kelime bulabilir)."""

    seen: dict = {}

    def embed(self, texts):
        rows = np.zeros((len(texts), 64), dtype=np.float32)
        for i, t in enumerate(texts):
            rows[i, self.seen.setdefault(t, len(self.seen) % 64)] = 1.0
        return rows


CHUNKS = [
    Chunk("c1", "fizik.pdf", 1, "Manyetik akı bir yüzeyden geçen alan çizgilerinin ölçüsüdür."),
    Chunk("c2", "fizik.pdf", 2, "Lenz yasasına göre indüklenen akım akı değişimine karşı koyar."),
    Chunk("c3", "fizik.pdf", 3, "Transformatörlerde sarım sayıları oranı gerilim oranını belirler."),
]


def test_turkish_tokenize_folds_case_and_suffixes():
    assert tokenize("LENZ Yasası, yasasına göre İndüksiyon") == ["lenz", "yasas", "yasas", "göre", "indük"]


def test_bm25_ranks_keyword_match_first():
    scores = BM25([c.text for c in CHUNKS]).scores("Lenz yasası nedir?")
    assert scores.index(max(scores)) == 1 and scores[0] == 0


def test_rrf_rewards_agreement():
    assert rrf([["a", "b", "c"], ["b", "a", "d"]])[:2] in (["a", "b"], ["b", "a"])
    assert rrf([["x", "y"], ["y", "z"]])[0] == "y"


@pytest.mark.parametrize("method,found", [("hibrit", True), ("anahtar", True), ("vektor", False)])
def test_hybrid_finds_named_concept_when_vectors_fail(method, found):
    retriever = Retriever(BlindEmbedder(), method=method)
    retriever.index(CHUNKS)
    hits = retriever.retrieve("Lenz yasası", k=1, min_score=0.99)
    assert (bool(hits) and hits[0].chunk.chunk_id == "c2") is found


def test_unrelated_query_still_returns_nothing():
    retriever = Retriever(BlindEmbedder())
    retriever.index(CHUNKS)
    assert retriever.retrieve("Osmanlı tarihi padişahlar", k=3, min_score=0.99) == []
