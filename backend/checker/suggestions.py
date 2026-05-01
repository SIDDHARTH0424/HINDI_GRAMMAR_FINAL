from __future__ import annotations

import uuid
from typing import Any, Dict, List, Optional, Sequence

from checker.rules import collect_stats, run_rule_checks
from checker.spell import find_spelling_errors
from checker.tokenizer import normalize_text, tokenize_text
from checker.gemini import get_gemini_errors


RULE_PRIORITY = {
    "grammar": 3,
    "spelling": 2,
    "style": 1,
}


def _error_priority(error: Dict[str, Any]) -> int:
    return RULE_PRIORITY.get(str(error.get("type", "")), 0)


def _normalize_error(error: Dict[str, Any]) -> Dict[str, Any]:
    start = int(error.get("start", 0))
    end = int(error.get("end", start))
    original = str(error.get("original", ""))
    normalized = {
        "id": str(uuid.uuid4()),
        "type": str(error.get("type", "grammar")),
        "severity": str(error.get("severity", "warning")),
        "start": max(0, start),
        "end": max(start, end),
        "original": original,
        "message": str(error.get("message", "")),
        "suggestions": [str(item) for item in error.get("suggestions", []) if item is not None],
        "rule_id": str(error.get("rule_id", "UNKNOWN")),
    }
    return normalized


def _overlaps(left: Dict[str, Any], right: Dict[str, Any]) -> bool:
    return not (int(left["end"]) <= int(right["start"]) or int(right["end"]) <= int(left["start"]))


def deduplicate_errors(errors: Sequence[Dict[str, Any]]) -> List[Dict[str, Any]]:
    normalized_errors = [_normalize_error(error) for error in errors]
    normalized_errors.sort(
        key=lambda item: (
            int(item["start"]),
            -_error_priority(item),
            -(int(item["end"]) - int(item["start"])),
        )
    )

    selected: List[Dict[str, Any]] = []
    for candidate in normalized_errors:
        replacement_index: Optional[int] = None
        should_skip = False

        for index, existing in enumerate(selected):
            if not _overlaps(candidate, existing):
                continue
            if _error_priority(candidate) > _error_priority(existing):
                replacement_index = index
                break
            should_skip = True
            break

        if should_skip:
            continue
        if replacement_index is not None:
            selected[replacement_index] = candidate
            continue
        selected.append(candidate)

    return sorted(selected, key=lambda item: (int(item["start"]), int(item["end"])))


def calculate_score(total_errors: int) -> int:
    return max(0, 100 - (total_errors * 5))


def build_check_response(
    text: str,
    dictionary: Dict[str, int],
    stanza_pipeline: Optional[Any],
    rules_metadata: Optional[Sequence[Dict[str, Any]]] = None,
    rules_only_mode: bool = False,
) -> Dict[str, Any]:
    normalized_text = normalize_text(text)
    tokens = tokenize_text(normalized_text)
    rule_errors = run_rule_checks(
        text=normalized_text,
        tokens=tokens,
        stanza_pipeline=stanza_pipeline,
        rules_only_mode=rules_only_mode,
    )
    spelling_errors = find_spelling_errors(tokens=tokens, dictionary=dictionary)
    gemini_errors = get_gemini_errors(normalized_text)
    final_errors = deduplicate_errors([*rule_errors, *spelling_errors, *gemini_errors])

    stats = collect_stats(normalized_text, tokens)
    stats["total_errors"] = len(final_errors)
    stats["score"] = calculate_score(len(final_errors))
    if rules_metadata is not None:
        stats["rules_loaded"] = len(rules_metadata)
    stats["rules_only_mode"] = int(bool(rules_only_mode))

    return {
        "text": normalized_text,
        "errors": final_errors,
        "stats": stats,
    }


def apply_suggestion_to_text(
    text: str,
    error_id: str,
    suggestion: str,
    errors: Sequence[Dict[str, Any]],
) -> str:
    for error in errors:
        if str(error.get("id")) != error_id:
            continue

        start = int(error.get("start", 0))
        end = int(error.get("end", start))
        if start < 0 or end < start or end > len(text):
            break

        original = str(error.get("original", ""))
        if suggestion == "":
            left = text[:start]
            right = text[end:]
            merged = f"{left}{right}"
            return " ".join(merged.split())

        replacement = suggestion
        if " " in suggestion and original and text[start:end] != original:
            replacement = suggestion

        return text[:start] + replacement + text[end:]

    return text


def apply_all_suggestions_to_text(
    text: str,
    errors: Sequence[Dict[str, Any]],
) -> str:
    sorted_errors = sorted(errors, key=lambda e: int(e.get("start", 0)), reverse=True)
    fixed_text = text
    for error in sorted_errors:
        start = int(error.get("start", 0))
        end = int(error.get("end", start))
        if start < 0 or end < start or end > len(fixed_text):
            continue

        suggestions = error.get("suggestions", [])
        if not suggestions:
            continue

        suggestion = suggestions[0]
        if suggestion == "":
            left = fixed_text[:start]
            right = fixed_text[end:]
            # We don't join/split here to preserve indices for remaining replacements.
            fixed_text = left + right
        else:
            fixed_text = fixed_text[:start] + suggestion + fixed_text[end:]

    return " ".join(fixed_text.split())
