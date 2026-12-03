"""Yapılandırılmış çıktı ve yeniden deneme testleri; gerçek model yerine sahte model kullanır."""

import json

import pytest
from conftest import FakeLLM

from studypulse.llm import StructuredOutputError, generate_structured
from studypulse.schemas import SourceRef

VALID = json.dumps({"file": "notlar.pdf", "page": 2})


def test_valid_json_on_first_try():
    result = generate_structured(FakeLLM([VALID]), SourceRef, "görev", "girdi")
    assert result.value.page == 2
    assert len(result.calls) == 1


def test_code_fenced_json_is_accepted():
    result = generate_structured(FakeLLM([f"```json\n{VALID}\n```"]), SourceRef, "g", "g")
    assert result.value.file == "notlar.pdf"


def test_invalid_output_is_retried_with_error_feedback():
    fake = FakeLLM(['{"file": "notlar.pdf", "page": 0}', VALID])
    result = generate_structured(fake, SourceRef, "görev", "girdi")
    assert len(result.calls) == 2
    assert result.total_tokens == 30
    assert "kurallara uymuyor" in fake.received[1][-1]["content"]


def test_extra_check_failure_triggers_retry():
    other = json.dumps({"file": "notlar.pdf", "page": 9})
    fake = FakeLLM([other, VALID])
    result = generate_structured(
        fake,
        SourceRef,
        "g",
        "g",
        extra_check=lambda s: None if s.page == 2 else "sayfa 9 bağlamda yok",
    )
    assert result.value.page == 2
    assert "sayfa 9 bağlamda yok" in fake.received[1][-1]["content"]


def test_gives_up_after_max_attempts():
    fake = FakeLLM(["bu json değil"] * 2)
    with pytest.raises(StructuredOutputError, match="2 denemede"):
        generate_structured(fake, SourceRef, "g", "g", max_attempts=2)
