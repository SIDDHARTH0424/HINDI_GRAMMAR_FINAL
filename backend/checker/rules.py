from __future__ import annotations

import re
from typing import Any, Dict, Iterable, List, Optional, Sequence


PUNCTUATION_TOKENS = {"।", ".", "!", "?"}
MOTION_VERBS = {"जाना", "आना", "चलना", "पहुंचना", "घुसना", "लौटना", "निकालना"}
PAST_HINTS = {"गया", "गई", "गए", "किया", "की", "किए", "था", "थी", "थे", "लिया", "दिया"}
TRANSITIVE_HINTS = {
    "किया",
    "बनाया",
    "लिखा",
    "पढ़ा",
    "देखा",
    "खाया",
    "लिया",
    "दिया",
    "बेचा",
    "खरीदा",
}
PLURAL_SUBJECTS = {"हम", "वे", "ये", "आप", "लोग"}
FEMININE_SUBJECT_HINTS = {"लड़की", "लड़कियाँ", "महिला", "औरत", "माता", "बहन", "नदी"}
POSSESSIVE_FORMS = {"का", "के", "की"}
POSTPOSITIONS = {"में", "पर", "से", "को", "तक", "के", "की", "का", "ने"}

NE_VALID_VERBS = {
    "खाया", "खाई", "खाए", "पिया", "देखा", "देखी", "लिखा", "लिखी",
    "किया", "की", "लिया", "ली", "पढ़ा", "पढ़ी", "मारा", "मारी",
    "बनाया", "बनाई", "कहा", "कही", "सुना", "सुनी", "दिया", "दी"
}

KA_MASCULINE = {"उसका", "इसका", "जिसका", "किसका", "मेरा", "तेरा", "हमारा", "आपका"}
FEMININE_NOUNS = {
    "लड़की", "औरत", "माँ", "बहन", "बेटी", "दादी", "नानी",
    "किताब", "नदी", "कुर्सी", "मेज", "दुकान", "गाय", "बकरी"
}

PLURAL_SUBJECTS_EXT = {"वे", "वो", "हम", "आप", "ये", "लोग"}
SINGULAR_VERBS = {
    "जाता", "आता", "खाता", "पीता", "देखता", "करता",
    "सोता", "रोता", "हँसता", "पढ़ता", "लिखता", "बोलता"
}

FEMININE_PLURAL_SUBJECTS = {
    "लड़कियाँ", "औरतें", "बहनें", "बेटियाँ", "माताएँ",
    "लड़कियां", "महिलाएँ", "छात्राएँ"
}
MASCULINE_VERBS = {
    "खेलता", "जाता", "आता", "खाता", "पीता",
    "करता", "देखता", "सोता", "पढ़ता", "लिखता"
}

MASCULINE_NOUNS = {"लड़का", "लड़के", "बच्चा", "आदमी", "भाई", "बेटा", "दादा", "चाचा", "बाप"}
FEMININE_VERBS_PAST = {"आई", "गई", "खेली", "रोई", "हँसी"}
FEMININE_POSSESSIVES = {"मेरी", "तेरी", "उसकी", "इसकी"}
MASCULINE_PLURAL_SUBJECTS = {"लड़के", "लोग", "बच्चे", "आदमी", "छात्र", "भाई"}
FEMININE_VERBS = {"खेलती", "जाती", "आती", "करती", "देखती", "पढ़ती"}
LOCATION_NOUNS = {"स्कूल", "घर", "बाजार", "दुकान", "मंदिर", "अस्पताल"}
MOTION_VERBS_POST = {"गया", "गई", "गए", "जाना", "जाओ", "जाता", "जाती"}

# Correct masculine-past equivalents for the feminine-past forms above.
# Used by check_verb_gender to produce valid suggestions.
_FEMININE_PAST_TO_MASCULINE: Dict[str, str] = {
    "आई":   "आया",
    "गई":   "गया",
    "खेली": "खेला",
    "रोई":  "रोया",
    "हँसी": "हँसा",
}

