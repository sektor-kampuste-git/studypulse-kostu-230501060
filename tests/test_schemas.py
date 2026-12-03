"""Şema doğrulayıcılarının testleri. Ağ bağlantısı gerektirmez."""

import pytest
from pydantic import ValidationError

from studypulse.schemas import Quiz, QuizQuestion, SourceRef, Summary

SRC = {"file": "hafta3.pdf", "page": 4}


def make_question(options, correct_index=0):
    return {
        "question": "Bulut bilişimde IaaS neyi ifade eder?",
        "options": options,
        "correct_index": correct_index,
        "explanation": "IaaS altyapıyı hizmet olarak sunar.",
        "source": SRC,
    }


BALANCED = ["Altyapı hizmeti", "Yazılım hizmeti", "Platform hizmeti", "Veri hizmeti"]


def test_question_with_duplicate_options_is_rejected():
    with pytest.raises(ValidationError, match="aynı şık"):
        QuizQuestion.model_validate(make_question(["A", "B", "a", "C"]))


def test_question_needs_exactly_four_options():
    with pytest.raises(ValidationError):
        QuizQuestion.model_validate(make_question(["A", "B", "C"]))


def test_correct_index_must_be_in_range():
    with pytest.raises(ValidationError):
        QuizQuestion.model_validate(make_question(BALANCED, correct_index=4))


def test_quiz_rejects_longest_answer_pattern():
    long_first = ["Altyapının hizmet olarak sunulması modeli", "Yazılım", "Platform", "Veri"]
    questions = [make_question(long_first, 0) for _ in range(3)]
    with pytest.raises(ValidationError, match="en uzun"):
        Quiz.model_validate({"topic": "Bulut", "questions": questions})


def test_balanced_quiz_is_accepted():
    questions = [make_question(BALANCED, i % 4) for i in range(4)]
    quiz = Quiz.model_validate({"topic": "Bulut", "questions": questions})
    assert len(quiz.questions) == 4


def test_mostly_uncited_summary_is_rejected_but_some_enrichment_is_allowed():
    from studypulse.features.grounding import check_grounding

    cited = [SourceRef(**SRC)]
    allowed = {("hafta3.pdf", 4)}
    assert check_grounding([cited, cited, []], allowed) is None  # 2/3 belgeden: kabul
    assert "en az %60" in check_grounding([cited, [], []], allowed)  # 1/3: red
    assert "olmayan sayfa" in check_grounding([[SourceRef(file="x.pdf", page=9)]], allowed)



def test_summary_is_markdown_without_html_and_needs_a_source():
    body = "Özet metni. " * 30
    Summary.model_validate({"title": "T", "body": body, "sources": [SRC]})
    with pytest.raises(ValidationError, match="HTML"):
        Summary.model_validate({"title": "T", "body": body + "<script>x</script>", "sources": [SRC]})
    with pytest.raises(ValidationError):
        Summary.model_validate({"title": "T", "body": body, "sources": []})
