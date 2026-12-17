from langchain_openai import ChatOpenAI
from app.config import get_settings

PLACEHOLDER_KEYS = {"", "your_nvidia_api_key_here", "nvapi-your-key-here"}


def is_nvidia_key_configured() -> bool:
    settings = get_settings()
    key = (settings.NVIDIA_API_KEY or "").strip()
    return bool(key) and key not in PLACEHOLDER_KEYS


def create_nvidia_llm() -> ChatOpenAI:
    """Create a configured ChatOpenAI client targeting NVIDIA NIM."""
    settings = get_settings()
    return ChatOpenAI(
        model=settings.NVIDIA_MODEL,
        api_key=settings.NVIDIA_API_KEY or "not-configured",
        base_url=settings.NVIDIA_BASE_URL,
        temperature=settings.NVIDIA_TEMPERATURE,
    )
