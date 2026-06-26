from ..settings import settings
from .ollama import ollama_chat
from .vertex import vertex_chat  # We'll create this next

def get_llm_client():
    provider = settings.DAMA_LLM.lower()
    if provider in ("vertex", "gemini", "gcp"):
        return vertex_chat
    return ollama_chat
