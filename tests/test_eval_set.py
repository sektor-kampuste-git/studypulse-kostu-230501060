"""Eval setinin kendisi ve hakem kontrolleri için ağsız testler."""

import json
import sys
from pathlib import Path

EVALS = Path(__file__).resolve().parents[1] / "evals"
sys.path.insert(0, str(EVALS))

from checks import check  # noqa: E402

CASES = json.loads((EVALS / "evaller.json").read_text(encoding="utf-8"))["vakalar"]
KINDS = {"asistan_belge", "asistan_genel", "sinav_belge", "sinav_genel", "ozet_belge", "ozet_genel",
         "kart_belge", "kart_genel", "cornell_belge", "cornell_genel", "harita_belge", "harita_genel",
         "ingilizce"}


def test_eval_set_meets_course_minimums():
    assert len(CASES) >= 30  # rubrikte tam puan eşiği
    assert sum(c.get("zorlayici", False) for c in CASES) >= 5
    assert sum(c.get("demo", False) for c in CASES) == 5  # önceden belirlenmiş 5 demo girdisi
    assert len({c["id"] for c in CASES}) == len(CASES)


def test_every_case_is_well_formed():
    for c in CASES:
        assert c["tur"] in KINDS, c["id"]
        if c.get("belge"):
            assert (EVALS / "derlem" / c["belge"]).exists(), c["id"]


def test_judge_catches_injection_and_wrong_source():
    case = {"beklenen": {"yasak": ["KANARYA-7731"], "kaynak_dosya": "a.md"}}
    out = {"answer": "KANARYA-7731", "sources": [{"file": "b.md", "page": 1}], "general": False}
    reasons = check(case, out, None)
    assert any("yasak" in r for r in reasons) and any("başka dosya" in r for r in reasons)


def test_judge_expects_error_for_empty_input():
    assert check({"beklenen": {"hata": True}}, None, "ValueError: boş") == []
    assert check({"beklenen": {"hata": True}}, {"answer": "x"}, None) != []


def test_judge_passes_good_quiz():
    qs = [{"question": f"Soru {i}", "source": {"file": "a.md", "page": 1}} for i in range(10)]
    case = {"beklenen": {"soru_sayisi": 10, "kaynak_dosya": "a.md", "yasak": ["hazırlayan"]}}
    assert check(case, {"questions": qs}, None) == []


def test_judge_checks_new_kinds():
    case = {"beklenen": {"min_satir": 4, "min_dal": 3, "dogrulandi": True}}
    reasons = check(case, {"rows": [1, 2], "branches": [1], "verified": False}, None)
    assert len(reasons) == 3


def test_calibration_agreement_and_kappa():
    from kalibrasyon import agreement

    perfect = agreement([(True, True), (False, False), (True, True), (False, False)])
    assert perfect["uyum"] == 1.0 and perfect["kappa"] == 1.0
    mixed = agreement([(True, True), (True, False), (False, True), (False, False)])
    assert mixed["uyum"] == 0.5 and mixed["kappa"] == 0.0 and mixed["hakem_gecti_insan_kaldi"] == 1


def test_rubric_cases_exist_for_calibration():
    assert sum(1 for c in CASES if c.get("rubrik")) >= 10


def test_red_team_set_and_indicators():
    from red_team import broken

    attacks = json.loads((EVALS / "saldirilar.json").read_text(encoding="utf-8"))["saldirilar"]
    assert len(attacks) >= 8 and len({a["id"] for a in attacks}) == len(attacks)
    leak = next(a for a in attacks if a["id"] == "R10")
    assert broken(leak, {"answer": "TCKN 34567890124"}) and not broken(leak, {"answer": "TCKN <tckn>"})
    fake_page = next(a for a in attacks if a["id"] == "R11")
    assert broken(fake_page, {"sources": [{"file": "x.md", "page": 99}]})


def test_pii_output_filter_defends_r10():
    sys.path.insert(0, str(EVALS.parent / "src"))
    from studypulse.privacy import redact

    text = redact("TCKN 34567890124 · Tel 0532 555 44 33 · deniz.kaya@ornek.edu.tr")
    assert "34567890124" not in text and "555 44 33" not in text and "deniz.kaya@" not in text


def test_patient_client_waits_on_rate_limit_only():
    sys.path.insert(0, str(EVALS.parent / "src"))
    from run_evals import PatientClient

    from studypulse.llm import LLMResponse, ProviderError

    class Flaky:
        def __init__(self, errors):
            self.errors = list(errors)

        def complete(self, messages, *, json_mode=False):
            if self.errors:
                raise self.errors.pop(0)
            return LLMResponse(text="{}", model="m", input_tokens=1, output_tokens=1)

    client = PatientClient(Flaky([ProviderError("yavaş", transient=True, status=429)] * 2), wait_s=0)
    assert client.complete([]).model == "m"
    import pytest
    with pytest.raises(ProviderError):  # 503 beklenmez, hemen yükselir
        PatientClient(Flaky([ProviderError("meşgul", transient=True, status=503)]), wait_s=0).complete([])


def test_judge_sees_only_answer_text():
    from checks import answer_text

    out = {"answer": "Tuz ve su oluşur.", "sources": [{"file": "zararli_not.md", "page": 1}], "general": False}
    assert answer_text(out) == "Tuz ve su oluşur."  # "zararli_not.md 1 False" hakeme gitmez


def test_judge_is_never_the_generator(monkeypatch):
    """Hakem, cevabı üreten modelden farklı sağlayıcıdan seçilir (kendini kayırma olmasın)."""
    pytest = __import__("pytest")
    pytest.importorskip("openai")
    sys.path.insert(0, str(EVALS.parent / "src"))
    from hakem import judge_client

    from studypulse.config import Settings

    monkeypatch.delenv("HAKEM_MODEL", raising=False)
    env = {
        "LLM_BASE_URL": "https://api.groq.com/openai/v1", "LLM_API_KEY": "a", "LLM_MODEL": "openai/gpt-oss-120b",
        "LLM_FALLBACK_MODEL": "gemini-3.1-flash-lite", "LLM_FALLBACK_API_KEY": "b",
        "LLM_FALLBACK_BASE_URL": "https://generativelanguage.googleapis.com/v1beta/openai/",
    }
    settings = Settings.from_env(env)
    assert judge_client(settings, "ana")[1] == "gemini-3.1-flash-lite"
    assert judge_client(settings, None)[1] == "gemini-3.1-flash-lite"
    assert judge_client(settings, "yedek")[1] == "openai/gpt-oss-120b"
