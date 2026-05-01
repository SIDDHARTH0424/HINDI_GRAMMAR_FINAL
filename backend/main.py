from __future__ import annotations

import hashlib
import json
import logging
import os
from pathlib import Path
from typing import Any, Dict, Optional

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from checker.suggestions import apply_suggestion_to_text, build_check_response, apply_all_suggestions_to_text
from checker.analysis import analyze_text  # NEW
load_dotenv()


BASE_DIR = Path(__file__).resolve().parent
DATASET_DIR = BASE_DIR.parent / "Dataset"  # C:\Project\Codex_HEGC\Dataset
RULES_PATH = DATASET_DIR / "rules.json"
DICT_PATH = DATASET_DIR / "hindi_dict.json"
DEFAULT_STANZA_DIR = DATASET_DIR / "stanza_resources"
MAX_CACHE_ITEMS = 64


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)
LOGGER = logging.getLogger("hindi-grammarly")


class CheckRequest(BaseModel):
    text: str = Field(default="", description="Hindi input text")


class FixRequest(BaseModel):
    text: str = Field(default="", description="Current editor text")
    error_id: str = Field(..., description="Error identifier returned by /check")
    suggestion: str = Field(..., description="Selected replacement text")


class AppState:
    def __init__(self) -> None:
        self.dictionary: Dict[str, int] = {}
        self.rules_metadata: list[dict[str, Any]] = []
        self.stanza_pipeline: Optional[Any] = None
        self.rules_only_mode = True
        self.check_cache: Dict[str, Dict[str, Any]] = {}

    def remember_check(self, text: str, response: Dict[str, Any]) -> None:
        digest = text_digest(text)
        self.check_cache[digest] = response
        if len(self.check_cache) > MAX_CACHE_ITEMS:
            oldest_key = next(iter(self.check_cache))
            self.check_cache.pop(oldest_key, None)

    def get_cached_check(self, text: str) -> Optional[Dict[str, Any]]:
        return self.check_cache.get(text_digest(text))


class HealthResponse(BaseModel):
    status: str
    stanza_loaded: bool
    rules_only_mode: bool
    dictionary_loaded: bool
    rule_count: int


def text_digest(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def load_json_file(path: Path, default: Any) -> Any:
    if not path.exists():
        LOGGER.warning("Missing file: %s", path)
        return default
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def load_dictionary() -> Dict[str, int]:
    payload = load_json_file(DICT_PATH, default={})
    if not isinstance(payload, dict):
        LOGGER.warning("Dictionary file is malformed: %s", DICT_PATH)
        return {}
    normalized: Dict[str, int] = {}
    for word, frequency in payload.items():
        if not isinstance(word, str):
            continue
        try:
            normalized[word] = int(frequency)
        except (TypeError, ValueError):
            normalized[word] = 1
    LOGGER.info("Loaded %s dictionary entries", len(normalized))
    return normalized


def load_rules_metadata() -> list[dict[str, Any]]:
    payload = load_json_file(RULES_PATH, default=[])
    if not isinstance(payload, list):
        LOGGER.warning("Rules metadata file is malformed: %s", RULES_PATH)
        return []
    LOGGER.info("Loaded %s rule definitions", len(payload))
    return payload


def try_load_stanza_pipeline() -> Optional[Any]:
    try:
        import stanza

        resources_dir = str(DEFAULT_STANZA_DIR)
        return stanza.Pipeline(
            lang="hi",
            processors="tokenize,pos,lemma",
            tokenize_pretokenized=False,
            use_gpu=False,
            dir=resources_dir,
            verbose=False,
        )
    except Exception as exc:  # noqa: BLE001
        LOGGER.warning("Falling back to rules-only mode because Stanza failed: %s", exc)
        return None


app = FastAPI(title="Hindi Grammarly API", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def startup_event() -> None:
    state = AppState()
    state.dictionary = load_dictionary()
    state.rules_metadata = load_rules_metadata()
    state.stanza_pipeline = try_load_stanza_pipeline()
    state.rules_only_mode = state.stanza_pipeline is None
    app.state.runtime = state
    LOGGER.info(
        "Startup complete | rules_only_mode=%s | dictionary_loaded=%s",
        state.rules_only_mode,
        bool(state.dictionary),
    )


def get_runtime() -> AppState:
    runtime = getattr(app.state, "runtime", None)
    if runtime is None:
        raise HTTPException(status_code=500, detail="सर्वर आरंभ नहीं हुआ")
    return runtime


@app.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    runtime = get_runtime()
    return HealthResponse(
        status="ok",
        stanza_loaded=runtime.stanza_pipeline is not None,
        rules_only_mode=runtime.rules_only_mode,
        dictionary_loaded=bool(runtime.dictionary),
        rule_count=len(runtime.rules_metadata),
    )


@app.post("/check")
def check_text(payload: CheckRequest) -> Dict[str, Any]:
    runtime = get_runtime()
    response = build_check_response(
        text=payload.text,
        dictionary=runtime.dictionary,
        stanza_pipeline=runtime.stanza_pipeline,
        rules_metadata=runtime.rules_metadata,
        rules_only_mode=runtime.rules_only_mode,
    )
    # NEW: Add analysis to response
    analysis = analyze_text(payload.text)
    response["analysis"] = analysis
    
    # Cache by BOTH original and normalized text so /fix always hits cache
    runtime.remember_check(payload.text, response)
    runtime.remember_check(response["text"], response)
    return response


# NEW: Separate endpoint for analysis only
@app.post("/analyze")
def analyze_text_endpoint(payload: CheckRequest) -> Dict[str, Any]:
    return analyze_text(payload.text)

@app.post("/fix")
def fix_text(payload: FixRequest) -> Dict[str, str]:
    runtime = get_runtime()
    cached_response = runtime.get_cached_check(payload.text)
    if not cached_response:
        cached_response = build_check_response(
            text=payload.text,
            dictionary=runtime.dictionary,
            stanza_pipeline=runtime.stanza_pipeline,
            rules_metadata=runtime.rules_metadata,
            rules_only_mode=runtime.rules_only_mode,
        )
        runtime.remember_check(payload.text, cached_response)

    errors = cached_response.get("errors", [])
    # Use normalized text (same text errors were computed on) for correct offsets
    source_text = cached_response.get("text", payload.text)
    fixed_text = apply_suggestion_to_text(
        text=source_text,
        error_id=payload.error_id,
        suggestion=payload.suggestion,
        errors=errors,
    )
    return {"fixed_text": fixed_text}


@app.post("/fix_all")
def fix_all_text(payload: CheckRequest) -> Dict[str, str]:
    runtime = get_runtime()
    cached_response = runtime.get_cached_check(payload.text)
    if not cached_response:
        cached_response = build_check_response(
            text=payload.text,
            dictionary=runtime.dictionary,
            stanza_pipeline=runtime.stanza_pipeline,
            rules_metadata=runtime.rules_metadata,
            rules_only_mode=runtime.rules_only_mode,
        )
        runtime.remember_check(payload.text, cached_response)

    errors = cached_response.get("errors", [])
    fixed_text = apply_all_suggestions_to_text(
        text=payload.text,
        errors=errors,
    )
    return {"fixed_text": fixed_text}
