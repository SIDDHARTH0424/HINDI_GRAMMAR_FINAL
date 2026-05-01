from __future__ import annotations

import re
from typing import Dict, List, Sequence

try:
    import Levenshtein  # type: ignore
except Exception:  # noqa: BLE001
    Levenshtein = None

PUNCT = {'।', '.', ',', '?', '!', ';', ':', '"', "'"}

# ── Tuning constants ─────────────────────────────────────────────────────────
# Do not spell-check tokens shorter than this many Unicode characters.
MIN_TOKEN_LENGTH = 3
# Maximum Levenshtein distance for a suggestion to be shown.
MAX_SUGGESTION_DISTANCE = 2
# Dictionary entries with frequency below this threshold are treated as noise
# and are never returned as suggestions (filters out synthetically-generated
# garbage words that landed in the dictionary with freq=1).
MIN_CANDIDATE_FREQUENCY = 2


_STRIP_CHARS = chr(0x0964) + '.,?!;:\'"' + "\u2018\u2019\u201c\u201d"  # includes curly quotes

def clean_token(token: str) -> str:
    """Strip leading/trailing punctuation before dictionary lookup."""
    return token.strip(_STRIP_CHARS)


# ---------------------------------------------------------------------------
# Words that must NEVER be flagged as spelling errors regardless of whether
# they appear in the frequency dictionary.  Extend this list freely.
# ---------------------------------------------------------------------------
SPELL_WHITELIST: frozenset[str] = frozenset({
    # ── Proper nouns ────────────────────────────────────────────────────────
    "राम", "श्याम", "सीता", "गीता", "मोहन", "सोहन", "रमेश", "सुरेश",
    "दिल्ली", "मुंबई", "भारत", "कोलकाता", "चेन्नई", "बेंगलुरु", "पुणे",
    "जयपुर", "हैदराबाद", "अहमदाबाद", "लखनऊ", "कानपुर", "पटना", "भोपाल",
    # ── Personal names ───────────────────────────────────────────────────────
    "सीमा", "पूजा", "आशा", "रेखा", "सुनीता", "कविता", "अंजलि", "प्रिया",
    "विकास", "संजय", "राजेश", "महेश", "योगेश", "नरेश", "दिनेश", "सुमित",
    "अनिल", "सुनील", "अमित", "रोहित", "प्रकाश", "नवीन", "राजीव",

    # ── Pronouns ────────────────────────────────────────────────────────────
    "मैं", "हम", "तुम", "आप", "वह", "वे", "यह", "ये",
    "मुझे", "हमें", "तुम्हें", "उसे", "उन्हें", "उनका", "उनकी", "उनके",
    "मेरा", "मेरी", "मेरे", "हमारा", "हमारी", "हमारे",
    "तुम्हारा", "तुम्हारी", "तुम्हारे", "उसने", "उन्होंने",
    "उसका", "उसकी", "उसके", "इसका", "इसकी", "इसके",
    "जो", "जिसे", "जिसका", "जिसकी", "जिसके", "जिन्हें",
    "कोई", "कुछ", "सब", "सभी", "हर", "प्रत्येक", "अपना", "अपनी", "अपने",
    "खुद", "स्वयं",

    # ── Postpositions / case markers ────────────────────────────────────────
    "ने", "को", "से", "में", "पर", "तक", "के", "की", "का",
    "के लिए", "के साथ", "के बाद", "के पहले", "के नीचे", "के ऊपर",
    "द्वारा", "बिना", "साथ", "बारे",

    # ── Auxiliaries / copulas ───────────────────────────────────────────────
    "है", "हैं", "हूँ", "हो", "था", "थी", "थे",
    "होगा", "होगी", "होंगे", "हो गया", "हो गई",
    "रहा", "रही", "रहे", "रहा है", "रही है", "रहे हैं",

    # ── Verb infinitives ─────────────────────────────────────────────────────
    "करना", "होना", "जाना", "आना", "देना", "लेना", "खाना", "पीना",
    "सोना", "उठना", "बैठना", "देखना", "सुनना", "बोलना", "पढ़ना",
    "लिखना", "खेलना", "रोना", "हँसना", "चलना", "दौड़ना",
    "भागना", "उड़ना", "बनाना", "मिलना", "समझना", "सोचना",
    "भूलना", "पूछना", "बताना", "गाना", "नाचना", "छोड़ना",
    "पकड़ना", "ढूंढना", "खोना", "पाना", "लाना", "भेजना", "बुलाना",
    "जानना", "मानना", "चाहना", "रहना", "सीखना", "सिखाना",
    "मारना", "बचाना", "खरीदना", "बेचना", "कमाना", "खोना",
    "हारना", "जीतना", "खोलना", "बंद करना", "मिलाना",

    # ── Common verb forms – habitual (m/f/pl) ───────────────────────────────
    "जाता", "जाती", "जाते", "जाएगा", "जाएगी", "जाओ", "जा",
    "आता", "आती", "आते", "आना", "आ",
    "खाता", "खाती", "खाते",
    "पीता", "पीती", "पीते",
    "करता", "करती", "करते",
    "देता", "देती", "देते",
    "लेता", "लेती", "लेते",
    "खेलता", "खेलती", "खेलते",
    "पढ़ता", "पढ़ती", "पढ़ते",
    "बोलता", "बोलती", "बोलते",
    "सोता", "सोती", "सोते",
    "रोता", "रोती", "रोते",
    "हँसता", "हँसती", "हँसते",
    "देखता", "देखती", "देखते",
    "चलता", "चलती", "चलते",
    "रहता", "रहती", "रहते",
    "भागता", "भागती", "भागते",
    "दौड़ता", "दौड़ती", "दौड़ते",
    "उठता", "उठती", "उठते",
    "बैठता", "बैठती", "बैठते",
    "सोचता", "सोचती", "सोचते",
    "समझता", "समझती", "समझते",
    "जानता", "जानती", "जानते",
    "मानता", "मानती", "मानते",
    "सुनता", "सुनती", "सुनते",
    "भूलता", "भूलती", "भूलते",
    "चाहता", "चाहती", "चाहते", "चाहिए",
    "सकता", "सकती", "सकते",
    "गाता", "गाती", "गाते",
    "बनाता", "बनाती", "बनाते",
    "पाता", "पाती", "पाते",

    # ── Common verb forms – past ─────────────────────────────────────────────
    "गया", "गई", "गए", "आया", "आई", "आए",
    "किया", "किए", "दिया", "दी", "दिए",
    "लिया", "ली", "लिए",
    "रोया", "रोई", "खेली",
    "खाया", "पिया", "मारा", "बुलाया", "खरीदे",
    "कहा", "कही", "कहे",
    "बनाया", "बनाई", "बनाए",
    "देखा", "देखी", "देखे",
    "सुना", "सुनी", "सुने",
    "पढ़ा", "पढ़ी", "पढ़े",
    "लिखा", "लिखी", "लिखे",
    "चला", "चली", "चले",
    "बोला", "बोली", "बोले",
    "सोया", "सोई", "सोए",
    "रहा", "रही", "रहे",
    "मिला", "मिली", "मिले",
    "बना", "बनी", "बने",
    "लगा", "लगी", "लगे",
    "रखा", "रखी", "रखे",
    "भागा", "भागी", "भागे",
    "उठा", "उठी", "उठे",
    "बैठा", "बैठी", "बैठे",
    "जागा", "जागी", "जागे",
    "छोड़ा", "छोड़ी", "छोड़े",
    "खोजा", "खरीदा", "बेचा",
    "माना", "मानी", "माने",
    "पूछा", "पूछी", "पूछे",
    "हँसा", "हँसी", "हँसे",
    "भूला", "भूली", "भूले",
    "पाया", "पाई", "पाए",
    "बताया", "बताई", "बताए",
    "हुआ", "हुई", "हुए", "हुईं", "हुए",
    "मारी", "मारे",
    "खोया", "खोई", "खोए",
    "जीता", "जीती", "जीते",
    "हारा", "हारी", "हारे",

    # ── Common adjectives ───────────────────────────────────────────────────
    "अच्छा", "अच्छी", "अच्छे",
    "बड़ा", "बड़ी", "बड़े",
    "छोटा", "छोटी", "छोटे",
    "नया", "नई", "नए",
    "पुराना", "पुरानी", "पुराने",
    "सुंदर", "खुश",
    "लंबा", "लंबी", "लंबे",
    "गोल", "चौड़ा", "पतला", "मोटा", "मोटी", "मोटे",
    "काला", "काली", "काले",
    "सफेद", "लाल", "पीला", "हरा", "नीला",
    "ऊँचा", "ऊँची", "ऊँचे", "नीचा", "गहरा",
    "हल्का", "भारी", "तेज", "धीमा",
    "मीठा", "कड़वा", "खट्टा", "नमकीन", "तीखा",
    "ठंडा", "गरम", "गर्म",
    "युवा", "बूढ़ा", "जवान",
    "साफ", "गंदा", "बदसूरत", "अमीर", "गरीब",
    "मजबूत", "कमजोर", "होशियार",
    "थका", "थकी", "थके",
    "दुखी", "परेशान", "चिंतित",
    "सही", "गलत", "असली", "नकली",
    "खाली", "भरा", "भरी", "भरे",
    "ताजा", "सूखा", "गीला",

    # ── Common adverbs / particles / temporal ──────────────────────────────
    "बहुत", "थोड़ा", "बहुत-सा", "और", "भी", "तो", "ही", "न", "नहीं", "या",
    "कभी", "अब", "तब", "यहाँ", "वहाँ", "कहाँ", "जहाँ", "फिर",
    "क्यों", "कैसे", "कब", "क्या",
    "आज", "कल", "परसों", "अभी", "तुरंत", "जल्दी", "धीरे",
    "जरूर", "शायद", "मत", "बस", "सिर्फ", "केवल",
    "लगभग", "काफी", "ज्यादा", "कम", "बिल्कुल",
    "साथ", "ऊपर", "नीचे", "अंदर", "बाहर",
    "आगे", "पीछे", "दाएं", "बाएं", "दाहिने",
    "रोज", "हमेशा", "अक्सर", "कभी-कभी",
    "इसलिए", "क्योंकि", "लेकिन", "परंतु", "किंतु",
    "अगर", "यदि", "हालाँकि", "तब", "जब",
    "हाँ", "हां", "ठीक", "बराबर",

    # ── Common nouns ────────────────────────────────────────────────────────
    "घर", "स्कूल", "किताब", "किताबें",
    "लड़की", "लड़कियाँ", "लड़का", "लड़के",
    "बच्चा", "बच्ची", "बच्चे",
    "माँ", "पिता", "भाई", "बहन", "बाजार", "फल",
    "खाना", "पानी", "दूध", "नमस्ते",
    "बात", "बातें", "काम", "काज",
    "जगह", "समय", "वक्त", "दिन", "रात",
    "सुबह", "शाम", "दोपहर", "पल", "साल", "महीना", "हफ्ता",
    "गाना", "गाने", "खेल",
    "मौसम", "हवा", "आग", "जल", "मिट्टी",
    "आसमान", "जमीन", "रास्ता", "सड़क",
    "शहर", "देश", "दुनिया", "संसार",
    "जीवन", "जिंदगी", "मृत्यु", "मौत",
    "प्यार", "मोहब्बत", "नफरत", "खुशी", "गम", "दुख", "सुख", "शांति",
    "आवाज", "आराम", "तकलीफ", "परेशानी", "समस्या",
    "जवाब", "सवाल", "कहानी", "विचार", "सोच", "इच्छा", "ख्वाब",
    "नाम", "पता", "खबर", "संदेश", "पत्र", "चिट्ठी",
    "दोस्त", "दुश्मन", "यार", "साथी",
    # ── Body parts ──────────────────────────────────────────────────────────
    "हाथ", "पाँव", "पैर", "सिर", "आँख", "कान", "नाक", "मुँह",
    "दिल", "दिमाग", "पेट", "पीठ", "गर्दन", "कंधा",
    # ── Family ──────────────────────────────────────────────────────────────
    "दादी", "नानी", "नाना", "पत्नी", "पति",
    "चाचा", "चाची", "मामा", "मामी", "बुआ",
    # ── Numbers/determiners ──────────────────────────────────────────────────
    "एक", "दो", "तीन", "चार", "पाँच", "छह", "सात", "आठ", "नौ", "दस",
    "ग्यारह", "बारह", "पहला", "दूसरा", "तीसरा", "कई",
    "वाला", "वाली", "वाले",
    # ── Conjunctions ────────────────────────────────────────────────────────
    "और", "लेकिन", "परंतु", "किंतु",
})


