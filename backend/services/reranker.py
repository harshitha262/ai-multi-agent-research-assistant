"""
Re-ranking stage for retrieval.

Hybrid search (vector + BM25, fused with Reciprocal Rank Fusion) gives a
good *candidate set* cheaply, but fusion scores from two different scales
aren't always a great final ordering. This module re-scores the top-N
candidates against the literal query before truncating to top_k, using:

  * Always: a fast lexical-overlap signal (query term coverage +
    normalized term-frequency), which works fully offline and is cheap
    enough to run on every request.
  * Optionally (when the LLM is live and `use_llm=True`): a single LLM
    call that listwise-scores the same small candidate set 0-10 for
    relevance to the query. This is the "real" reranker -- a cross-encoder
    would normally do this, but we don't want to pull in a second model
    just for reranking, and a single cheap chat completion over a handful
    of short passages does the same job. Capped at RERANK_LLM_MAX
    candidates and behind a flag so it's opt-in (extra latency/cost).
"""
import re
from backend.core.logging_config import logger

RERANK_LLM_MAX = 8
_WORD_RE = re.compile(r"[a-z0-9]+")


def _tokens(text: str) -> set[str]:
    return set(_WORD_RE.findall(text.lower()))


def _lexical_score(query_tokens: set[str], candidate_text: str) -> float:
    """Query-term coverage, weighted slightly by how much of the candidate
    text those terms occupy (favors dense, on-topic chunks over long ones
    that merely contain a stray matching word)."""
    if not query_tokens:
        return 0.0
    cand_tokens = _tokens(candidate_text)
    if not cand_tokens:
        return 0.0
    overlap = query_tokens & cand_tokens
    coverage = len(overlap) / len(query_tokens)
    density = len(overlap) / max(len(cand_tokens), 1) ** 0.5
    return coverage + 0.15 * density


def lexical_rerank(query: str, candidates: list[dict], top_k: int) -> list[dict]:
    """Pure-Python, offline-safe rerank used as the default / fallback."""
    query_tokens = _tokens(query)
    scored = []
    for c in candidates:
        score = _lexical_score(query_tokens, c.get("text", ""))
        c = dict(c, rerank_score=score)
        scored.append(c)
    scored.sort(key=lambda c: c["rerank_score"], reverse=True)
    return scored[:top_k]


def llm_rerank(query: str, candidates: list[dict], top_k: int, llm_client) -> list[dict]:
    """Listwise LLM rerank over a small candidate set. Falls back to the
    lexical reranker on any parsing/LLM failure so retrieval never breaks."""
    if not llm_client.is_live or not candidates:
        return lexical_rerank(query, candidates, top_k)

    subset = candidates[:RERANK_LLM_MAX]
    numbered = "\n\n".join(f"[{i}] {c['text'][:500]}" for i, c in enumerate(subset))
    system = (
        "You are a relevance ranking engine. Given a query and numbered passages, "
        "output ONLY a comma-separated list of the passage numbers, most relevant "
        "to the query first. Include every number exactly once. No other text."
    )
    user = f"Query: {query}\n\nPassages:\n{numbered}\n\nRanking:"

    try:
        raw = llm_client.chat(system, user, temperature=0.0, max_tokens=100)
        order = [int(x) for x in re.findall(r"\d+", raw)]
        seen = set()
        ranked = []
        for idx in order:
            if 0 <= idx < len(subset) and idx not in seen:
                seen.add(idx)
                ranked.append(subset[idx])
        for i, c in enumerate(subset):
            if i not in seen:
                ranked.append(c)
        for c in candidates[RERANK_LLM_MAX:]:
            ranked.append(c)
        for i, c in enumerate(ranked):
            c["rerank_score"] = 1.0 - (i / max(len(ranked), 1))
        return ranked[:top_k]
    except Exception as exc:
        logger.warning(f"LLM rerank failed, falling back to lexical rerank: {exc}")
        return lexical_rerank(query, candidates, top_k)


def rerank(query: str, candidates: list[dict], top_k: int = 4, use_llm: bool = False, llm_client=None) -> list[dict]:
    if not candidates:
        return []
    if use_llm and llm_client is not None:
        return llm_rerank(query, candidates, top_k, llm_client)
    return lexical_rerank(query, candidates, top_k)
