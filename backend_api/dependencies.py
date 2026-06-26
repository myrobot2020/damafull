import os
# Force HuggingFace to operate offline
os.environ["HF_HUB_OFFLINE"] = "1"

from functools import lru_cache
from .utils.debug import dbg

@lru_cache(maxsize=1)
def get_embed_model():
    """Singleton embedding model."""
    try:
        from sentence_transformers import SentenceTransformer
        dbg("H5", "dependencies.py", "Loading embedding model")
        return SentenceTransformer("all-MiniLM-L6-v2")
    except Exception as e:
        dbg("H1", "dependencies.py", "Failed to load model", {"error": str(e)})
        return None

@lru_cache(maxsize=1)
def get_reranker():
    """Singleton CrossEncoder reranker."""
    try:
        from sentence_transformers import CrossEncoder
        dbg("H5", "dependencies.py", "Loading reranker")
        return CrossEncoder("cross-encoder/ms-marco-MiniLM-L-6-v2")
    except Exception as e:
        dbg("H1", "dependencies.py", "Failed to load reranker", {"error": str(e)})
        return None
