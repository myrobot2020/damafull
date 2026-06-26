import requests
from ..settings import settings
from ..utils.debug import dbg

def ollama_chat(messages: list, temperature: float = 0, num_ctx: int = 8192, timeout: int = 300) -> str:
    url = f"{settings.OLLAMA_BASE_URL}/api/chat"
    payload = {
        "model": settings.OLLAMA_MODEL,
        "messages": messages,
        "stream": False,
        "options": {"temperature": temperature, "num_ctx": num_ctx},
    }

    try:
        resp = requests.post(url, json=payload, timeout=timeout)
        if resp.status_code != 200:
            dbg("H3", "llm_clients/ollama.py", "Ollama Error", {"status": resp.status_code, "text": resp.text[:200]})
            raise RuntimeError(f"Ollama returned {resp.status_code}")
        return resp.json().get("message", {}).get("content", "")
    except Exception as e:
        dbg("H3", "llm_clients/ollama.py", "Connection Failed", {"error": str(e)})
        raise