# All tokens that are definitively nouns and should never be re-gendered as
# if they were adjectives by check_gender_agreement.
# IMPORTANT: all sets it references must be defined above this line.
_ALL_KNOWN_NOUNS: frozenset[str] = frozenset(
    MASCULINE_NOUNS
    | FEMININE_NOUNS
    | FEMININE_PLURAL_SUBJECTS
    | MASCULINE_PLURAL_SUBJECTS
    | {"लोग", "बच्ची", "माँ", "पिता"}
)


def _is_devanagari(token: str) -> bool:
    return bool(token) and bool(re.fullmatch(r"[\u0900-\u097F]+", token))


def _strip_punctuation(token: str) -> str:
    return token.strip("।.,!?;:()[]{}\"'“”‘’")


def _infer_gender_from_feats(feats_str: str) -> Optional[str]:
    """Extract gender from a Stanza word features string.

    Stanza returns features as a pipe-separated string like:
        'Gender=Masc|Number=Sing|Person=3'
    or None/empty string when features are unavailable.

    Returns 'masc', 'fem', or None if gender is not encoded.
    """
    if not feats_str:
        return None
    for part in feats_str.split("|"):
        if part.startswith("Gender="):
            value = part.split("=", 1)[1]
            if value == "Masc":
                return "masc"
            if value == "Fem":
                return "fem"
    return None


def _infer_gender_from_word(word: str) -> Optional[str]:
    cleaned = _strip_punctuation(word)
    if not cleaned:
        return None
    if cleaned.endswith(("ी", "या", "याँ", "िया", "ियाँ")):
        return "fem"
    if cleaned.endswith(("ा", "े", "ों", "ेँ", "ए")):
        return "masc"
    if cleaned in FEMININE_SUBJECT_HINTS:
        return "fem"
    return None


def _make_adj_form_for_gender(adjective: str, gender: str) -> str:
    if gender == "fem":
        if adjective.endswith("ा"):
            return adjective[:-1] + "ी"
        if adjective.endswith("े"):
            return adjective[:-1] + "ी"
    if gender == "masc":
        if adjective.endswith("ी"):
            return adjective[:-1] + "ा"
    return adjective


def _noun_like(token: str) -> bool:
    stripped = _strip_punctuation(token)
    return bool(stripped) and _is_devanagari(stripped) and stripped not in POSTPOSITIONS


def _verb_like(token: str) -> bool:
    stripped = _strip_punctuation(token)
    return stripped.endswith(
        (
            "ना",
            "ता",
            "ती",
            "ते",
            "गा",
            "गी",
            "गे",
            "है",
            "हूँ",
            "हैं",
            "था",
            "थी",
            "थे",
            "या",
            "यी",
            "ए",
        )
    )


def _suggest_plural_verb(verb: str) -> str:
    if verb == "है":
        return "हैं"
    if verb.endswith("ता"):
        return verb[:-2] + "ते"
    if verb.endswith("ती"):
        return verb[:-2] + "ती"
    if verb.endswith("गा"):
        return verb[:-2] + "गे"
    return verb


def _suggest_feminine_verb(verb: str) -> str:
    if verb.endswith("ता"):
        return verb[:-2] + "ती"
    if verb.endswith("ा"):
        return verb[:-1] + "ी"
    return verb


def _stanza_words(stanza_doc: Any) -> Iterable[Any]:
    if not stanza_doc:
        return []
    words: List[Any] = []
    for sentence in getattr(stanza_doc, "sentences", []):
        words.extend(getattr(sentence, "words", []))
    return words


