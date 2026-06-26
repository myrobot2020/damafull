import chromadb
import re
import time
import asyncio
import hashlib
from chromadb.config import Settings
from typing import Any, Dict, List, Optional
from ..settings import settings
from ..models import Chunk
from ..utils.debug import dbg
from ..utils.strings import tokenize_query, STOPWORDS

_client_cache: Dict[str, chromadb.PersistentClient] = {}
_collection_cache: Dict[str, Any] = {}

# Pre-compiled patterns for boost phrases
BOOST_PHRASES = {
    "thorough attention": "thorough attention",
    "yoniso": "Yoniso",
    "manasikara": "Manasikara",
    "feature of beauty": "feature of beauty",
    "subha-nimitta": "Subha-nimitta",
    "oyster": "oysters",
    "pool of water": "pool of water"
}

def get_collection(book: str = "an1"):
    """
    Retrieves a Chroma collection, validating existence of the index directory.
    Raises FileNotFoundError if the index is missing.
    """
    b = book.strip().lower()
    if b not in settings.CHROMA_COLLECTIONS: b = "an1"

    if b in _collection_cache:
        return _collection_cache[b]

    path_map = {
        "an1": settings.CHROMA_AN1_DIR,
        "an2": settings.CHROMA_AN2_DIR,
        "an3": settings.CHROMA_AN3_DIR
    }
    pdir = path_map.get(b)
    col_name = settings.CHROMA_COLLECTIONS.get(b)

    if not pdir or not pdir.exists():
        msg = f"Index directory missing for {b}: {pdir}"
        dbg("H1", "chroma.py", msg)
        raise FileNotFoundError(msg)

    pdir_str = str(pdir)
    if pdir_str not in _client_cache:
        try:
            _client_cache[pdir_str] = chromadb.PersistentClient(
                path=pdir_str,
                settings=Settings(anonymized_telemetry=False)
            )
        except Exception as e:
            dbg("H1", "chroma.py", f"Failed to init Chroma client at {pdir_str}", {"error": str(e)})
            raise RuntimeError(f"Chroma init failed for {pdir_str}") from e

    client = _client_cache[pdir_str]
    try:
        col = client.get_collection(col_name)
        _collection_cache[b] = col
        return col
    except Exception as e:
        dbg("H1", "chroma.py", f"Collection {col_name} not found in {pdir_str}", {"error": str(e)})
        raise ValueError(f"Collection {col_name} missing from {pdir_str}") from e

def lexical_score_local(query: str, text: str) -> float:
    """
    Unified scoring combining exact phrase match and token ratio.
    Returns a score where 100+ represents a strong phrase match.
    """
    q = (query or "").strip().lower()
    if not q or not text: return 0.0
    t = text.lower()
    score = 0.0

    # Exact phrase boost
    if len(q) <= 60 and q in t:
        score += 100.0

    # Token ratio boost with ratio scaling
    tokens = tokenize_query(q, STOPWORDS)
    if tokens:
        matched = sum(1 for tok in tokens if tok in t)
        ratio = matched / len(tokens)
        score += (ratio * 50.0)

    return score

def _get_boost_terms(query: str) -> list[str]:
    ql = (query or "").lower()
    out = []
    for pat, term in BOOST_PHRASES.items():
        if pat in ql: out.append(term)
    if any(x in ql for x in ("smell", "scent", "odor", "fragrance")):
        out.append("scent")
    for w in ("sound", "touch", "taste"):
        if w in ql: out.append(w)
    if "pool" in ql and "water" in ql:
        out.append("pool of water")
    return list(dict.fromkeys(out))

