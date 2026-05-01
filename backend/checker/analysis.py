from typing import List, Tuple, Dict, Any
import re
from checker.tokenizer import tokenize_text

# Built-in Hindi sentiment lexicons
POSITIVE_WORDS = {
    "अच्छा", "सुंदर", "बढ़िया", "खुश", "शानदार", "सफलता", "प्यार", "सम्मान", 
    "उत्तम", "आनंद", "खूबसूरत", "बेहतरीन", "सही", "लाभ", "प्रगति", "शांति", 
    "आशा", "न्याय", "सुरक्षित", "समृद्ध", "सत्य", "मुस्कान", "हर्ष", 
    "प्रसन्नता", "मजा", "सुखद", "आकर्षक", "साहसी", "महान", "योग्य", "प्यारा", 
    "मित्र", "दोस्त", "जीत", "उत्सव", "स्वर्ग", "मधुर", "कमाल", "आशीर्वाद", 
    "सकारात्मक", "अद्भुत", "सुखी", "उत्कृष्ट", "प्रेम", "सुंदरता", "आदर", "शुभ", "खुशी"
}

NEGATIVE_WORDS = {
    "बुरा", "खराब", "दुखी", "उदास", "असफल", "गलत", "दर्द", "नुकसान", "क्रोध", 
    "घृणा", "नफरत", "झूठ", "गंदा", "क्रूर", "धोखा", "समस्या", "मुश्किल", "पाप", 
    "बुराई", "खतरनाक", "बीमारी", "रोगी", "तनाव", "निराशा", "हार", "रोना", 
    "गरीब", "कचरा", "बेवकूफ", "पागल", "मौत", "डर", "खौफ", "भयानक", "चिंता", 
    "अपराध", "अपराधी", "दुश्मन", "शत्रु", "अयोग्य", "बेकार", "बदसूरत", "दर्दनाक", 
    "शर्मिंदा", "निराशाजनक", "कष्ट", "गुस्सा", "क्रोधित"
}

def generate_ngrams(tokens: List[str], n: int) -> List[Tuple]:
    """Generate n-grams from a list of tokens."""
    if len(tokens) < n:
        return []
    return [tuple(tokens[i:i+n]) for i in range(len(tokens) - n + 1)]

def analyze_text(text: str) -> Dict[str, Any]:
    """
    Perform total text analysis including n-gram extraction and sentiment analysis.
    """
    if not text.strip():
        return {
            "sentiment": {
                "label": "neutral",
                "score": 0.0,
                "confidence": 0.0,
                "positive_words": [],
                "negative_words": []
            },
            "ngrams": {
                "bigrams": {"all": [], "top_5": [], "hapax": [], "repeated": []},
                "trigrams": {"all": [], "top_5": [], "hapax": [], "repeated": []},
                "total_tokens": 0,
                "unique_bigrams": 0,
                "unique_trigrams": 0
            },
            "context_flags": []
        }

    token_dicts = tokenize_text(text)
    # We only want word tokens, not punctuation
    tokens = [t["token"] for t in token_dicts if re.match(r"[\w\u0900-\u097F]+", t["token"])]
    total_tokens = len(tokens)
    
    # 1. Sentiment Analysis
    score = 0.0
    positive_found = []
    negative_found = []
    
    for word in tokens:
        if word in POSITIVE_WORDS:
            score += 1
            positive_found.append(word)
        elif word in NEGATIVE_WORDS:
            score -= 1
            negative_found.append(word)
            
    if score > 0:
        label = "positive"
    elif score < 0:
        label = "negative"
    else:
        label = "neutral"
        
    confidence = min(abs(score) / total_tokens, 1.0) if total_tokens > 0 else 0.0
    
    sentiment = {
        "label": label,
        "score": float(score),
        "confidence": float(confidence),
        "positive_words": list(set(positive_found)),
        "negative_words": list(set(negative_found))
    }
    
    # 2. N-gram Analysis
    raw_bigrams = generate_ngrams(tokens, 2)
    raw_trigrams = generate_ngrams(tokens, 3)
    
    def process_ngrams(raw_ngrams: List[Tuple]) -> Dict[str, Any]:
        counts = {}
        all_list = []
        for ng in raw_ngrams:
            all_list.append(list(ng))
            ng_str = " ".join(ng)
            counts[ng_str] = counts.get(ng_str, 0) + 1
            
        sorted_counts = sorted(counts.items(), key=lambda item: item[1], reverse=True)
        top_5 = [{"ngram": k, "count": v} for k, v in sorted_counts[:5]]
        hapax = [k for k, v in counts.items() if v == 1]
        repeated = [k for k, v in counts.items() if v >= 3]
        
        return {
            "all": all_list,
            "top_5": top_5,
            "hapax": hapax,
            "repeated": repeated,
            "unique_count": len(counts)
        }
        
    bigrams_data = process_ngrams(raw_bigrams)
    trigrams_data = process_ngrams(raw_trigrams)
    
    # 3. Context Flags
    context_flags = []
    
    for rep in bigrams_data["repeated"]:
        context_flags.append({
            "type": "repeated_phrase",
            "ngram": rep,
            "message": f" वाक्यांश '{rep}' कई बार दोहराया गया है।",
            "severity": "low"
        })
        
    for rep in trigrams_data["repeated"]:
        context_flags.append({
            "type": "repeated_phrase",
            "ngram": rep,
            "message": f" वाक्यांश '{rep}' बार-बार आ रहा है।",
            "severity": "medium"
        })
        
    if label == "neutral" and positive_found and negative_found:
        context_flags.append({
            "type": "sentiment_shift",
            "ngram": "",
            "message": "वाक्य में सकारात्मक और नकारात्मक दोनों भाव हैं।",
            "severity": "low"
        })

    return {
        "sentiment": sentiment,
        "ngrams": {
            "bigrams": {
                "all": bigrams_data["all"],
                "top_5": bigrams_data["top_5"],
                "hapax": bigrams_data["hapax"],
                "repeated": bigrams_data["repeated"]
            },
            "trigrams": {
                "all": trigrams_data["all"],
                "top_5": trigrams_data["top_5"],
                "hapax": trigrams_data["hapax"],
                "repeated": trigrams_data["repeated"]
            },
            "total_tokens": total_tokens,
            "unique_bigrams": bigrams_data["unique_count"],
            "unique_trigrams": trigrams_data["unique_count"]
        },
        "context_flags": context_flags
    }
