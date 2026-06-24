"""
BM25 lexical index, built on top of whatever a Chroma collection already
has stored.

Why a separate module instead of a "real" search engine (Elasticsearch /
OpenSearch)?
-----------------------------------------------------------------------
Each document collection is small (a handful of chunks up to a few
thousand), so an in-memory BM25 index rebuilt from `collection.get()` is
plenty fast and adds zero new infrastructure. This keeps "hybrid search"
genuinely hybrid -- exact keyword/term-frequency matching (BM25) fused
with dense vector similarity -- without needing a second database.

A tiny TTL-free cache keyed by `(collection_name, document_count)` avoids
rebuilding the BM25 index on every single query call when nothing has
changed, while still re-indexing automatically the moment new chunks are
added (the count changes).
"""
from rank_bm25 import BM25Okapi

_bm25_cache: dict[str, tuple[int, "BM25Okapi", list[str], list[dict]]] = {}


def _tokenize(text: str) -> list[str]:
    return [t for t in text.lower().split() if t.strip()]


def get_bm25_index(collection) -> tuple[BM25Okapi, list[str], list[dict], list[str]]:
    """Return (bm25_index, doc_ids, metadatas, documents) for a Chroma collection,
    rebuilding the cached index if the collection's contents changed."""
    name = collection.name
    count = collection.count()

    cached = _bm25_cache.get(name)
    if cached and cached[0] == count:
        _, bm25, ids, metas = cached
        # documents aren't stored in the 4-tuple cache key above; refetch cheaply
        raw = collection.get(ids=ids)
        return bm25, ids, metas, raw["documents"]

    if count == 0:
        empty = BM25Okapi([[""]])
        return empty, [], [], []

    raw = collection.get()
    ids = raw["ids"]
    documents = raw["documents"]
    metadatas = raw["metadatas"]

    tokenized_corpus = [_tokenize(doc) for doc in documents]
    bm25 = BM25Okapi(tokenized_corpus)

    _bm25_cache[name] = (count, bm25, ids, metadatas)
    return bm25, ids, metadatas, documents


def bm25_search(collection, query: str, top_k: int = 10) -> list[dict]:
    """Rank every document in the collection by BM25 score against `query`."""
    bm25, ids, metadatas, documents = get_bm25_index(collection)
    if not documents:
        return []

    scores = bm25.get_scores(_tokenize(query))
    ranked = sorted(
        zip(ids, documents, metadatas, scores), key=lambda x: x[3], reverse=True
    )
    return [
        {"id": doc_id, "text": doc, "metadata": meta, "bm25_score": float(score)}
        for doc_id, doc, meta, score in ranked[:top_k]
    ]


def invalidate_cache(collection_name: str) -> None:
    _bm25_cache.pop(collection_name, None)
