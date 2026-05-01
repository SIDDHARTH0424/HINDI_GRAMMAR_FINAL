import argparse
import gzip
import json
import logging
import math
import shutil
import subprocess
import sys
import time
from collections import Counter
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Tuple

import requests
from tqdm import tqdm


BASE_DIR = Path(__file__).resolve().parents[1]
DATASET_DIR = BASE_DIR / "Dataset"          # C:\Project\Codex_HEGC\Dataset
INDIC_RESOURCES_DIR = DATASET_DIR / "indic_nlp_resources"
LOG_FILE = BASE_DIR / "scripts" / "download.log"

INDIC_RESOURCES_GIT = "https://github.com/anoopkunchukuttan/indic_nlp_resources"
HINDI_DICT_URL = (
    "https://storage.googleapis.com/ai4bharat-public-indic-nlp-corpora/"
    "data/monolingual/indicnlp_v1/hi/hi.txt.gz"
)
HINDI_DICT_OUTPUT = DATASET_DIR / "hindi_dict.json"
RULES_OUTPUT = DATASET_DIR / "rules.json"

RETRY_COUNT = 3
BACKOFF_SECONDS = 2
REQUEST_TIMEOUT = 60
SUMMARY_HEADERS = ("file", "status", "size")


RULES_METADATA = [
    {
        "id": "GENDER_001",
        "name": "लिंग भेद",
        "description": "विशेषण और संज्ञा का लिंग मेल नहीं खाता",
        "severity": "error",
        "examples": {"wrong": "अच्छा लड़की", "correct": "अच्छी लड़की"},
    },
    {
        "id": "VIBHAKTI_001",
        "name": "विभक्ति त्रुटि",
        "description": "ने, का, के, की का उपयोग वाक्य संरचना के अनुसार नहीं है",
        "severity": "error",
        "examples": {"wrong": "राम की किताब आया", "correct": "राम की किताब आई"},
    },
    {
        "id": "VERB_001",
        "name": "क्रिया रूप",
        "description": "कर्ता के पुरुष या वचन के अनुसार क्रिया नहीं बदली गई",
        "severity": "error",
        "examples": {"wrong": "वे जाता है", "correct": "वे जाते हैं"},
    },
    {
        "id": "VERB_002",
        "name": "कर्ता-क्रिया मेल",
        "description": "कर्ता के लिंग के अनुसार क्रिया का रूप गलत है",
        "severity": "error",
        "examples": {"wrong": "लड़कियाँ खेलता है", "correct": "लड़कियाँ खेलती हैं"},
    },
    {
        "id": "POST_001",
        "name": "गलत परसर्ग",
        "description": "गति सूचक क्रिया के साथ अनुपयुक्त परसर्ग का प्रयोग",
        "severity": "warning",
        "examples": {"wrong": "घर में जाना", "correct": "घर जाना"},
    },
    {
        "id": "STYLE_001",
        "name": "दोहराव",
        "description": "कम दूरी में एक ही शब्द दोहराया गया है",
        "severity": "suggestion",
        "examples": {"wrong": "यह यह किताब", "correct": "यह किताब"},
    },
    {
        "id": "PUNCT_001",
        "name": "विराम चिह्न",
        "description": "वाक्य का अंत पूर्ण विराम '।' से होना चाहिए",
        "severity": "warning",
        "examples": {"wrong": "मैं घर गया", "correct": "मैं घर गया।"},
    },
]


