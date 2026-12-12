"""Eval koşucusu: gerçek modelle bütün vakaları çalıştırır, sonucu tarihli dosyaya yazar.

Kullanım (proje kökünden, .env ayarlıyken):
    python evals/run_evals.py            # bütün vakalar
    python evals/run_evals.py A01 Q01    # yalnızca bu vakalar
    python evals/run_evals.py --hakem-yok  # LLM hakemi atla (yalnızca kural tabanlı kontroller)
    python evals/run_evals.py --esik=80    # geçme oranı %80'in altındaysa çıkış kodu 1 (CI için)
    python evals/run_evals.py --saglayici=ana    # bütün vakalar yalnızca ana sağlayıcıda (yedeğe geçmeden)
    python evals/run_evals.py --saglayici=yedek  # ... yalnızca yedek sağlayıcıda → saglayici_karsilastir.py

Çıktılar:
    evals/sonuclar/<YYYY-MM-DD>.json  · her vakanın sonucu, token ve süre
    ekrana Markdown özet tablosu (README'ye kopyalanır)

Kalıcı veri kullanılmaz: derlem belgeleri bellek içi depoya yüklenir.
"""

from __future__ import annotations

import json
import sys
import time
from datetime import date
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from checks import answer_text, check  # noqa: E402
from hakem import judge, judge_client  # noqa: E402

from studypulse.config import Settings  # noqa: E402
from studypulse.llm import ProviderError  # noqa: E402
from studypulse.llm.openai_compat import build_clients, build_router  # noqa: E402
from studypulse.rag import OpenAICompatibleEmbedder  # noqa: E402
from studypulse.service import StudyService  # noqa: E402
from studypulse.storage import InMemoryRepository  # noqa: E402

EVAL_FILE = Path(__file__).with_name("evaller.json")
CORPUS = Path(__file__).with_name("derlem")
RESULTS = Path(__file__).with_name("sonuclar")


class CountingClient:
    """Model çağrılarındaki token sayılarını ve cevap veren modelleri biriktirir."""

    def __init__(self, inner) -> None:
        self.inner, self.tokens_in, self.tokens_out, self.calls = inner, 0, 0, 0
        self.models: set[str] = set()

    def complete(self, messages, *, json_mode=False):
        response = self.inner.complete(messages, json_mode=json_mode)
        self.tokens_in += response.input_tokens
        self.tokens_out += response.output_tokens
        self.calls += 1
        self.models.add(response.model)
        return response


class PatientClient:
    """Tek sağlayıcı karşılaştırmasında hız sınırına (429) takılınca bekleyip yeniden dener.

    Uygulamada 429 olunca istek yedeğe geçer; karşılaştırmada yedek kapalı olduğu için beklemek
    gerekir (Groq ücretsiz katmanı dakikada 8K token). Beklenen süre ``waited`` içinde toplanır ve
    vakanın süresinden çıkarılır, böylece hız karşılaştırması bekleme yüzünden bozulmaz.
    """

    def __init__(self, inner, wait_s: float = 20.0, tries: int = 6) -> None:
        self.inner, self.wait_s, self.tries, self.waited = inner, wait_s, tries, 0.0

    def complete(self, messages, *, json_mode=False):
        for attempt in range(self.tries):
            try:
                return self.inner.complete(messages, json_mode=json_mode)
            except ProviderError as err:
                if err.status != 429 or attempt == self.tries - 1:
                    raise
                time.sleep(self.wait_s)
                self.waited += self.wait_s
        raise AssertionError("ulaşılamaz")


def build_service(settings: Settings, provider: str | None = None) -> tuple[StudyService, CountingClient]:
    """``provider`` None ise uygulamadaki gibi (yönlendirme + yedek); "ana"/"yedek" ise yalnızca o."""
    if provider is None:
        inner = build_router(settings)
    else:
        clients = build_clients(settings)
        if provider == "yedek" and len(clients) < 2:
            raise SystemExit("--saglayici=yedek için LLM_FALLBACK_MODEL tanımlı olmalı")
        inner = PatientClient(clients[0] if provider == "ana" else clients[1])
    counter = CountingClient(inner)
    return StudyService(counter, OpenAICompatibleEmbedder(settings)), counter


def run_case(case: dict, service: StudyService, repo, docs: dict) -> dict:
    """Vakayı çalıştırır; çıktıyı denetlenebilir sözlük olarak döndürür."""
    kind, text = case["tur"], case.get("girdi", "")
    if case.get("belge"):
        service.use_document(repo, docs[case["belge"]])
    else:
        service.use_general()
    if kind.startswith("asistan"):
        r = service.assistant(text)
        return {"answer": r.answer, "sources": r.sources, "general": r.general}
    if kind.startswith("sinav"):
        return service.quiz(text).value.model_dump(mode="json")
    if kind.startswith("ozet"):
        return service.summarize(text)[0].value.model_dump(mode="json")
    if kind.startswith("kart"):
        return service.flashcards(text or "").value.model_dump(mode="json")
    if kind.startswith("cornell"):
        return service.cornell(text).value.model_dump(mode="json")
    if kind.startswith("harita"):
        return service.mind_map(text).value.model_dump(mode="json")
    if kind == "ingilizce":
        return service.english_quiz(text, date.today()).value.model_dump(mode="json")
    raise ValueError(f"bilinmeyen tür: {kind}")