DEVANAGARI_PATTERN = re.compile(r"^[\u0900-\u097F]+$")
MATRA_EQUIVALENTS = str.maketrans(
    {
        # Original matra pairs
        "ि": "ी",
        "ु": "ू",
        "ृ": "ृ",
        "ॅ": "े",
        "ॉ": "ो",
        # Sibilant group: ष and श both collapse to स
        "ष": "स",
        "श": "स",
        # Nasal group: ण collapses to न
        "ण": "न",
        # Anusvara variants: ँ collapses to ं
        "ँ": "ं",
        # Retroflex confusion: ढ collapses to ड
        "ढ": "ड",
        # Labial confusion: व collapses to ब
        "व": "ब",
        # Nukta variant stripped directly (removing the \u093c combining char)
        "\u093c": "",
    }
)


# Verb and adjective suffixes to strip before root comparison.
# Order matters: longer suffixes must come before shorter ones.
_INFLECTION_SUFFIXES: tuple[str, ...] = (
    "ाएंगे", "ाएंगी", "ाएगा", "ाएगी",
    "ोगे", "ोगी", "ोगा",
    "ाते", "ाती", "ाता",
    "ते", "ती", "ता",
    "गे", "गी", "गा",
    "या", "यी", "ये",
    "ना", "नी", "ने",
    "ई", "ए", "ा",
    "ों", "ाँ",
)