def build_pos_lookup(stanza_doc: Any) -> Dict[str, List[Dict[str, Any]]]:
    lookup: Dict[str, List[Dict[str, Any]]] = {}
    for word in _stanza_words(stanza_doc):
        entry = {
            "text": getattr(word, "text", ""),
            "lemma": getattr(word, "lemma", ""),
            "upos": getattr(word, "upos", ""),
            "xpos": getattr(word, "xpos", ""),
            "feats": getattr(word, "feats", "") or "",
            "head": getattr(word, "head", None),
            "deprel": getattr(word, "deprel", ""),
        }
        lookup.setdefault(entry["text"], []).append(entry)
    return lookup


def _guess_sentence_count(text: str) -> int:
    count = sum(1 for char in text if char in {"।", ".", "!", "?"})
    if count:
        return count
    return 1 if text.strip() else 0


def check_gender_agreement(
    tokens: Sequence[Dict[str, int | str]],
    pos_lookup: Dict[str, List[Dict[str, Any]]],
) -> List[Dict[str, object]]:
    errors: List[Dict[str, object]] = []
    for index in range(len(tokens) - 1):
        adjective = str(tokens[index]["token"])
        noun = str(tokens[index + 1]["token"])
        if not (_noun_like(adjective) and _noun_like(noun)):
            continue

        noun_entries = pos_lookup.get(noun, [])
        if noun_entries and all(entry.get("upos") not in {"NOUN", "PROPN"} for entry in noun_entries):
            continue

        adjective_entries = pos_lookup.get(adjective, [])
        if adjective_entries and all(entry.get("upos") not in {"ADJ", "NOUN"} for entry in adjective_entries):
            continue

        # Do NOT try to gender-correct a token that is itself a known noun
        # (e.g. आदमी ends with ी so _infer_gender classifies it as fem, but
        # treating it as an adjective produces the invalid form आदमा).
        if adjective in _ALL_KNOWN_NOUNS:
            continue

        # Prefer Stanza feature-based gender over suffix heuristic.
        noun_gender = None
        for entry in pos_lookup.get(noun, []):
            noun_gender = _infer_gender_from_feats(entry.get("feats", ""))
            if noun_gender:
                break
        if not noun_gender:
            noun_gender = _infer_gender_from_word(noun)

        adjective_gender = None
        for entry in pos_lookup.get(adjective, []):
            adjective_gender = _infer_gender_from_feats(entry.get("feats", ""))
            if adjective_gender:
                break
        if not adjective_gender:
            adjective_gender = _infer_gender_from_word(adjective)
        if not noun_gender or not adjective_gender or noun_gender == adjective_gender:
            continue

        corrected = _make_adj_form_for_gender(adjective, noun_gender)
        if corrected == adjective:
            continue

        errors.append(
            {
                "type": "grammar",
                "severity": "error",
                "start": int(tokens[index]["start"]),
                "end": int(tokens[index]["end"]),
                "original": adjective,
                "message": f"लिंग भेद: '{adjective}' के साथ '{corrected}' होना चाहिए",
                "suggestions": [corrected],
                "rule_id": "GENDER_001",
                "confidence": 0.85,
            }
        )
    return errors


