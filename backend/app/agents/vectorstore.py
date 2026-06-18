"""FAISS vector store over the HR policy manual, using local embeddings.

Embeddings are computed locally with a sentence-transformers model, so policy
retrieval works fully offline / on-premise.
"""
from __future__ import annotations

import os

from app.config import settings

_POLICY_PATH = os.path.join(os.path.dirname(__file__), "..", "seed", "hr_policy.txt")
_vectorstore = None  # process-level cache


def _get_embeddings():
    from langchain_huggingface import HuggingFaceEmbeddings

    return HuggingFaceEmbeddings(model_name=settings.embedding_model)


def _split_policy(text: str):
    """Chunk the policy text so retrieval returns focused, citable passages."""
    from langchain.docstore.document import Document
    from langchain.text_splitter import RecursiveCharacterTextSplitter

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=900, chunk_overlap=120, separators=["\n\n", "\n", ". ", " "]
    )
    chunks = splitter.split_text(text)
    return [
        Document(page_content=c, metadata={"source": "HR Policy Manual", "chunk": i})
        for i, c in enumerate(chunks)
    ]


def build_or_load_index(force: bool = False):
    """Load the FAISS index from disk, or build it from the policy manual."""
    global _vectorstore
    if _vectorstore is not None and not force:
        return _vectorstore

    from langchain_community.vectorstores import FAISS

    embeddings = _get_embeddings()
    index_dir = settings.faiss_index_dir
    faiss_file = os.path.join(index_dir, "index.faiss")

    if not force and os.path.isfile(faiss_file):
        _vectorstore = FAISS.load_local(
            index_dir, embeddings, allow_dangerous_deserialization=True
        )
        return _vectorstore

    with open(_POLICY_PATH, encoding="utf-8") as f:
        policy_text = f.read()
    docs = _split_policy(policy_text)
    _vectorstore = FAISS.from_documents(docs, embeddings)
    os.makedirs(index_dir, exist_ok=True)
    _vectorstore.save_local(index_dir)
    return _vectorstore


def get_retriever(k: int = 4):
    return build_or_load_index().as_retriever(search_kwargs={"k": k})
