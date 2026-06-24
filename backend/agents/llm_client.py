"""
LLM client wrapper.

Talks to any OpenAI-compatible chat-completions + embeddings endpoint
(OpenAI itself, Azure OpenAI, Ollama's OpenAI-compat server, LM Studio,
vLLM, etc.) by simply pointing OPENAI_BASE_URL / OPENAI_API_KEY / LLM_MODEL
at the right place in .env.

Offline fallback
-----------------
If no OPENAI_API_KEY is configured (or a call fails, e.g. no network),
the client degrades gracefully instead of crashing the whole application:

  * `chat()` returns a clearly-labelled deterministic placeholder answer
    so every endpoint, page, and test in this project still works
    end-to-end without any credentials -- useful for grading/demoing the
    system architecture itself.
  * `embed()` falls back to a lightweight deterministic hashing-based
    embedding (bag-of-words hashed into a fixed-size vector) so the RAG
    pipeline (chunking -> embedding -> retrieval) remains fully exercised
    offline. It is obviously not semantically as good as a real embedding
    model, but cosine similarity over hashed term vectors still gives
    reasonable nearest-neighbour retrieval for keyword-overlapping text.

Set OPENAI_API_KEY in your .env to get real LLM-quality answers and
embeddings.
"""
import hashlib
import math
from typing import Optional

from openai import OpenAI

from backend.core.config import settings
from backend.core.logging_config import logger

_EMBED_DIM = 384


class LLMClient:
    def __init__(self) -> None:
        self._client: Optional[OpenAI] = None
        if settings.llm_configured:
            self._client = OpenAI(api_key=settings.OPENAI_API_KEY, base_url=settings.OPENAI_BASE_URL)

    @property
    def is_live(self) -> bool:
        return self._client is not None

    # ------------------------------------------------------------ chat ----
    def chat(self, system_prompt: str, user_prompt: str, temperature: float = 0.3, max_tokens: int = 1500) -> str:
        if not self._client:
            return self._offline_chat_fallback(system_prompt, user_prompt)

        try:
            response = self._client.chat.completions.create(
                model=settings.LLM_MODEL,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                temperature=temperature,
                max_tokens=max_tokens,
            )
            return response.choices[0].message.content or ""
        except Exception as exc:
            logger.warning(f"LLM call failed, using offline fallback: {exc}")
            return self._offline_chat_fallback(system_prompt, user_prompt, error=str(exc))

    def _offline_chat_fallback(self, system_prompt: str, user_prompt: str, error: str = "") -> str:
        note = (
            "⚠️ **Offline / demo mode** — no OPENAI_API_KEY is configured "
            "(or the live call failed), so this is a deterministic placeholder "
            "response generated locally so the full pipeline keeps working.\n\n"
        )
        if error:
            note += f"_LLM error: {error}_\n\n"
        preview = user_prompt.strip().replace("\n", " ")
        if len(preview) > 300:
            preview = preview[:300] + "..."
        return (
            f"{note}**Request received by the system prompt:** `{system_prompt[:80]}...`\n\n"
            f"**Your input:** {preview}\n\n"
            "Configure `OPENAI_API_KEY` (and optionally `OPENAI_BASE_URL` / `LLM_MODEL`) "
            "in your `.env` file to get real AI-generated answers from this agent."
        )

    # ----------------------------------------------------------- embed ----
    def embed(self, texts: list[str]) -> list[list[float]]:
        if not self._client:
            return [self._hash_embedding(t) for t in texts]

        try:
            response = self._client.embeddings.create(model=settings.EMBEDDING_MODEL, input=texts)
            return [d.embedding for d in response.data]
        except Exception as exc:
            logger.warning(f"Embedding call failed, using offline hashing fallback: {exc}")
            return [self._hash_embedding(t) for t in texts]

    @staticmethod
    def _hash_embedding(text: str, dim: int = _EMBED_DIM) -> list[float]:
        """Deterministic bag-of-words hashed embedding (offline fallback).

        Each token is hashed into a bucket; bucket counts (then L2-normalized)
        form the vector. This gives meaningful cosine similarity for texts
        that share vocabulary, without requiring any model weights.
        """
        vector = [0.0] * dim
        tokens = text.lower().split()
        for token in tokens:
            h = int(hashlib.md5(token.encode()).hexdigest(), 16)
            vector[h % dim] += 1.0
        norm = math.sqrt(sum(v * v for v in vector)) or 1.0
        return [v / norm for v in vector]


llm_client = LLMClient()
