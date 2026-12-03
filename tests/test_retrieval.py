"""Vektör deposu ve getirici testleri (sahte gömme ile)."""

import numpy as np
from conftest import FakeEmbedder

from studypulse.rag import Chunk, InMemoryVectorStore, Retriever

CHUNKS = [
    Chunk("a", "d.pdf", 1, "IaaS altyapıyı hizmet olarak sunar"),
    Chunk("b", "d.pdf", 2, "Hipervizör sanal makine çalıştırır"),
    Chunk("c", "d.pdf", 3, "Kubernetes konteyner düzenler"),
]


def test_store_returns_most_similar_first():
    store = InMemoryVectorStore()
    store.add(CHUNKS[:2], np.array([[1.0, 0.0], [0.0, 1.0]]))
    hits = store.search(np.array([0.1, 0.9]), k=2)
    assert hits[0].chunk.chunk_id == "b"
    assert hits[0].score > hits[1].score


def test_empty_store_returns_nothing():
    assert InMemoryVectorStore().search(np.array([1.0, 0.0])) == []


def test_retriever_finds_page_about_query():
    retriever = Retriever(FakeEmbedder())
    retriever.index(CHUNKS)
    hits = retriever.retrieve("hipervizör nedir", k=1)
    assert hits[0].chunk.page == 2


def test_min_score_filters_unrelated_queries():
    retriever = Retriever(FakeEmbedder())
    retriever.index(CHUNKS)
    assert retriever.retrieve("fotosentez klorofil", min_score=0.2) == []