def check_vibhakti_agreement(
    tokens: Sequence[Dict[str, int | str]],
    pos_lookup: Dict[str, List[Dict[str, Any]]],
) -> List[Dict[str, object]]:
    errors: List[Dict[str, object]] = []
    token_values = [str(token["token"]) for token in tokens]
    clean = [_strip_punctuation(t) for t in token_values]

    for index, word in enumerate(clean):
        # Fix 1: VIBHAKTI 'ने' positive checks
        if word == "ने":
            following = clean[index + 1:]
            if not any(v in NE_VALID_VERBS for v in following):
                errors.append(
                    {
                        "type": "grammar",
                        "severity": "error",
                        "start": int(tokens[index]["start"]),
                        "end": int(tokens[index]["end"]),
                        "original": token_values[index],
                        "message": "विभक्ति त्रुटि: 'ने' का प्रयोग यहाँ उपयुक्त नहीं है",
                        "suggestions": [""],
                        "rule_id": "VIBHAKTI_001",
                        "confidence": 0.80,
                    }
                )

        # Existing 'का/के/की' logic
        if word in POSSESSIVE_FORMS and index + 1 < len(clean):
            head_noun = clean[index + 1]
            head_entries = pos_lookup.get(head_noun, [])
            if head_entries and all(entry.get("upos") not in {"NOUN", "PROPN"} for entry in head_entries):
                pass
            else:
                gender = _infer_gender_from_word(head_noun)
                corrected = None
                if gender == "fem" and word != "की":
                    corrected = "की"
                elif head_noun.endswith(("े", "ों", "ए")) and word != "के":
                    corrected = "के"
                elif gender == "masc" and not head_noun.endswith(("े", "ों", "ए")) and word != "का":
                    corrected = "का"
                
                if corrected:
                    errors.append(
                        {
                            "type": "grammar",
                            "severity": "error",
                            "start": int(tokens[index]["start"]),
                            "end": int(tokens[index]["end"]),
                            "original": token_values[index],
                            "message": f"विभक्ति त्रुटि: '{word}' की जगह '{corrected}' होना चाहिए",
                            "suggestions": [corrected],
                            "rule_id": "VIBHAKTI_001",
                            "confidence": 0.80,
                        }
                    )

        # Fix 2: VIBHAKTI Possessive Gender Match ('उसका लड़की')
        if word in KA_MASCULINE and index + 1 < len(clean):
            next_word = clean[index + 1]
            if next_word in FEMININE_NOUNS:
                suggested_word = "उसकी"
                if word.endswith("ा"):
                    suggested_word = word[:-1] + "ी"
                errors.append(
                    {
                        "type": "grammar",
                        "severity": "error",
                        "start": int(tokens[index]["start"]),
                        "end": int(tokens[index]["end"]),
                        "original": token_values[index],
                        "message": f"विभक्ति त्रुटि: '{next_word}' स्त्रीलिंग है, '{suggested_word}' होना चाहिए",
                        "suggestions": [suggested_word],
                        "rule_id": "VIBHAKTI_001",
                        "confidence": 0.80,
                    }
                )

    return errors


def check_verb_conjugation(tokens: Sequence[Dict[str, int | str]]) -> List[Dict[str, object]]:
    errors: List[Dict[str, object]] = []
    token_values = [str(token["token"]) for token in tokens]
    clean = [_strip_punctuation(t) for t in token_values]

    for i, word in enumerate(clean):
        if word in PLURAL_SUBJECTS_EXT:
            for j in range(i + 1, min(i + 3, len(clean))):
                if clean[j] in SINGULAR_VERBS:
                    suggested_verb = _suggest_plural_verb(clean[j])
                    errors.append(
                        {
                            "type": "grammar",
                            "severity": "error",
                            "start": int(tokens[j]["start"]),
                            "end": int(tokens[j]["end"]),
                            "original": token_values[j],
                            "message": f"क्रिया त्रुटि: '{word}' के साथ '{clean[j]}' गलत है, बहुवचन रूप होना चाहिए",
                            "suggestions": [suggested_verb],
                            "rule_id": "VERB_001",
                            "confidence": 0.85,
                        }
                    )

    for index in range(len(token_values) - 2):
        subject = clean[index]
        verb = clean[index + 1]
        aux = clean[index + 2]
        if subject not in PLURAL_SUBJECTS:
            continue
        if aux != "है":
            continue
        if not _verb_like(verb):
            continue

        suggested_verb = _suggest_plural_verb(verb)
        if suggested_verb == verb and aux == "है":
            suggested_aux = "हैं"
        else:
            suggested_aux = "हैं"

        phrase = f"{token_values[index + 1]} {token_values[index + 2]}"
        replacement = f"{suggested_verb} {suggested_aux}".strip()
        
        if not any(e["rule_id"] == "VERB_001" and int(tokens[index + 1]["start"]) == e["start"] for e in errors):
            errors.append(
                {
                    "type": "grammar",
                    "severity": "error",
                    "start": int(tokens[index + 1]["start"]),
                    "end": int(tokens[index + 2]["end"]),
                    "original": phrase,
                    "message": f"क्रिया त्रुटि: '{phrase}' की जगह '{replacement}' होना चाहिए",
                    "suggestions": [replacement],
                    "rule_id": "VERB_001",
                    "confidence": 0.85,
                }
            )

    return errors