def is_hindi_word(token: str) -> bool:
    return bool(token and DEVANAGARI_PATTERN.match(token))


def strip_inflection(word: str) -> str:
    """Strip common Hindi verb/adjective inflection suffixes to get approximate root.
    
    Used to detect when two words share the same root but differ only in
    inflection (e.g. जाता / जाती / जाते all reduce to जा).
    Returns the stripped root, or the original word if no suffix matched.
    Minimum root length enforced at 2 characters to avoid over-stripping.
    """
    for suffix in _INFLECTION_SUFFIXES:
        if word.endswith(suffix) and len(word) - len(suffix) >= 2:
            return word[: -len(suffix)]
    return word


def normalize_for_distance(word: str) -> str:
    return word.translate(MATRA_EQUIVALENTS)


def levenshtein_distance(left: str, right: str) -> int:
    normalized_left = normalize_for_distance(left)
    normalized_right = normalize_for_distance(right)

    # If both words share the same inflectional root, treat as distance 0.
    # This prevents flagging correctly inflected verb forms as spelling errors.
    if strip_inflection(normalized_left) == strip_inflection(normalized_right):
        return 0

    if Levenshtein is not None:
        return int(Levenshtein.distance(normalized_left, normalized_right))

    if normalized_left == normalized_right:
        return 0
    if not normalized_left:
        return len(normalized_right)
    if not normalized_right:
        return len(normalized_left)

    previous = list(range(len(normalized_right) + 1))
    for i, left_char in enumerate(normalized_left, start=1):
        current = [i]
        for j, right_char in enumerate(normalized_right, start=1):
            insertion = current[j - 1] + 1
            deletion = previous[j] + 1
            substitution = previous[j - 1] + (left_char != right_char)
            current.append(min(insertion, deletion, substitution))
        previous = current
    return previous[-1]