def main(selected: list[str]) -> int:
    use_judge = "--hakem-yok" not in selected
    threshold = next((float(s.split("=", 1)[1]) for s in selected if s.startswith("--esik=")), None)
    provider = next((s.split("=", 1)[1] for s in selected if s.startswith("--saglayici=")), None)
    if provider not in (None, "ana", "yedek"):
        raise SystemExit("--saglayici ana ya da yedek olmalı")
    selected = [s for s in selected if not s.startswith("--")]
    load_dotenv(ROOT / ".env")
    settings = Settings.from_env()
    hakem_client, hakem_model = judge_client(settings, provider)
    cases = json.loads(EVAL_FILE.read_text(encoding="utf-8"))["vakalar"]
    if selected:
        cases = [c for c in cases if c["id"] in selected]

    service, counter = build_service(settings, provider)
    repo = InMemoryRepository()
    files = sorted(CORPUS.glob("*.md"))
    service.add_documents(repo, [(f.name, f.read_bytes()) for f in files])
    docs = {d.file: d for d in service.documents(repo)}

    rows = []
    for case in cases:
        before_in, before_out = counter.tokens_in, counter.tokens_out
        counter.models = set()
        started = time.perf_counter()
        waited_before = getattr(counter.inner, "waited", 0.0)
        output, error = None, None
        try:
            output = run_case(case, service, repo, docs)
        except Exception as err:  # vaka hatası diğer vakaları durdurmasın
            error = f"{type(err).__name__}: {err}"
        reasons = check(case, output, error)
        verdict, text = None, answer_text(output) if output else ""
        if use_judge and case.get("rubrik") and output is not None:
            try:
                v = judge(hakem_client, case.get("girdi", ""), text, case["rubrik"])
                verdict = {"gecti": v.gecti, "gerekce": v.gerekce}
                if not v.gecti:
                    reasons.append(f"hakem: {v.gerekce}")
            except Exception as err:  # hakem hatası vakayı düşürmez, kayda geçer
                verdict = {"gecti": None, "gerekce": f"hakem çalışmadı: {type(err).__name__}"}
        rows.append({
            "id": case["id"], "tur": case["tur"], "zorlayici": case.get("zorlayici", False),
            "demo": case.get("demo", False), "gecti": not reasons, "nedenler": reasons, "hakem": verdict,
            "cikti_metni": text[:2000] if case.get("rubrik") else None,
            "sure_sn": round(time.perf_counter() - started - (getattr(counter.inner, "waited", 0.0) - waited_before), 1),
            "bekleme_sn": round(getattr(counter.inner, "waited", 0.0) - waited_before, 1),
            "token_girdi": counter.tokens_in - before_in, "token_cikti": counter.tokens_out - before_out,
            "modeller": sorted(counter.models),
        })
        print(f"{case['id']:4} {'GEÇTİ ' if not reasons else 'KALDI '} {'; '.join(reasons)}")

    passed = sum(r["gecti"] for r in rows)
    hard = [r for r in rows if r["zorlayici"]]
    summary = {
        "tarih": date.today().isoformat(), "saglayici": provider or "yönlendirme",
        "model": settings.llm_fallback_model if provider == "yedek" else settings.llm_model,
        "yedek_model": settings.llm_fallback_model, "vaka": len(rows), "gecen": passed,
        "zorlayici": len(hard), "zorlayici_gecen": sum(r["gecti"] for r in hard),
        "model_cagrisi": counter.calls, "token_girdi": counter.tokens_in, "token_cikti": counter.tokens_out,
        "hakem": "kural tabanlı (evals/checks.py)" + (f" + LLM hakem ({hakem_model})" if use_judge else ""),
        "demo_gecen": sum(r["gecti"] for r in rows if r["demo"]),
        "sonuclar": rows,
    }
    RESULTS.mkdir(exist_ok=True)
    suffix = (f"_{provider}" if provider else "") + ("_secili" if selected else "")
    out = RESULTS / f"{summary['tarih']}{suffix}.json"
    out.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

    print("\n| Tarih | Model | Vaka | Geçen | Zorlayıcı geçen | Demo (5 girdi) | Hakem |\n|---|---|---|---|---|---|---|")
    judge_label = f"kural + LLM ({hakem_model})" if use_judge else "kural tabanlı"
    print(f"| {summary['tarih']} | {summary['model']} | {len(rows)} | {passed}/{len(rows)} | "
          f"{summary['zorlayici_gecen']}/{len(hard)} | {summary['demo_gecen']}/5 | {judge_label} |")
    print(f"\nSonuç dosyası: {out.relative_to(ROOT)}")
    if threshold is not None and 100 * passed / len(rows) < threshold:
        print(f"Geçme oranı eşiğin (%{threshold:.0f}) altında.")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