def check_subject_verb_agreement(tokens: Sequence[Dict[str, int | str]]) -> List[Dict[str, object]]:
    errors: List[Dict[str, object]] = []
    token_values = [str(token["token"]) for token in tokens]
    clean = [_strip_punctuation(t) for t in token_values]

    for i, word in enumerate(clean):
        if word in FEMININE_PLURAL_SUBJECTS:
            for j in range(i + 1, min(i + 3, len(clean))):
                if clean[j] in MASCULINE_VERBS:
                    suggested_verb = _suggest_feminine_verb(clean[j])
                    errors.append(
                        {
                            "type": "grammar",
                            "severity": "error",
                            "start": int(tokens[j]["start"]),
                            "end": int(tokens[j]["end"]),
                            "original": token_values[j],
                            "message": f"क्रिया त्रुटि: '{word}' के साथ '{clean[j]}' गलत है, स्त्रीलिंग बहुवचन रूप होना चाहिए",
                            "suggestions": [suggested_verb],
                            "rule_id": "VERB_002",
                            "confidence": 0.85,
                        }
                    )

    for index in range(len(token_values) - 2):
        subject = clean[index]
        verb = clean[index + 1]
        aux = clean[index + 2]
        if subject not in FEMININE_SUBJECT_HINTS and not subject.endswith(("ी", "याँ")):
            continue
        if aux != "है":
            continue
        if not verb.endswith("ता"):
            continue

        replacement = f"{_suggest_feminine_verb(verb)} {'हैं' if subject.endswith('याँ') else 'है'}"
        phrase = f"{token_values[index + 1]} {token_values[index + 2]}"
        
        if not any(e["rule_id"] == "VERB_002" and int(tokens[index + 1]["start"]) == e["start"] for e in errors):
            errors.append(
                {
                    "type": "grammar",
                    "severity": "error",
                    "start": int(tokens[index + 1]["start"]),
                    "end": int(tokens[index + 2]["end"]),
                    "original": phrase,
                    "message": f"क्रिया त्रुटि: '{phrase}' की जगह '{replacement}' होना चाहिए",
                    "suggestions": [replacement],
                    "rule_id": "VERB_002",
                    "confidence": 0.85,
                }
            )
    return errors


def check_wrong_postposition(tokens: Sequence[Dict[str, int | str]]) -> List[Dict[str, object]]:
    errors: List[Dict[str, object]] = []
    token_values = [str(token["token"]) for token in tokens]
    clean = [_strip_punctuation(t) for t in token_values]
    
    # Fix 5: ko postposition
    for i, word in enumerate(clean):
        if word in LOCATION_NOUNS and i + 1 < len(clean):
            if clean[i + 1] == "को":
                rest = clean[i + 2:]
                if any(v in MOTION_VERBS_POST for v in rest):
                    errors.append(
                        {
                            "type": "grammar",
                            "severity": "warning",
                            "start": int(tokens[i + 1]["start"]),
                            "end": int(tokens[i + 1]["end"]),
                            "original": token_values[i + 1],
                            "message": "परसर्ग त्रुटि: स्थान के साथ 'को' गलत है",
                            "suggestions": [""],
                            "rule_id": "POST_001",
                            "confidence": 0.75,
                        }
                    )

    for index in range(len(token_values) - 2):
        noun, postposition, verb = token_values[index : index + 3]
        if postposition != "में":
            continue
        if _strip_punctuation(verb) not in MOTION_VERBS:
            continue

        suggestion_a = f"{noun} {verb}"
        suggestion_b = f"{noun} तक {verb}"
        errors.append(
            {
                "type": "grammar",
                "severity": "warning",
                "start": int(tokens[index + 1]["start"]),
                "end": int(tokens[index + 1]["end"]),
                "original": postposition,
                "message": "गलत परसर्ग: गति सूचक क्रिया के साथ 'में' उपयुक्त नहीं है",
                "suggestions": [suggestion_a, suggestion_b],
                "rule_id": "POST_001",
                "confidence": 0.75,
            }
        )
    return errors


