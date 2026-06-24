"""
Vector store wrapper around ChromaDB (persistent, on-disk).

Each uploaded document gets its own Chroma collection (named after the
document's slug + id) so retrieval can be scoped to a single document for
the RAG / Quiz agents, while still allowing a "search across everything"
mode for the Research agent.

Embeddings are produced by `backend.agents.llm_client.llm_client.embed`,
which itself has an offline fallback -- so this module never has to know
or care whether real OpenAI embeddings or the offline hashing fallback are
in use.
"""
import chromadb
from chromadb.config import Settings as ChromaSettings

from backend.core.config import settings
from backend.agents.llm_client import llm_client
from backend.core.logging_config import logger
from backend.services.bm25_index import bm25_search, invalidate_cache
from backend.services.reranker import rerank as rerank_candidates

_client = chromadb.PersistentClient(
    path=settings.CHROMA_PERSIST_DIR,
    settings=ChromaSettings(anonymized_telemetry=False),
)


class VectorStore:
    """Thin convenience layer over a single Chroma collection."""

    def __init__(self, collection_name: str):
        self.collection_name = collection_name
        self.collection = _client.get_or_create_collection(name=collection_name)

    def add_chunks(self, chunks: list[str], metadata: dict | None = None) -> int:
        if not chunks:
            return 0
        embeddings = llm_client.embed(chunks)
        ids = [f"{self.collection_name}-{i}" for i in range(len(chunks))]
        metadatas = [dict(metadata or {}, chunk_index=i) for i in range(len(chunks))]
        self.collection.add(ids=ids, documents=chunks, embeddings=embeddings, metadatas=metadatas)
        invalidate_cache(self.collection_name)
        logger.info(f"Added {len(chunks)} chunks to collection '{self.collection_name}'")
        return len(chunks)

    def query(self, query_text: str, top_k: int = 4) -> list[dict]:
        if self.collection.count() == 0:
            return []
        query_embedding = llm_client.embed([query_text])[0]
        results = self.collection.query(query_embeddings=[query_embedding], n_results=min(top_k, self.collection.count()))
        documents = results.get("documents", [[]])[0]
        metadatas = results.get("metadatas", [[]])[0]
        distances = results.get("distances", [[]])[0]
        return [
            {"text": doc, "metadata": meta, "distance": dist}
            for doc, meta, dist in zip(documents, metadatas, distances)
        ]

    def hybrid_query(
        self,
        query_text: str,
        top_k: int = 4,
        candidate_k: int = 12,
        rrf_k: int = 60,
        use_llm_rerank: bool = False,
    ) -> list[dict]:
        """Hybrid retrieval: fuse dense vector search with BM25 lexical
        search via Reciprocal Rank Fusion, then re-rank the fused
        candidate set before truncating to `top_k`.

        RRF (rather than a weighted score blend) is used to fuse the two
        rankings because vector cosine-distance and BM25 scores live on
        completely different, uncalibrated scales -- RRF only needs each
        method's *rank order*, which makes the fusion robust regardless of
        whether real OpenAI embeddings or the offline hashing fallback are
        in use, and regardless of how "spread out" BM25 scores happen to be
        for a given corpus.
        """
        if self.collection.count() == 0:
            return []

        vector_results = self.query(query_text, top_k=candidate_k)
        lexical_results = bm25_search(self.collection, query_text, top_k=candidate_k)

        # Reciprocal Rank Fusion: score = sum(1 / (rrf_k + rank)) across each
        # ranking the candidate appears in.
        fused: dict[str, dict] = {}

        for rank, r in enumerate(vector_results):
            key = r["text"]
            fused.setdefault(key, {"text": r["text"], "metadata": r["metadata"], "rrf_score": 0.0,
                                    "vector_distance": r["distance"], "bm25_score": None})
            fused[key]["rrf_score"] += 1.0 / (rrf_k + rank + 1)

        for rank, r in enumerate(lexical_results):
            key = r["text"]
            fused.setdefault(key, {"text": r["text"], "metadata": r["metadata"], "rrf_score": 0.0,
                                    "vector_distance": None, "bm25_score": r["bm25_score"]})
            fused[key]["rrf_score"] += 1.0 / (rrf_k + rank + 1)
            fused[key]["bm25_score"] = r["bm25_score"]

        candidates = sorted(fused.values(), key=lambda c: c["rrf_score"], reverse=True)[:candidate_k]

        return rerank_candidates(query_text, candidates, top_k=top_k, use_llm=use_llm_rerank, llm_client=llm_client)

    def delete_collection(self) -> None:
        try:
            _client.delete_collection(self.collection_name)
            invalidate_cache(self.collection_name)
        except Exception as exc:
            logger.warning(f"Could not delete collection {self.collection_name}: {exc}")


def list_all_collections() -> list[str]:
    return [c.name for c in _client.list_collections()]


def query_multiple_collections(collection_names: list[str], query_text: str, top_k_per_collection: int = 3) -> list[dict]:
    """Used by the Research agent to search across every uploaded document."""
    all_results = []
    for name in collection_names:
        store = VectorStore(name)
        for r in store.hybrid_query(query_text, top_k=top_k_per_collection):
            r["collection"] = name
            all_results.append(r)
    all_results.sort(key=lambda r: r.get("rerank_score", 0.0), reverse=True)
    return all_results
