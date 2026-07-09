"""Lightweight semantic retrieval over past trips (TF-IDF + cosine).

A dependency-free stand-in for an embedding vector store: it builds TF-IDF
vectors for each stored trip and ranks them against the current request by
cosine similarity. This lets the planner learn from *relevant* past trips
(similar destinations, budgets, or preferences) instead of only exact
destination matches. Swap retrieve_similar() for an embedding-backed store
later without touching the callers.
"""

import math
import re
from collections import Counter


def _tokenize(text):
    return re.findall(r"[a-z0-9]+", (text or "").lower())


def _trip_text(trip):
    """Flatten a stored trip into a bag-of-words document."""
    parts = [
        str(trip.get("destination", "")),
        str(trip.get("comments", "")),
        str(trip.get("budget", "")),
    ]
    return " ".join(parts)


def _tfidf_vector(tokens, doc_freq, num_docs):
    tf = Counter(tokens)
    vec = {}
    for term, count in tf.items():
        idf = math.log((num_docs + 1) / (doc_freq.get(term, 0) + 1)) + 1.0
        vec[term] = count * idf
    return vec


def _cosine(a, b):
    common = set(a) & set(b)
    dot = sum(a[t] * b[t] for t in common)
    na = math.sqrt(sum(v * v for v in a.values()))
    nb = math.sqrt(sum(v * v for v in b.values()))
    if not na or not nb:
        return 0.0
    return dot / (na * nb)


def retrieve_similar(query, trips, top_k=3, min_score=0.0):
    """Return up to top_k trips most similar to `query`, ranked, score>min."""
    if not trips:
        return []

    doc_tokens = [_tokenize(_trip_text(t)) for t in trips]
    num_docs = len(trips)

    doc_freq = Counter()
    for tokens in doc_tokens:
        for term in set(tokens):
            doc_freq[term] += 1

    query_vec = _tfidf_vector(_tokenize(query), doc_freq, num_docs)

    scored = []
    for trip, tokens in zip(trips, doc_tokens):
        score = _cosine(query_vec, _tfidf_vector(tokens, doc_freq, num_docs))
        if score > min_score:
            scored.append((score, trip))

    scored.sort(key=lambda pair: pair[0], reverse=True)
    return [trip for _, trip in scored[:top_k]]
