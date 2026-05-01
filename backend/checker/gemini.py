"""
gemini.py – Gemini Flash integration for Hindi grammar checker.

Design principles
─────────────────
1. Rate-limiting   : A module-level timestamp ensures at least MIN_CALL_GAP
                     seconds between consecutive API calls (prevents 429).
2. Exponential back-off : On 429 / 503 / network errors the caller waits
                     2^attempt seconds before retrying (max MAX_RETRIES).
3. Reduced scope   : Gemini is only asked about STYLE and COMPLEX errors.
                     Gender, number, vibhakti and spelling are handled by
                     the deterministic rules engine – no need to waste quota.
4. Single batched call : The whole paragraph goes in one request, not one
                     request per sentence.
5. Graceful degradation: Any failure returns [] so the rules engine result
                     is still shown to the user.
"""

from __future__ import annotations

import json
import logging
import os
import re
import time
import uuid
from typing import Any, Dict, List, Optional

import requests

LOGGER = logging.getLogger("hindi-grammarly")

# ── Configuration ─────────────────────────────────────────────────────────────
GEMINI_API_URL = (
    "https://generativelanguage.googleapis.com/v1beta/"
    "models/gemini-2.0-flash:generateContent"
)
MAX_RETRIES = 4          # total attempts (1 original + 3 retries)
BASE_TIMEOUT = 30        # seconds – per request
MIN_CALL_GAP = 1.5       # seconds – minimum gap between successive calls
MAX_TEXT_LENGTH = 2000   # chars – silently skip Gemini for very long texts

# ── Module-level rate limiter ──────────────────────────────────────────────────
_last_call_time: float = 0.0        # epoch seconds of the last API call


def _wait_for_rate_limit() -> None:
    """Block if needed to maintain MIN_CALL_GAP between API calls."""
    global _last_call_time
    elapsed = time.monotonic() - _last_call_time
    if elapsed < MIN_CALL_GAP:
        time.sleep(MIN_CALL_GAP - elapsed)
    _last_call_time = time.monotonic()


# ── Prompt ─────────────────────────────────────────────────────────────────────
def _build_prompt(text: str) -> str:
    """
    Ask Gemini ONLY for style / complex structural issues.
    Gender, vibhakti, conjugation and spelling are already handled by the
    deterministic rules engine – duplicating those wastes tokens and quota.
    """
    return f"""You are a Hindi language expert focused only on STYLE and COMPLEX STRUCTURAL errors.

Rules you MUST follow:
1. Do NOT flag gender agreement (पुल्लिंग/स्त्रीलिंग) – already checked separately.
2. Do NOT flag vibhakti / case-markers (ने, को, से, में, पर) – already checked.
3. Do NOT flag verb conjugation / singular-plural agreement – already checked.
4. Do NOT flag spelling errors – already checked.
5. Only flag: word-order problems, redundant/missing words, unnatural phrasing,
   wrong idiom usage, or complex stylistic issues.

Return ONLY a JSON array. No markdown, no explanation outside the array.
If no style/structural issues exist, return: []

Each item in the array must have exactly these keys:
  "original"   – exact substring from the input text (must match character for character)
  "suggestion" – the corrected replacement
  "message"    – one-line explanation in Hindi

Text to analyze:
{text}
"""


# ── Response parser ────────────────────────────────────────────────────────────
_CODE_FENCE = re.compile(r"^```(?:json)?\s*|\s*```$", re.MULTILINE)


def _parse_response(raw: str) -> List[Dict[str, Any]]:
    cleaned = _CODE_FENCE.sub("", raw).strip()
    if not cleaned:
        return []
    try:
        parsed = json.loads(cleaned)
    except json.JSONDecodeError as exc:
        LOGGER.warning("Gemini JSON parse error: %s | raw=%r", exc, cleaned[:200])
        return []
    if not isinstance(parsed, list):
        LOGGER.warning("Gemini returned non-list JSON – ignoring")
        return []
    return parsed


