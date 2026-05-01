import requests
import sys
import os

from checker.phrases import extract_phrases, check_np_agreement, check_vp_agreement
import stanza

stanza.download('hi', dir='../Dataset/stanza_resources')
nlp = stanza.Pipeline('hi', dir='../Dataset/stanza_resources', processors='tokenize,pos,lemma,depparse', use_gpu=False)

doc = nlp("बड़ा और सुंदर लड़की घर जाती है।")
for sent in doc.sentences:
    for word in sent.words:
        print(f"ID: {word.id}, TEXT: {word.text}, UPOS: {word.upos}, FEATS: {word.feats}, HEAD: {word.head}, DEPREL: {word.deprel}")

phrases = extract_phrases(doc)
print("Extracted phrases:", phrases)
for p in phrases:
    if p["type"] == "NP":
        print("NP errors:", check_np_agreement(p))
    elif p["type"] == "VP":
        print("VP errors:", check_vp_agreement(p))
