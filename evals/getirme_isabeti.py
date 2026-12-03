"""Getirme isabeti: vektör, anahtar kelime (BM25) ve hibrit aramanın karşılaştırması.

Her soru için doğru kaynak belge bilinir (``evals/getirme/sorular.json``). Ölçütler:
    isabet@1  · ilk getirilen parça doğru belgeden mi?
    isabet@4  · ilk 4 parçadan en az biri doğru belgeden mi?  (uygulama k=4–8 parça kullanır)
    MRR       · doğru belgenin ilk göründüğü sıranın tersi, ortalaması

Kullanım (proje kökünden):
    python evals/getirme_isabeti.py              # üç yöntem (gömme için .env'de anahtar gerekir)
    python evals/getirme_isabeti.py --anahtar    # yalnızca BM25 (ağsız)

Parçalama uygulamadakiyle aynıdır (``chunk_pages``, 1200 karakter, 150 örtüşme).
Sonuç: evals/sonuclar/getirme_<tarih>.json + README tablosu.
"""

from __future__ import annotations

import json
import sys
from datetime import date
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
DATA = Path(__file__).with_name("getirme")
RESULTS = Path(__file__).with_name("sonuclar")

from studypulse.rag import Retriever, chunk_pages, load_document  # noqa: E402

K = 4


def evaluate(retriever: Retriever, questions: list[dict]) -> dict:
    hit1 = hitk = rr = 0.0
    misses = []
    for q in questions:
        files = [h.chunk.file for h in retriever.retrieve(q["soru"], k=K)]
        rank = next((i for i, f in enumerate(files) if f == q["kaynak"]), None)
        hit1 += rank == 0
        hitk += rank is not None
        rr += 1 / (rank + 1) if rank is not None else 0
        if rank != 0:
            misses.append({"soru": q["soru"], "beklenen": q["kaynak"], "ilk": files[:1]})
    n = len(questions)
    return {"isabet@1": round(hit1 / n, 3), f"isabet@{K}": round(hitk / n, 3), "mrr": round(rr / n, 3),
            "kacirilan": misses}


def main(keyword_only: bool) -> int:
    questions = json.loads((DATA / "sorular.json").read_text(encoding="utf-8"))
    chunks = []
    for path in sorted((DATA / "derlem").glob("*.md")):
        chunks += chunk_pages(load_document(path.read_bytes(), path.name))
    methods = ["anahtar"] if keyword_only else ["vektor", "anahtar", "hibrit"]

    embedder = None
    if not keyword_only:
        load_dotenv(ROOT / ".env")
        from studypulse.config import Settings
        from studypulse.rag import OpenAICompatibleEmbedder
        embedder = OpenAICompatibleEmbedder(Settings.from_env())

    class NoEmbed:  # anahtar kelime araması gömme çağırmaz
        def embed(self, texts):
            raise RuntimeError("gömme kullanılmamalı")

    vectors = embedder.embed([c.text for c in chunks]) if embedder else None
    report = {"tarih": date.today().isoformat(), "soru": len(questions), "parca": len(chunks), "k": K, "yontemler": {}}
    print(f"| Yöntem | Soru | İsabet@1 | İsabet@{K} | MRR |\n|---|---|---|---|---|")
    for method in methods:
        retriever = Retriever(embedder or NoEmbed(), method=method)
        if vectors is not None:
            retriever.store.add(chunks, vectors)
        else:
            retriever.store.add(chunks, [[1.0]] * len(chunks))
        r = evaluate(retriever, questions)
        report["yontemler"][method] = r
        print(f"| {method} | {len(questions)} | %{100 * r['isabet@1']:.0f} | %{100 * r[f'isabet@{K}']:.0f} | {r['mrr']} |")
    RESULTS.mkdir(exist_ok=True)
    suffix = "_anahtar" if keyword_only else ""
    out = RESULTS / f"getirme_{report['tarih']}{suffix}.json"
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nSonuç dosyası: {out.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main("--anahtar" in sys.argv))