def _normalize_errors(
    raw_errors: List[Dict[str, Any]],
    source_text: str,
) -> List[Dict[str, Any]]:
    """Map Gemini errors back to character offsets in source_text."""
    result: List[Dict[str, Any]] = []
    for item in raw_errors:
        original: str = item.get("original", "").strip()
        suggestion: str = item.get("suggestion", "").strip()
        if not original or original not in source_text:
            continue
        start = source_text.find(original)
        end = start + len(original)
        result.append(
            {
                "id": str(uuid.uuid4()),
                "type": "style",
                "severity": "suggestion",
                "start": start,
                "end": end,
                "original": original,
                "message": item.get("message", f"सुझाव: {suggestion}"),
                "suggestions": [suggestion] if suggestion else [],
                "rule_id": "GEMINI_001",
            }
        )
    return result


# ── Public API ─────────────────────────────────────────────────────────────────
def get_gemini_errors(text: str) -> List[Dict[str, Any]]:
    """
    Call Gemini for style/complex errors.  Returns [] on any failure so the
    rules-engine result is always shown even when Gemini is unavailable.
    """
    api_key: Optional[str] = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        LOGGER.debug("GEMINI_API_KEY not set – skipping AI checks")
        return []

    # Skip very long texts to conserve quota
    if len(text) > MAX_TEXT_LENGTH:
        LOGGER.info(
            "Text too long (%d chars > %d) – skipping Gemini", len(text), MAX_TEXT_LENGTH
        )
        return []

    prompt = _build_prompt(text)
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "temperature": 0.1,   # low temperature = more deterministic output
            "maxOutputTokens": 512,
        },
    }
    headers = {
        "Content-Type": "application/json",
        "X-goog-api-key": api_key,
    }

    for attempt in range(MAX_RETRIES):
        # ── Rate limit: ensure minimum gap between calls ───────────────────
        _wait_for_rate_limit()

        try:
            response = requests.post(
                GEMINI_API_URL,
                headers=headers,
                json=payload,
                timeout=BASE_TIMEOUT,
            )

            # ── Handle rate-limit / server errors with back-off ───────────
            if response.status_code in (429, 503):
                wait_secs = 2 ** attempt          # 1 s, 2 s, 4 s, 8 s
                LOGGER.debug(
                    "Gemini returned %d on attempt %d/%d – retrying in %.0f s",
                    response.status_code,
                    attempt + 1,
                    MAX_RETRIES,
                    wait_secs,
                )
                time.sleep(wait_secs)
                continue

            response.raise_for_status()
            data: Dict[str, Any] = response.json()

            # ── Extract text from response ─────────────────────────────────
            candidates = data.get("candidates", [])
            if not candidates:
                LOGGER.warning("Gemini returned no candidates")
                return []

            parts = candidates[0].get("content", {}).get("parts", [])
            if not parts:
                return []
            raw_text: str = parts[0].get("text", "")

            raw_errors = _parse_response(raw_text)
            return _normalize_errors(raw_errors, text)

        except requests.exceptions.Timeout:
            wait_secs = 2 ** attempt
            LOGGER.debug(
                "Gemini request timed out (attempt %d/%d) – retrying in %.0f s",
                attempt + 1,
                MAX_RETRIES,
                wait_secs,
            )
            time.sleep(wait_secs)

        except requests.exceptions.RequestException as exc:
            wait_secs = 2 ** attempt
            LOGGER.debug(
                "Gemini network error (attempt %d/%d): %s – retrying in %.0f s",
                attempt + 1,
                MAX_RETRIES,
                exc,
                wait_secs,
            )
            time.sleep(wait_secs)

        except Exception as exc:  # noqa: BLE001
            LOGGER.error("Unexpected Gemini error: %s", exc)
            return []

    LOGGER.error("Gemini failed after %d attempts – returning empty result", MAX_RETRIES)
    return []
