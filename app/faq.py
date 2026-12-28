"""Retrieve a small set of mock FAQ entries using token overlap."""
import math
import re
from collections import Counter
from pathlib import Path

FAQ_PATH = Path(__file__).resolve().parent.parent / 'data' / 'faq.md'
STOP = {'a', 'an', 'and', 'are', 'can', 'do', 'for', 'how', 'i', 'is', 'it', 'me', 'my', 'of', 'the', 'to', 'what', 'will', 'you'}

def tokens(text):
    return [x for x in re.findall(r'[^\W_]+', text.lower(), re.UNICODE) if x not in STOP]

def retrieve(question, limit=2):
    entries = []
    for block in FAQ_PATH.read_text(encoding='utf-8').split('\n\n'):
        if block.startswith('Q:') and '\nA:' in block:
            q, a = block.split('\nA:', 1)
            entries.append((q[2:].strip(), a.strip()))
    query = Counter(tokens(question))
    docs = [Counter(tokens(q + ' ' + a)) for q, a in entries]
    scores = []
    for (q, a), doc in zip(entries, docs):
        score = sum(min(count, doc[word]) * (1 + math.log((1 + len(docs)) / (1 + sum(word in d for d in docs)))) for word, count in query.items())
        if score > 0:
            scores.append((score, q, a))
    return [{'question': q, 'answer': a} for _, q, a in sorted(scores, reverse=True)[:limit]]