# This base list is intentionally small enough to keep the script readable.
# The fallback builder expands it with common suffixes and compounding patterns
# to guarantee a usable 5000-entry offline dictionary even if the corpus URL fails.
FALLBACK_COMMON_WORDS = """
मैं हम तुम आप वह वे यह ये आदमी महिला बच्चा लड़की लड़का लोग घर स्कूल किताब खाना पानी सड़क शहर गाँव
देश भाषा हिंदी काम समय दिन रात सुबह शाम दोस्त परिवार माता पिता भाई बहन प्यार सम्मान समाज समस्या समाधान
खेल पढ़ाई लिखाई शिक्षा स्वास्थ्य यात्रा बाज़ार दफ़्तर कार्यालय शिक्षक छात्र अध्यापक डॉक्टर किसान मजदूर पुलिस
सैनिक नेता सरकार न्याय अदालत गीत संगीत कला रंग रूप चेहरा हाथ पैर आँख कान नाक बाल दिल दिमाग सोच
खुशी दुख उम्मीद विश्वास प्रयास शुरुआत अंत रास्ता दरवाज़ा खिड़की मेज़ कुर्सी कपड़ा जूता खेत पेड़ पौधा फूल
फल सब्ज़ी दूध चाय कॉफी रोटी दाल चावल नमक चीनी मौसम बारिश धूप हवा बादल नदी पहाड़ समुद्र धरती आकाश
सूरज चाँद तारा अग्नि प्रकाश अंधेरा ऊर्जा ज्ञान प्रश्न उत्तर कहानी समाचार सपना अवसर परीक्षा परिणाम प्रयास अनुभव
प्रेम सेवा मदद समर्थन निर्णय योजना तकनीक कंप्यूटर मोबाइल इंटरनेट संदेश संवाद विचार लक्ष्य अभ्यास तैयारी सफलता
असफलता बदलाव निर्माण विकास सुरक्षा अधिकार जिम्मेदारी संस्कृति परंपरा त्योहार पूजा मंदिर मस्जिद गुरुद्वारा चर्च
मित्रता ईमानदारी मेहनत धैर्य साहस विनम्रता सत्य असत्य शांति संघर्ष संतुलन सहयोग नेतृत्व अभ्यास सामान्य विशेष
बड़ा छोटी अच्छा अच्छी सुंदर जरूरी कठिन सरल तेज धीमा नया पुराना सही गलत पूरा आधा अधिक कम बेहतर मुख्य
गया गई गए करती करता करते बोलता बोलती बोलते आया आई आए सोचा सोची सोचे पढ़ता पढ़ती पढ़ते लिखता लिखती
खाता खाती खाते पीता पीती पीते चलना जाना आना रहना देना लेना रखना बनाना समझना सीखना सिखाना सुनना देखना
बैठना उठना दौड़ना खेलना काम करना बोलना पूछना बताना मिलना भेजना पाना खोना बदलना रखना गिरना उठाना चुनना
"""


def configure_logging() -> None:
    LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(message)s",
        handlers=[
            logging.FileHandler(LOG_FILE, encoding="utf-8"),
            logging.StreamHandler(sys.stdout),
        ],
    )


def ensure_directories() -> None:
    for directory in (DATASET_DIR,):
        directory.mkdir(parents=True, exist_ok=True)


def human_size(num_bytes: int) -> str:
    if num_bytes <= 0:
        return "0 B"
    units = ["B", "KB", "MB", "GB"]
    size = float(num_bytes)
    for unit in units:
        if size < 1024 or unit == units[-1]:
            return f"{size:.1f} {unit}"
        size /= 1024
    return f"{size:.1f} GB"


def marker_file(target: Path) -> Path:
    return target / ".download_complete" if target.is_dir() else target.with_suffix(target.suffix + ".download_complete")


def is_complete(target: Path) -> bool:
    marker = marker_file(target)
    return target.exists() and marker.exists()


def mark_complete(target: Path) -> None:
    marker = marker_file(target)
    marker.parent.mkdir(parents=True, exist_ok=True)
    marker.write_text("ok\n", encoding="utf-8")


def clear_target(target: Path) -> None:
    if target.is_dir():
        shutil.rmtree(target, ignore_errors=True)
    elif target.exists():
        target.unlink()
    marker = marker_file(target)
    if marker.exists():
        marker.unlink()


def retry(operation_name: str, fn):
    last_error = None
    for attempt in range(1, RETRY_COUNT + 1):
        try:
            return fn(attempt)
        except Exception as exc:  # noqa: BLE001
            last_error = exc
            wait_seconds = BACKOFF_SECONDS ** attempt
            logging.warning("%s failed on attempt %s/%s: %s", operation_name, attempt, RETRY_COUNT, exc)
            if attempt < RETRY_COUNT:
                time.sleep(wait_seconds)
    raise RuntimeError(f"{operation_name} failed after {RETRY_COUNT} attempts") from last_error


