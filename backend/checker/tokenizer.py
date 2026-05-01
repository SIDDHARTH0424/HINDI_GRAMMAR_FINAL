from __future__ import annotations

import re
from typing import Any, Dict, List, Optional


TOKEN_PATTERN = re.compile(r"[\w\u0900-\u097F]+|[^\w\s\u0900-\u097F]", re.UNICODE)
MULTISPACE_PATTERN = re.compile(r"\s+")
ZERO_WIDTH_PATTERN = re.compile(r"[\u200b\u200c\u200d\ufeff]")


def _load_indic_normalizer() -> Optional[Any]:
    try:
        from indicnlp.normalize.indic_normalize import IndicNormalizerFactory

        factory = IndicNormalizerFactory()
        return factory.get_normalizer("hi")
    except Exception:  # noqa: BLE001
        return None


INDIC_NORMALIZER = _load_indic_normalizer()


def _basic_normalize(text: str) -> str:
    normalized = ZERO_WIDTH_PATTERN.sub("", text)
    normalized = normalized.replace("\r\n", "\n").replace("\r", "\n")
    normalized = normalized.replace(" .", ".").replace(" ।", "।")
    normalized = MULTISPACE_PATTERN.sub(" ", normalized)
    return normalized.strip()


def normalize_text(text: str) -> str:
    if not text:
        return ""

    normalized = text
    if INDIC_NORMALIZER is not None:
        try:
            normalized = INDIC_NORMALIZER.normalize(text)
        except Exception:  # noqa: BLE001
            normalized = text
    return _basic_normalize(normalized)


def tokenize_text(text: str) -> List[Dict[str, int | str]]:
    normalized_text = normalize_text(text)
    tokens: List[Dict[str, int | str]] = []

    for match in TOKEN_PATTERN.finditer(normalized_text):
        token = match.group(0)
        tokens.append(
            {
                "token": token,
                "start": match.start(),
                "end": match.end(),
            }
        )
    return tokens
