"""Embedding service using Google GenAI models for semantic RAG."""

import logging
import os
import asyncio
from dotenv import load_dotenv
from google import genai
from google.genai import types
from app.config import get_settings

logger = logging.getLogger("agentops.embeddings")

PRIMARY_EMBEDDING_MODEL = "gemini-embedding-001"
FALLBACK_EMBEDDING_MODEL = "gemini-embedding-2"
EMBEDDING_DIMENSION = 768


def get_genai_client() -> genai.Client:
    """Get initialized Google GenAI client with key fallback."""
    settings = get_settings()
    api_key = settings.GOOGLE_API_KEY or os.getenv("GOOGLE_API_KEY")
    if not api_key:
        load_dotenv("backend/.env")
        load_dotenv(".env")
        api_key = os.getenv("GOOGLE_API_KEY")
    return genai.Client(api_key=api_key)


def _embed_sync(texts: list[str], model: str) -> list[list[float]]:
    """Synchronous batch embedding call."""
    client = get_genai_client()
    config = types.EmbedContentConfig(output_dimensionality=EMBEDDING_DIMENSION)
    embeddings = []
    
    # Process individually or in small batches to preserve stability
    for text in texts:
        clean_text = text.strip() if text else "empty"
        if not clean_text:
            clean_text = "empty"
        res = client.models.embed_content(
            model=model,
            contents=clean_text,
            config=config,
        )
        if hasattr(res, "embedding") and res.embedding:
            vec = list(res.embedding.values)
        elif hasattr(res, "embeddings") and res.embeddings:
            vec = list(res.embeddings[0].values)
        else:
            raise RuntimeError(f"Unexpected embedding response structure from {model}")
        
        if len(vec) != EMBEDDING_DIMENSION:
            raise ValueError(f"Expected embedding dim {EMBEDDING_DIMENSION}, got {len(vec)}")
        embeddings.append(vec)
        
    return embeddings


async def generate_embeddings(texts: list[str]) -> list[list[float]]:
    """Generate 768-dimensional embeddings for a list of texts with automatic model failover."""
    if not texts:
        return []

    # Try primary embedding model first
    try:
        return await asyncio.to_thread(_embed_sync, texts, PRIMARY_EMBEDDING_MODEL)
    except Exception as exc:
        logger.warning(
            "Primary embedding model %s failed: %s. Falling back to %s",
            PRIMARY_EMBEDDING_MODEL, exc, FALLBACK_EMBEDDING_MODEL
        )

    # Try fallback model
    try:
        return await asyncio.to_thread(_embed_sync, texts, FALLBACK_EMBEDDING_MODEL)
    except Exception as exc2:
        logger.error("Fallback embedding model %s also failed: %s", FALLBACK_EMBEDDING_MODEL, exc2)
        raise RuntimeError(f"Embedding generation failed across all models: {exc2}") from exc2


async def generate_embedding(text: str) -> list[float]:
    """Generate 768-dimensional embedding for a single text."""
    results = await generate_embeddings([text])
    return results[0]