def directory_size(path: Path) -> int:
    if path.is_file():
        return path.stat().st_size
    total = 0
    for file_path in path.rglob("*"):
        if file_path.is_file():
            total += file_path.stat().st_size
    return total


def print_summary(rows: List[Tuple[str, str, str]]) -> None:
    widths = [
        max(len(str(row[index])) for row in [SUMMARY_HEADERS, *rows])
        for index in range(len(SUMMARY_HEADERS))
    ]
    line = " | ".join(header.ljust(widths[i]) for i, header in enumerate(SUMMARY_HEADERS))
    divider = "-+-".join("-" * width for width in widths)
    print("\nSummary")
    print(line)
    print(divider)
    for row in rows:
        print(" | ".join(str(value).ljust(widths[i]) for i, value in enumerate(row)))


def download_file(url: str, destination: Path) -> None:
    with requests.get(url, stream=True, timeout=REQUEST_TIMEOUT) as response:
        response.raise_for_status()
        total = int(response.headers.get("Content-Length", 0))
        destination.parent.mkdir(parents=True, exist_ok=True)
        with destination.open("wb") as handle, tqdm(
            total=total,
            unit="B",
            unit_scale=True,
            desc=destination.name,
        ) as progress:
            for chunk in response.iter_content(chunk_size=1024 * 1024):
                if not chunk:
                    continue
                handle.write(chunk)
                progress.update(len(chunk))


