from langchain_groq import ChatGroq
from langchain_google_genai import ChatGoogleGenerativeAI
from core.config import (
    GROQ_API_KEY, GOOGLE_API_KEY,
    GROQ_LARGE_MODEL, GROQ_SMALL_MODEL, GEMINI_MODEL
)


def get_large_llm(provider: str = "groq"):
    """Complex reasoning — Extractor, Owner Resolver, Monitor."""
    if provider == "groq":
        return ChatGroq(
            api_key=GROQ_API_KEY,
            model=GROQ_LARGE_MODEL,
            temperature=0.1,
            max_tokens=2048,
        )
    return ChatGoogleGenerativeAI(
        google_api_key=GOOGLE_API_KEY,
        model=GEMINI_MODEL,
        temperature=0.1,
    )


def get_small_llm(provider: str = "groq"):
    """Simple classification — Task Creator, Comms Agent."""
    if provider == "groq":
        return ChatGroq(
            api_key=GROQ_API_KEY,
            model=GROQ_SMALL_MODEL,
            temperature=0.1,
            max_tokens=1024,
        )
    return ChatGoogleGenerativeAI(
        google_api_key=GOOGLE_API_KEY,
        model=GEMINI_MODEL,
        temperature=0.1,
    )


def get_model_name(provider: str = "groq", size: str = "large") -> str:
    """Helper to get model name string without touching the LLM object."""
    if provider == "groq":
        return GROQ_LARGE_MODEL if size == "large" else GROQ_SMALL_MODEL
    return GEMINI_MODEL