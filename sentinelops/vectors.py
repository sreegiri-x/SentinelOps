"""Bounded, exact cosine search over the small curated corpus."""
from functools import lru_cache
import math
import json
import httpx


def embeddings(texts):
    with httpx.Client(timeout=httpx.Timeout(30, connect=2), trust_env=False) as client:
        with client.stream("POST", "http://127.0.0.1:11434/api/embed",
                           json={"input": texts, "model": "all-minilm", "truncate": False}) as r:
            r.raise_for_status()
            data = bytearray()
            for chunk in r.iter_bytes():
                data.extend(chunk)
                if len(data) > 512000:
                    raise ValueError("Embedding response too large")
    vectors = json.loads(data)["embeddings"]
    if not isinstance(vectors, list) or len(vectors) != len(texts):
        raise ValueError("Missing embeddings")
    result = []
    for vector in vectors:
        if not isinstance(vector, list) or len(vector) != 384 or not all(
                type(x) in (float, int) and math.isfinite(x) for x in vector):
            raise ValueError("Invalid embedding")
        norm = math.hypot(*vector)
        if not norm or not math.isfinite(norm):
            raise ValueError("Invalid norm")
        result.append([x / norm for x in vector])
    return result


@lru_cache(maxsize=1)
def index(passages):
    return embeddings(passages)


def rank(question, docs, lexical):
    corpus = index(tuple(d["title"] + ". " + d["text"] for d in docs))
    query = embeddings([question])[0]
    hits = []
    for doc, vector in zip(docs, corpus, strict=True):
        score = sum(x*y for x, y in zip(query, vector, strict=True))
        matched = any(d["id"] == doc["id"] for d in lexical)
        if matched or score >= 0.42:
            hit = {k: doc[k] for k in ("id", "title", "text", "reference")}
            hit["cosine"] = round(score, 4)
            hits.append((score + (0.2 if matched else 0), hit))
    return [hit for _, hit in sorted(hits, key=lambda x: -x[0])[:3]]
