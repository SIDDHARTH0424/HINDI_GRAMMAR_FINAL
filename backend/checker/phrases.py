from __future__ import annotations

from typing import Any, List, Dict

from checker.rules import (
    _infer_gender_from_feats,
    _infer_gender_from_word,
    _make_adj_form_for_gender,
    _ALL_KNOWN_NOUNS,
    _suggest_feminine_verb,
    _FEMININE_PAST_TO_MASCULINE,
)

def extract_phrases(stanza_doc: Any) -> List[Dict[str, Any]]:
    """Extract NP and VP chunks from Stanza dependency parse."""
    phrases = []
    
    if not stanza_doc:
        return phrases

    for sent in getattr(stanza_doc, "sentences", []):
        words = getattr(sent, "words", [])
        for word in words:
            word_id = getattr(word, "id", None)
            upos = getattr(word, "upos", "")
            
            # Noun Phrase: noun + its dependents (adjectives, determiners)
            if upos in ("NOUN", "PROPN"):
                np_words = [w for w in words 
                           if getattr(w, "head", None) == word_id and getattr(w, "upos", "") in ("ADJ", "DET", "NUM")]
                np_words.append(word)
                np_words.sort(key=lambda w: getattr(w, "id", 0))
                phrases.append({"type": "NP", "head": word, "tokens": np_words, "all_words": words})
            
            # Verb Phrase: verb + its subject/object
            if upos == "VERB":
                vp_words = [w for w in words 
                           if getattr(w, "head", None) == word_id and getattr(w, "deprel", "") in ("nsubj", "obj", "iobj")]
                vp_words.append(word)
                vp_words.sort(key=lambda w: getattr(w, "id", 0))
                phrases.append({"type": "VP", "head": word, "tokens": vp_words, "all_words": words})
    
    return phrases


def check_np_agreement(phrase: Dict[str, Any]) -> List[Dict[str, object]]:
    head = phrase["head"]
    errors = []
    
    head_feats = getattr(head, "feats", "") or ""
    head_text = getattr(head, "text", "")
    head_gender = _infer_gender_from_feats(head_feats)
    if not head_gender:
        head_gender = _infer_gender_from_word(head_text)
        
    if not head_gender:
        return errors
        
    for token in phrase["tokens"]:
        if getattr(token, "upos", "") == "ADJ":
            token_text = getattr(token, "text", "")
            if token_text in _ALL_KNOWN_NOUNS:
                continue # Don't re-gender a noun acting as an adjective
                
            token_feats = getattr(token, "feats", "") or ""
            token_gender = _infer_gender_from_feats(token_feats)
            if not token_gender:
                token_gender = _infer_gender_from_word(token_text)
                
            if token_gender and token_gender != head_gender:
                corrected = _make_adj_form_for_gender(token_text, head_gender)
                if corrected != token_text:
                    errors.append({
                        "type": "grammar",
                        "severity": "error",
                        "start": getattr(token, "start_char", 0),
                        "end": getattr(token, "end_char", 0),
                        "original": token_text,
                        "message": f"लिंग भेद (वाक्यांश): '{token_text}' को '{head_text}' के अनुसार '{corrected}' होना चाहिए",
                        "suggestions": [corrected],
                        "rule_id": "PHRASE_NP_001",
                        "confidence": 0.88,
                    })
    return errors


def check_vp_agreement(phrase: Dict[str, Any]) -> List[Dict[str, object]]:
    head = phrase["head"]
    errors = []
    
    nsubj = next((w for w in phrase["tokens"] if getattr(w, "deprel", "") == "nsubj"), None)
    if not nsubj:
        return errors
        
    nsubj_feats = getattr(nsubj, "feats", "") or ""
    nsubj_text = getattr(nsubj, "text", "")
    nsubj_gender = _infer_gender_from_feats(nsubj_feats)
    if not nsubj_gender:
        nsubj_gender = _infer_gender_from_word(nsubj_text)
        
    head_feats = getattr(head, "feats", "") or ""
    head_text = getattr(head, "text", "")
    head_gender = _infer_gender_from_feats(head_feats)
    if not head_gender:
        head_gender = _infer_gender_from_word(head_text)
        
    if nsubj_gender and head_gender and nsubj_gender != head_gender:
        # Check if subject is followed by 'ने' (ergative case, where verb agrees with object instead)
        # Look in the full sentence words for a case marker on the nsubj.
        case_dep = next((w for w in phrase["all_words"] if getattr(w, "head", None) == getattr(nsubj, "id", None) and getattr(w, "upos", "") == "ADP" and getattr(w, "text", "") == "ने"), None)
        if case_dep:
            return errors
            
        if head_gender == "masc" and nsubj_gender == "fem":
             corrected = _suggest_feminine_verb(head_text)
             if corrected != head_text:
                errors.append({
                    "type": "grammar",
                    "severity": "error",
                    "start": getattr(head, "start_char", 0),
                    "end": getattr(head, "end_char", 0),
                    "original": head_text,
                    "message": f"क्रिया त्रुटि (वाक्यांश): कर्ता '{nsubj_text}' के अनुसार क्रिया '{corrected}' होनी चाहिए",
                    "suggestions": [corrected],
                    "rule_id": "PHRASE_VP_001",
                    "confidence": 0.88,
                })
        elif head_gender == "fem" and nsubj_gender == "masc":
             masculine_form = _FEMININE_PAST_TO_MASCULINE.get(head_text, head_text)
             if masculine_form == head_text and head_text.endswith("ी"):
                 masculine_form = head_text[:-1] + "ा"
             if masculine_form != head_text:
                errors.append({
                    "type": "grammar",
                    "severity": "error",
                    "start": getattr(head, "start_char", 0),
                    "end": getattr(head, "end_char", 0),
                    "original": head_text,
                    "message": f"क्रिया त्रुटि (वाक्यांश): कर्ता '{nsubj_text}' के अनुसार क्रिया '{masculine_form}' होनी चाहिए",
                    "suggestions": [masculine_form],
                    "rule_id": "PHRASE_VP_001",
                    "confidence": 0.88,
                })
                
    return errors


def run_phrase_checks(stanza_doc: Any) -> List[Dict[str, object]]:
    errors = []
    phrases = extract_phrases(stanza_doc)
    
    for phrase in phrases:
        if phrase["type"] == "NP":
            errors.extend(check_np_agreement(phrase))
        elif phrase["type"] == "VP":
            errors.extend(check_vp_agreement(phrase))
            
    return errors
