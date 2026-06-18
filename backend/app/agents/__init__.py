"""Agentic layer: LLM provider factory, retrieval and the tool-using orchestrator.

All heavy ML imports (langchain, faiss, sentence-transformers) live inside
functions so the rest of the app — and the test-suite — can import without them.
"""