def retrieve_chroma_single_book(
    query: str,
    k: int,
    book: str,
    embed_model: Any = None,
    q_emb: list[float] = None
) -> list[Chunk]:
    """
    Performs hybrid search on a single collection.
    """
    start_t = time.time()

    if embed_model is None and q_emb is None:
        dbg("H2", "chroma.py", "No embedding model provided")
        return []

    try:
        col = get_collection(book)
    except (FileNotFoundError, ValueError, RuntimeError) as e:
        dbg("H1", "chroma.py", f"Collection retrieval failed for {book}", {"error": str(e)})
        return []

    # Embedding reuse
    if q_emb is None:
        try:
            q_emb = embed_model.encode([query])[0].tolist()
        except Exception as e:
            dbg("H1", "chroma.py", f"Embedding failed for {book}", {"error": str(e)})
            return []

    # 1. Vector Search
    n_candidates = max(k * 5, 20)
    try:
        results = col.query(
            query_embeddings=[q_emb],
            n_results=n_candidates,
            include=["documents", "metadatas", "distances"]
        )
    except Exception as e:
        dbg("H1", "chroma.py", f"Vector query failed for {book}", {"error": str(e)})
        results = {}

    # Store results in a dict to deduplicate with Lexical hits
    # Key: (suttaid, kind, content_hash)
    out_dict: Dict[tuple, Chunk] = {}

    docs = results.get("documents", [[]])[0]
    metas = results.get("metadatas", [[]])[0]
    dists = results.get("distances", [[]])[0]

    max_dist = getattr(settings, "MAX_COSINE_DISTANCE", 0.8)

    for doc, meta, dist in zip(docs, metas, dists):
        d_val = float(dist) if dist is not None else 1.0
        if d_val > max_dist:
            continue

        m = meta if isinstance(meta, dict) else {}
        sid = str(m.get("suttaid") or "").strip()
        cid = str(m.get("commentary_id") or "").strip()
        kind = str(m.get("kind") or "").strip().lower()

        # Robust kind inference
        if not kind or kind == "unknown":
            if "TEACHER COMMENTARY:" in str(doc):
                kind = "commentary"
            elif cid and not sid:
                kind = "commentary"
            else:
                kind = "sutta"

        content_hash = hashlib.md5(str(doc).encode()).hexdigest()
        key = (sid, kind, content_hash)

        out_dict[key] = Chunk(
            source=str(m.get("source", "chroma-vector")),
            suttaid=sid,
            commentary_id=cid,
            kind=kind,
            book=book,
            distance=d_val,
            text=str(doc)
        )

    # 2. Optimized Lexical Boost ($or query)
    phrase = (query or "").strip().lower()
    lex_terms = []
    if phrase and len(phrase) <= 60 and len(phrase.split()) >= 2:
        lex_terms.append(phrase)
    lex_terms.extend(tokenize_query(query, STOPWORDS))
    boost_terms = _get_boost_terms(query)

    all_lex = list(dict.fromkeys([*boost_terms, *lex_terms]))[:15]
    if all_lex:
        try:
            # Single round trip using $or for all terms
            where_doc = {"$or": [{"$contains": t} for t in all_lex]}
            got = col.get(
                where_document=where_doc,
                include=["documents", "metadatas"],
                limit=max(20, k * 2)
            )
            g_docs = got.get("documents", [])
            g_metas = got.get("metadatas", [])

            for g_doc, g_meta in zip(g_docs, g_metas):
                gm = g_meta if isinstance(g_meta, dict) else {}
                gsid = str(gm.get("suttaid") or "").strip()
                gcid = str(gm.get("commentary_id") or "").strip()
                gkind = str(gm.get("kind") or "").strip().lower()

                if not gkind or gkind == "unknown":
                    if "TEACHER COMMENTARY:" in str(g_doc): gkind = "commentary"
                    elif gcid and not gsid: gkind = "commentary"
                    else: gkind = "sutta"

                g_hash = hashlib.md5(str(g_doc).encode()).hexdigest()
                gkey = (gsid, gkind, g_hash)

                if gkey not in out_dict:
                    out_dict[gkey] = Chunk(
                        source=str(gm.get("source", "chroma-lexical")),
                        suttaid=gsid,
                        commentary_id=gcid,
                        kind=gkind,
                        book=book,
                        distance=None,
                        text=str(g_doc)
                    )
        except Exception as e:
            dbg("H1", "chroma.py", f"Lexical boost failed for {book}", {"error": str(e)})

    # 3. Normalized Re-ranking
    # Scoring: Distance is 0.0 to 1.0 (lower is better)
    # Lexical is 0.0 to 150.0 (higher is better)
    # Normalized score = (Lexical / 150.0) + (1.0 - Distance)
    # Range: 0.0 to 2.0

    final_list = list(out_dict.values())

    def get_sort_key(c: Chunk):
        lex = lexical_score_local(query, c.text)
        dist = c.distance if c.distance is not None else 1.0
        # Lexical score of 100+ is a strong signal, boost it
        norm_lex = lex / 150.0
        norm_dist = 1.0 - dist
        return -(norm_lex + norm_dist)

    final_list.sort(key=get_sort_key)

    duration = time.time() - start_t
    if duration > settings.dict().get("SLOW_QUERY_THRESHOLD", 0.5):
        dbg("H4", "chroma.py", f"Slow search in {book}: {duration:.2f}s")

    return final_list[:k]

def retrieve_chroma(query: str, k: int, book: str, embed_model: Any = None, q_emb: list[float] = None) -> list[Chunk]:
    return retrieve_chroma_single_book(query, k, book, embed_model, q_emb)
