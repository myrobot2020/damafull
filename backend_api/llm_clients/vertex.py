import os
from typing import Optional
from ..utils.debug import dbg
from ..settings import settings

_vertex_inited = False

def _ensure_init():
    global _vertex_inited
    if _vertex_inited: return
    import vertexai
    vertexai.init(project=settings.GOOGLE_CLOUD_PROJECT, location=settings.GOOGLE_CLOUD_REGION)
    _vertex_inited = True

def vertex_chat(messages: list, temperature: float = 0.2, max_tokens: int = 2048) -> str:
    """Gemini-based chat client."""
    from vertexai.generative_models import GenerativeModel
    _ensure_init()

    # Porting from an1_vertex_core logic
    model_name = os.environ.get("DAMA_VERTEX_MODEL", "gemini-1.5-flash")
    gm = GenerativeModel(model_name)

    # Convert messages list to a single prompt string if using basic generate_content
    # or use the ChatSession if preferred.
    prompt_parts = []
    for m in messages:
        role = "[SYSTEM]" if m["role"] == "system" else "[USER]"
        prompt_parts.append(f"{role}\n{m['content']}")

    full_prompt = "\n\n".join(prompt_parts)

    try:
        resp = gm.generate_content(
            full_prompt,
            generation_config={
                "temperature": temperature,
                "max_output_tokens": max_tokens,
            }
        )
        return (getattr(resp, "text", None) or "").strip()
    except Exception as e:
        dbg("H3", "llm_clients/vertex.py", "Vertex Error", {"error": str(e)})
        raise