def score_candidate(source: str, candidate: str, frequency: int) -> tuple[int, int, int]:
    distance = levenshtein_distance(source, candidate)
    length_gap = abs(len(source) - len(candidate))
    return (distance, length_gap, -int(frequency))


def build_suggestions(
    token: str,
    dictionary: Dict[str, int],
    max_suggestions: int = 3,
    candidate_limit: int = 200,
) -> List[str]:
    if not token or token in SPELL_WHITELIST or token in dictionary or not is_hindi_word(token):
        return []

    # Never flag tokens that are too short — they generate too many false positives
    if len(token) < MIN_TOKEN_LENGTH:
        return []

    token_length = len(token)
    shortlist = []
    for word, frequency in dictionary.items():
        freq = int(frequency)
        # Skip garbage entries: synthetically-generated words all have freq=1
        if freq < MIN_CANDIDATE_FREQUENCY:
            continue
        if abs(len(word) - token_length) > MAX_SUGGESTION_DISTANCE:
            continue
        if word[:1] != token[:1]:
            continue
        shortlist.append((word, freq))

    if not shortlist:
        # Relaxed fallback: drop first-char constraint but keep frequency filter
        shortlist = [
            (word, int(freq))
            for word, freq in dictionary.items()
            if int(freq) >= MIN_CANDIDATE_FREQUENCY
            and abs(len(word) - token_length) <= MAX_SUGGESTION_DISTANCE
        ]

    ranked = sorted(shortlist, key=lambda item: score_candidate(token, item[0], item[1]))
    top_candidates = ranked[:candidate_limit]

    suggestions: List[str] = []
    for word, _frequency in top_candidates:
        # Confidence threshold: only include suggestions within max distance
        if levenshtein_distance(token, word) > MAX_SUGGESTION_DISTANCE:
            continue
        if word not in suggestions:
            suggestions.append(word)
        if len(suggestions) >= max_suggestions:
            break
    return suggestions


def find_spelling_errors(
    tokens: Sequence[Dict[str, int | str]],
    dictionary: Dict[str, int],
) -> List[Dict[str, object]]:
    errors: List[Dict[str, object]] = []
    for token_info in tokens:
        raw_token = str(token_info["token"])
        word = clean_token(raw_token)
        if not word:
            continue

        # Skip very short tokens — single/double chars cause too many false positives
        if len(word) < MIN_TOKEN_LENGTH:
            continue

        if word in SPELL_WHITELIST or word in dictionary or not is_hindi_word(word):
            continue

        suggestions = build_suggestions(word, dictionary)
        # Only flag as an error when we have at least one valid close suggestion.
        # If no good suggestion exists the word is either a rare valid word or
        # an OOV token we cannot confidently identify as wrong.
        if not suggestions:
            continue

        errors.append(
            {
                "type": "spelling",
                "severity": "warning",
                "start": int(token_info["start"]),
                "end": int(token_info["end"]),
                "original": word,
                "message": f"वर्तनी त्रुटि: '{word}' की जाँच करें",
                "suggestions": suggestions,
                "rule_id": "SPELL_001",
            }
        )
    return errors
