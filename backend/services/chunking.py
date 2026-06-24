"""
Chunking service.

Splits long document text into overlapping chunks suitable for embedding
and retrieval. Uses LangChain's RecursiveCharacterTextSplitter, which
splits on a hierarchy of separators (paragraphs -> sentences -> words) so
chunks stay semantically coherent instead of cutting mid-sentence.
"""
from langchain_text_splitters import RecursiveCharacterTextSplitter


def chunk_text(text: str, chunk_size: int = 1000, chunk_overlap: int = 150) -> list[str]:
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        separators=["\n\n", "\n", ". ", " ", ""],
    )
    chunks = splitter.split_text(text)
    return [c.strip() for c in chunks if c.strip()]
