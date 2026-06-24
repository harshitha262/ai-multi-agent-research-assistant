"""
Research Agent.

Responsibilities (per spec):
  * Search across the user's uploaded documents (all Chroma collections)
  * Extract key insights from the retrieved passages
  * Summarize the findings into a coherent answer with cited sources

This agent does NOT do its own chunking/embedding (that's the RAG agent /
ingestion pipeline's job) -- it *consumes* whatever has already been
indexed, searching broadly across collections rather than one document at
a time. Use the RAG agent instead when the user wants to chat with one
specific document.
"""
from backend.agents.base_agent import BaseAgent
from backend.vectorstore.chroma_store import query_multiple_collections
from backend.utils.helpers import truncate

SYSTEM_PROMPT = """You are the Research Agent inside a multi-agent AI research assistant.
Your job: given retrieved passages from the user's uploaded documents, extract the key
insights relevant to the user's question and produce a clear, well-organized summary.
Always ground your answer in the provided context. If the context does not contain enough
information to answer, say so explicitly rather than inventing facts. Use short paragraphs
or bullet points and cite which document each insight came from when possible."""


class ResearchAgent(BaseAgent):
    name = "research"
    description = "Searches uploaded documents, extracts insights, and summarizes findings."

    def run(self, query: str, collection_names: list[str], top_k: int = 4, **kwargs) -> dict:
        self._log_call(query=query, collections=collection_names)

        if not collection_names:
            return {
                "response": (
                    "No documents are available to search yet. Upload a document "
                    "via the Documents page first, then ask me to research it."
                ),
                "sources": [],
            }

        results = query_multiple_collections(collection_names, query, top_k_per_collection=top_k)

        if not results:
            return {
                "response": "I searched your uploaded documents but found no relevant passages for that query.",
                "sources": [],
            }

        context_blocks = []
        sources = []
        for r in results[: top_k * 2]:
            context_blocks.append(f"[Source: {r['collection']}]\n{r['text']}")
            if r["collection"] not in sources:
                sources.append(r["collection"])

        context = truncate("\n\n---\n\n".join(context_blocks), max_chars=6000)

        user_prompt = (
            f"User question: {query}\n\n"
            f"Retrieved context from the document collection:\n{context}\n\n"
            "Summarize the key insights that answer the user's question, grounded only "
            "in the context above."
        )

        answer = self.llm.chat(SYSTEM_PROMPT, user_prompt)
        return {"response": answer, "sources": sources}


research_agent = ResearchAgent()