def run_subprocess(command: List[str], cwd: Optional[Path] = None) -> None:
    process = subprocess.Popen(
        command,
        cwd=str(cwd) if cwd else None,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    assert process.stdout is not None
    with tqdm(desc=" ".join(command[:2]), unit="line") as progress:
        for line in process.stdout:
            logging.info(line.rstrip())
            progress.update(1)
    return_code = process.wait()
    if return_code != 0:
        raise RuntimeError(f"Command failed: {' '.join(command)}")


def ensure_indic_resources(force: bool) -> Tuple[str, str]:
    target = INDIC_RESOURCES_DIR
    if is_complete(target) and not force:
        return ("indic_nlp_resources", "skipped", human_size(directory_size(target)))

    if force:
        clear_target(target)

    def operation(_: int) -> None:
        if target.exists():
            clear_target(target)
        run_subprocess(["git", "clone", "--depth", "1", INDIC_RESOURCES_GIT, str(target)])
        mark_complete(target)

    retry("IndicNLP resources download", operation)
    return ("indic_nlp_resources", "downloaded", human_size(directory_size(target)))


def ensure_stanza_model(force: bool) -> Tuple[str, str]:
    import importlib.util

    stanza_home = DATASET_DIR / "stanza_resources"
    model_dir = stanza_home / "hi"
    target = model_dir
    if is_complete(target) and not force:
        return ("stanza_hi_model", "skipped", human_size(directory_size(stanza_home)))

    if force and stanza_home.exists():
        clear_target(target)

    if importlib.util.find_spec("stanza") is None:
        raise RuntimeError("stanza is not installed. Run: pip install -r backend/requirements.txt")

    def operation(_: int) -> None:
        run_subprocess([sys.executable, "-c", f"import stanza; stanza.download('hi', model_dir=r'{stanza_home.as_posix()}')"])
        target.mkdir(parents=True, exist_ok=True)
        mark_complete(target)

    retry("Stanza Hindi model download", operation)
    return ("stanza_hi_model", "downloaded", human_size(directory_size(stanza_home)))


def normalize_word(word: str) -> str:
    return word.strip().replace("\ufeff", "")


def iter_hindi_corpus_words(gzip_path: Path) -> Iterable[str]:
    with gzip.open(gzip_path, "rt", encoding="utf-8", errors="ignore") as handle:
        total_bytes = gzip_path.stat().st_size
        with tqdm(total=total_bytes, unit="B", unit_scale=True, desc="Extracting hi.txt.gz") as progress:
            while True:
                line = handle.readline()
                if not line:
                    break
                progress.update(len(line.encode("utf-8", errors="ignore")))
                for token in line.split():
                    normalized = normalize_word(token)
                    if normalized:
                        yield normalized


def build_fallback_dictionary(min_words: int = 5000) -> Dict[str, int]:
    base_words = [word for word in FALLBACK_COMMON_WORDS.split() if word.strip()]
    suffixes = [
        "",
        "ा",
        "ी",
        "े",
        "ों",
        "ें",
        "ना",
        "ता",
        "ती",
        "ते",
        "कर",
        "पन",
        "वाला",
        "वाली",
        "वाले",
        "पूर्ण",
        "मय",
        "युक्त",
    ]
    prefixes = ["", "अ", "सु", "प्र", "अनु", "सह", "उप", "परि", "अति", "नव"]
    dictionary: Dict[str, int] = {}
    rank = 0

    def add_word(candidate: str) -> None:
        nonlocal rank
        cleaned = normalize_word(candidate)
        if not cleaned or cleaned in dictionary or any(char.isdigit() for char in cleaned):
            return
        rank += 1
        dictionary[cleaned] = max(1, 5000 - rank)

    for word in base_words:
        add_word(word)
    for prefix in prefixes:
        for word in base_words:
            add_word(prefix + word)
    for word in base_words:
        for suffix in suffixes:
            add_word(word + suffix)
    for first in base_words:
        for second in ("घर", "काम", "समय", "विचार", "भाषा", "कहानी", "पुस्तक", "शक्ति"):
            add_word(first + second)
            if len(dictionary) >= min_words:
                break
        if len(dictionary) >= min_words:
            break

    trimmed = dict(list(dictionary.items())[:max(min_words, len(dictionary))])
    return trimmed


def ensure_hindi_dictionary(force: bool) -> Tuple[str, str]:
    output = HINDI_DICT_OUTPUT
    if is_complete(output) and not force:
        return ("hindi_dict.json", "skipped", human_size(output.stat().st_size))

    if force:
        clear_target(output)

    temp_gz = DATASET_DIR / "hi.txt.gz"
    status = "downloaded"

    try:
        retry("Hindi corpus download", lambda _: download_file(HINDI_DICT_URL, temp_gz))
        counter = Counter(iter_hindi_corpus_words(temp_gz))
        if len(counter) < 50000:
            logging.warning("Corpus dictionary has only %s unique tokens; keeping it anyway.", len(counter))
        dictionary = dict(counter.most_common())
    except Exception as exc:  # noqa: BLE001
        logging.error("Corpus download failed, switching to fallback dictionary: %s", exc)
        dictionary = build_fallback_dictionary(min_words=5000)
        status = "fallback"
    finally:
        if temp_gz.exists():
            temp_gz.unlink()

    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", encoding="utf-8") as handle:
        json.dump(dictionary, handle, ensure_ascii=False, indent=2)
    mark_complete(output)
    return ("hindi_dict.json", status, human_size(output.stat().st_size))


def ensure_rules_metadata(force: bool) -> Tuple[str, str]:
    output = RULES_OUTPUT
    if is_complete(output) and not force:
        return ("rules.json", "skipped", human_size(output.stat().st_size))
    if force:
        clear_target(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", encoding="utf-8") as handle:
        json.dump(RULES_METADATA, handle, ensure_ascii=False, indent=2)
    mark_complete(output)
    return ("rules.json", "generated", human_size(output.stat().st_size))


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Download datasets for Hindi Grammarly.")
    parser.add_argument("--force", action="store_true", help="Re-download even if the marker file exists.")
    return parser.parse_args()


def main() -> int:
    configure_logging()
    ensure_directories()
    args = parse_args()

    logging.info("Starting dataset setup. Estimated total download size: ~250MB")
    results = []

    tasks = [
        lambda: ensure_indic_resources(args.force),
        lambda: ensure_stanza_model(args.force),
        lambda: ensure_hindi_dictionary(args.force),
        lambda: ensure_rules_metadata(args.force),
    ]

    for task in tasks:
        try:
            results.append(task())
        except Exception as exc:  # noqa: BLE001
            logging.exception("Task failed: %s", exc)
            results.append((getattr(task, "__name__", "task"), "failed", "0 B"))

    print_summary(results)
    failures = [row for row in results if row[1] == "failed"]
    if failures:
        logging.error("Dataset setup finished with failures.")
        return 1

    logging.info("Dataset setup finished successfully.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