def check_repeated_words(tokens: Sequence[Dict[str, int | str]]) -> List[Dict[str, object]]:
    errors: List[Dict[str, object]] = []
    token_values = [str(token["token"]) for token in tokens]

    for index, token in enumerate(token_values):
        cleaned = _strip_punctuation(token)
        if not cleaned or cleaned in PUNCTUATION_TOKENS:
            continue
        for next_index in range(index + 1, min(index + 4, len(token_values))):
            candidate = _strip_punctuation(token_values[next_index])
            if cleaned != candidate:
                continue
            errors.append(
                {
                    "type": "style",
                    "severity": "suggestion",
                    "start": int(tokens[next_index]["start"]),
                    "end": int(tokens[next_index]["end"]),
                    "original": token_values[next_index],
                    "message": f"शैली सुझाव: '{cleaned}' शब्द बहुत पास में दोहराया गया है",
                    "suggestions": [""],
                    "rule_id": "STYLE_001",
                    "confidence": 0.70,
                }
            )
            break
    return errors


def check_punctuation(text: str) -> List[Dict[str, object]]:
    stripped = text.rstrip()
    if not stripped:
        return []

    errors: List[Dict[str, object]] = []
    
    # Check double danda
    if stripped.endswith("।।") or "।।" in text:
        # Just flag the end for simplicity
        start_idx = max(len(stripped) - 2, 0)
        errors.append({
            "type": "grammar",
            "severity": "warning",
            "start": start_idx,
            "end": len(stripped),
            "original": "।।",
            "message": "दोहरा विराम चिह्न गलत है",
            "suggestions": ["।"],
            "rule_id": "PUNCT_001",
            "confidence": 0.95,
        })
        return errors
        
    if stripped[-1] in {'।', '?', '!'}:
        return []

    suggestion = stripped
    if stripped.endswith("."):
        suggestion = stripped[:-1] + "।"
    elif stripped[-1] not in {"!", "?"}:
        suggestion = stripped + "।"

    errors.append(
        {
            "type": "grammar",
            "severity": "warning",
            "start": max(len(stripped) - 1, 0),
            "end": len(stripped),
            "original": stripped[-1] if stripped else "",
            "message": "विराम चिह्न त्रुटि: वाक्य का अंत '।' से होना चाहिए",
            "suggestions": [suggestion],
            "rule_id": "PUNCT_001",
            "confidence": 0.95,
        }
    )
    return errors

def check_verb_gender(tokens: Sequence[Dict[str, int | str]]) -> List[Dict[str, object]]:
    """Flag feminine past-tense verbs used with masculine noun subjects."""
    errors = []
    clean = [_strip_punctuation(str(t['token'])) for t in tokens]
    for i, word in enumerate(clean):
        if word in MASCULINE_NOUNS:
            for j in range(i + 1, min(i + 3, len(clean))):
                if clean[j] in FEMININE_VERBS_PAST:
                    # Use the explicit mapping for a grammatically correct
                    # masculine suggestion (e.g. गई → गया, not गा).
                    masculine_form = _FEMININE_PAST_TO_MASCULINE.get(clean[j], clean[j])
                    errors.append({
                        "type": "grammar",
                        "severity": "error",
                        "start": int(tokens[j]["start"]),
                        "end": int(tokens[j]["end"]),
                        "original": tokens[j]["token"],
                        "message": (
                            f"लिंग भेद: '{word}' पुल्लिंग है, "
                            f"'{clean[j]}' की जगह '{masculine_form}' होना चाहिए"
                        ),
                        "suggestions": [masculine_form],
                        "rule_id": "GENDER_001",
                        "confidence": 0.90,
                    })
    return errors

