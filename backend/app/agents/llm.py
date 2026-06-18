"""LLM provider factory — local-first, with optional cloud API fallback.

Default provider is Ollama (runs on the organization's own server, so no
employee data ever leaves the premises). Switching to a hosted OpenAI-compatible
API is a single environment variable, never a code change, and keys come only
from the environment.
"""
from __future__ import annotations

from app.config import settings


def get_llm(temperature: float = 0.0):
    """Return a LangChain chat model for the configured provider."""
    provider = settings.llm_provider.lower()

    if provider == "ollama":
        from langchain_ollama import ChatOllama

        return ChatOllama(
            model=settings.ollama_model,
            base_url=settings.ollama_base_url,
            temperature=temperature,
        )

    if provider in ("openai", "openrouter"):
        from langchain_openai import ChatOpenAI

        if provider == "openrouter":
            api_key = settings.openrouter_api_key
            base_url = settings.openrouter_base_url
            model = settings.openrouter_model
        else:
            api_key = settings.openai_api_key
            base_url = settings.openai_base_url
            model = settings.openai_model

        if not api_key:
            raise RuntimeError(
                f"LLM_PROVIDER={provider} but no API key is configured. "
                "Set the corresponding *_API_KEY environment variable."
            )

        return ChatOpenAI(
            model=model,
            api_key=api_key,
            base_url=base_url,
            temperature=temperature,
        )

    raise ValueError(f"Unsupported LLM_PROVIDER: {settings.llm_provider!r}")
