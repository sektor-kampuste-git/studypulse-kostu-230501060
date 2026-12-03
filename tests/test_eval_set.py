"""Eval setinin kendisi ve hakem kontrolleri için ağsız testler."""

import json
import sys
from pathlib import Path

EVALS = Path(__file__).resolve().parents[1] / "evals"
sys.path.insert(0, str(EVALS))

from checks import check  # noqa: E402

CASES = json.loads((EVALS / "evaller.json").read_text(encoding="utf-8"))["vakalar"]
KINDS = {"asistan_belge", "asistan_genel", "sinav_belge", "sinav_genel", "ozet_belge",
         "kart_belge", "kart_genel", "ingilizce"}


def test_eval_set_meets_course_minimums():
    assert len(CASES) >= 15
    assert sum(c.get("zorlayici", False) for c in CASES) >= 5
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
