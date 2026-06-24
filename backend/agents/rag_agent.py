"""
RAG (Retrieval-Augmented Generation) Agent.

Responsibilities (per spec):
  * Process PDFs, DOCX, TXT files (delegates extraction to services/document_loader)
  * Chunk documents (delegates to services/chunking)
  * Create embeddings + store them (delegates to vectorstore/chroma_store)
  * Retrieve relevant context for a query and produce a grounded answer

This agent owns the *ingestion* pipeline (`ingest_document`) as well as
single-document question answering (`run`). The Quiz agent reuses
`retrieve_context` to source material for generated questions.
"""
from backend.agents.base_agent import BaseAgent
from backend.services.document_loader import load_text_from_file
from backend.services.chunking import chunk_text
from backend.vectorstore.chroma_store import VectorStore
from backend.utils.helpers import slugify, truncate

SYSTEM_PROMPT = """You are the RAG Agent inside a multi-agent AI research assistant.
You answer questions strictly using the retrieved document context provided to you.
Be precise and concise. If the answer is not contained in the context, clearly say the
document does not contain that information instead of guessing."""


def make_collection_name(document_id: int, filename: str) -> str:
    return f"doc_{document_id}_{slugify(filename)}"[:128]


class RAGAgent(BaseAgent):
    name = "rag"
    description = "Ingests documents (PDF/DOCX/TXT), chunks + embeds them, and answers grounded questions."

    # ----------------------------------------------------------- ingest ----
    def ingest_document(self, filepath: str, document_id: int, filename: str) -> dict:
        self._log_call(filepath=filepath, document_id=document_id)

        text = load_text_from_file(filepath)
        if not text.strip():
            raise ValueError("No extractable text found in the document.")

        chunks = chunk_text(text)
        collection_name = make_collection_name(document_id, filename)
        store = VectorStore(collection_name)
        num_added = store.add_chunks(chunks, metadata={"document_id": document_id, "filename": filename})

        return {"collection_name": collection_name, "num_chunks": num_added, "char_count": len(text)}

    # ------------------------------------------------------- retrieval ----
    def retrieve_context(self, collection_name: str, query: str, top_k: int = 4) -> list[dict]:
        store = VectorStore(collection_name)
        return store.hybrid_query(query, top_k=top_k)

    # -------------------------------------------------------------- run ----
    def run(self, query: str, collection_name: str, top_k: int = 4, **kwargs) -> dict:
        self._log_call(query=query, collection_name=collection_name)

        results = self.retrieve_context(collection_name, query, top_k=top_k)
        if not results:
            return {
                "response": "I couldn't find relevant content in this document for your question.",
                "sources": [],
            }

        context = truncate("\n\n---\n\n".join(r["text"] for r in results), max_chars=6000)
        user_prompt = f"Document context:\n{context}\n\nQuestion: {query}\n\nAnswer using only the context above."
        answer = self.llm.chat(SYSTEM_PROMPT, user_prompt)
        return {"response": answer, "sources": [collection_name]}


rag_agent = RAGAgent()
