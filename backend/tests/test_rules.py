from __future__ import annotations

import sys
from pathlib import Path


PROJECT_BACKEND = Path(__file__).resolve().parents[1]
if str(PROJECT_BACKEND) not in sys.path:
    sys.path.insert(0, str(PROJECT_BACKEND))

from checker.rules import run_rule_checks
from checker.suggestions import build_check_response
from checker.tokenizer import tokenize_text


def _rule_ids(text: str) -> list[str]:
    tokens = tokenize_text(text)
    errors = run_rule_checks(text=text, tokens=tokens, stanza_pipeline=None, rules_only_mode=True)
    return [str(error["rule_id"]) for error in errors]


def test_gender_rule_flags_wrong_phrase() -> None:
    assert "GENDER_001" in _rule_ids("अच्छा लड़की घर जाती है।")


def test_gender_rule_accepts_correct_phrase() -> None:
    assert "GENDER_001" not in _rule_ids("अच्छी लड़की घर जाती है।")


def test_vibhakti_rule_flags_wrong_possessive() -> None:
    assert "VIBHAKTI_001" in _rule_ids("राम के किताब मेज पर है।")


def test_vibhakti_rule_accepts_correct_possessive() -> None:
    assert "VIBHAKTI_001" not in _rule_ids("राम की किताब मेज पर है।")


def test_plural_verb_rule_flags_mismatch() -> None:
    assert "VERB_001" in _rule_ids("वे जाता है।")


def test_plural_verb_rule_accepts_correct_sentence() -> None:
    assert "VERB_001" not in _rule_ids("वे जाते हैं।")


def test_feminine_subject_rule_flags_mismatch() -> None:
    assert "VERB_002" in _rule_ids("लड़कियाँ खेलता है।")


def test_feminine_subject_rule_accepts_correct_sentence() -> None:
    assert "VERB_002" not in _rule_ids("लड़कियाँ खेलती हैं।")


def test_postposition_rule_flags_motion_phrase() -> None:
    assert "POST_001" in _rule_ids("मैं घर में जाना चाहता हूँ।")


def test_postposition_rule_accepts_non_motion_phrase() -> None:
    assert "POST_001" not in _rule_ids("मैं घर में रहता हूँ।")


def test_style_rule_flags_repeated_word() -> None:
    assert "STYLE_001" in _rule_ids("यह यह किताब नई है।")


def test_style_rule_accepts_clean_phrase() -> None:
    assert "STYLE_001" not in _rule_ids("यह किताब नई है।")


def test_punctuation_rule_flags_missing_danda() -> None:
    assert "PUNCT_001" in _rule_ids("मैं घर गया")


def test_punctuation_rule_accepts_danda() -> None:
    assert "PUNCT_001" not in _rule_ids("मैं घर गया।")


def test_response_contains_score_and_errors() -> None:
    response = build_check_response(
        text="वे जाता है",
        dictionary={"वे": 10, "जाते": 10, "हैं": 10},
        stanza_pipeline=None,
        rules_metadata=[],
        rules_only_mode=True,
    )
    assert response["stats"]["total_errors"] >= 1
    assert response["stats"]["score"] <= 100