def check_possessive_gender(tokens: Sequence[Dict[str, int | str]]) -> List[Dict[str, object]]:
    errors = []
    clean = [_strip_punctuation(str(t['token'])) for t in tokens]
    for i, word in enumerate(clean):
        if word in FEMININE_POSSESSIVES and i+1 < len(clean):
            if clean[i+1] in MASCULINE_NOUNS:
                errors.append({
                    "type": "grammar", "severity": "error",
                    "start": int(tokens[i]["start"]), "end": int(tokens[i]["end"]),
                    "original": tokens[i]["token"],
                    "message": f"लिंग भेद: '{clean[i+1]}' पुल्लिंग है, '{word}' की जगह पुल्लिंग रूप होना चाहिए",
                    "suggestions": [word[:-1] + "ा" if word.endswith("ी") else word],
                    "rule_id": "GENDER_001",
                    "confidence": 0.90
                })
    return errors

def check_verb_masculine_plural(tokens: Sequence[Dict[str, int | str]]) -> List[Dict[str, object]]:
    errors = []
    clean = [_strip_punctuation(str(t['token'])) for t in tokens]
    for i, word in enumerate(clean):
        if word in MASCULINE_PLURAL_SUBJECTS:
            for j in range(i+1, min(i+4, len(clean))):
                if clean[j] in FEMININE_VERBS:
                    errors.append({
                        "type": "grammar", "severity": "error",
                        "start": int(tokens[j]["start"]), "end": int(tokens[j]["end"]),
                        "original": tokens[j]["token"],
                        "message": f"क्रिया त्रुटि: '{word}' पुल्लिंग है, '{clean[j]}' गलत है",
                        "suggestions": [clean[j][:-1] + "ते" if clean[j].endswith("ती") else clean[j]],
                        "rule_id": "VERB_002",
                        "confidence": 0.85
                    })
    return errors

def run_rule_checks(
    text: str,
    tokens: Sequence[Dict[str, int | str]],
    stanza_pipeline: Optional[Any] = None,
    rules_only_mode: bool = False,
) -> List[Dict[str, object]]:
    stanza_doc = None
    if stanza_pipeline is not None and not rules_only_mode and text.strip():
        try:
            stanza_doc = stanza_pipeline(text)
        except Exception:
            stanza_doc = None

    pos_lookup = build_pos_lookup(stanza_doc)
    errors: List[Dict[str, object]] = []
    errors.extend(check_gender_agreement(tokens, pos_lookup))
    errors.extend(check_vibhakti_agreement(tokens, pos_lookup))
    errors.extend(check_verb_conjugation(tokens))
    errors.extend(check_subject_verb_agreement(tokens))
    errors.extend(check_wrong_postposition(tokens))
    errors.extend(check_repeated_words(tokens))
    errors.extend(check_punctuation(text))
    # Additional rules
    errors.extend(check_verb_gender(tokens))
    errors.extend(check_possessive_gender(tokens))
    errors.extend(check_verb_masculine_plural(tokens))
    
    # Run phrase-level structural checks if stanza parse succeeded
    if stanza_doc:
        from checker.phrases import run_phrase_checks
        errors.extend(run_phrase_checks(stanza_doc))
        
    return errors


def collect_stats(text: str, tokens: Sequence[Dict[str, int | str]]) -> Dict[str, int]:
    word_count = sum(1 for token in tokens if _is_devanagari(_strip_punctuation(str(token["token"]))))
    return {
        "word_count": word_count,
        "sentence_count": _guess_sentence_count(text),
    }
