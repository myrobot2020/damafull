import asyncio
import re
from typing import List, Any
from .chroma import lexical_score_local, get_collection
from .lexical import retrieve_lexical
from .lance import retrieve_lance
from .system import retrieve_system_context
from ..models import Chunk
from ..utils.processing import dedupe_chunks, inject_pair_both_ways, vertex_quota_pick
from ..utils.debug import dbg
from ..dependencies import get_reranker
from ..utils.citations import norm_an_ref

class IndexMissingError(Exception):
    """Raised when one or more requested Chroma collections are missing."""
    pass

def classify_query_epistemic_layers(query: str) -> List[str]:
    q_lower = query.lower()
    # Explicit query intent triggers Layer 2
    modern_triggers = [
        "modern", "psychology", "science comparison", "today",
        "coding", "software", "technology", "tech-knowledge", "physics", "computer",
        "coral", "kovilara", "metaphor", "parable", "story", "talk"
    ]
    if any(trigger in q_lower for trigger in modern_triggers):
        return ["canonical", "commentary", "derivative", "study_aid"]
    return ["canonical", "commentary", "study_aid"]

def score_chunk_epistemic(c: Chunk, query: str, boost_weight: float = 1.0) -> float:
    lex = lexical_score_local(query, c.text)
    dist = c.distance if c.distance is not None else 1.0
    norm_lex = (lex / 150.0) * boost_weight
    norm_dist = 1.0 - dist
    
    # Check if this is a lexical fallback chunk (manually boosted distance = 0.1)
    if abs(dist - 0.1) < 1e-5:
        return 0.9 * norm_lex + 0.1 * norm_dist
    
    layer = (getattr(c, "epistemic_layer", None) or "derivative").lower()
    if layer == "canonical":
        # Layer 0: BM25 primary (70%) + Vector secondary (30%)
        return 0.7 * norm_lex + 0.3 * norm_dist
    elif layer == "commentary":
        # Layer 1: Vector primary (70%) + BM25 secondary (30%)
        return 0.3 * norm_lex + 0.7 * norm_dist
    elif layer == "derivative":
        # Layer 2: Vector only, low weight
        return 0.1 * norm_dist
    else:
        # Other/Study Aid (mcq, chain)
        return 0.2 * norm_lex + 0.5 * norm_dist

def filter_declutter(chunks: List[Chunk], max_per_sutta: int = 2) -> List[Chunk]:
    counts = {}
    decluttered = []
    for c in chunks:
        sid = (c.suttaid or "").strip()
        if not sid:
            decluttered.append(c)
            continue
        cnt = counts.get(sid, 0)
        if cnt < max_per_sutta:
            counts[sid] = cnt + 1
            decluttered.append(c)
    return decluttered

def filter_source_isolation(chunks: List[Chunk], query: str) -> List[Chunk]:
    m = re.search(r"\b(?:c?AN)\s*(\d+(?:\.\d+)*)\b", query, re.I)
    if not m:
        return chunks
    target_sutta = f"AN {m.group(1)}"
    
    # Check if there is any strong direct match for target_sutta
    has_direct_match = any(c.suttaid and norm_an_ref(c.suttaid) == target_sutta for c in chunks)
    if has_direct_match:
        # Filter pool to strictly keep only target_sutta chunks
        isolated = [c for c in chunks if c.suttaid and norm_an_ref(c.suttaid) == target_sutta]
        dbg("H2", "router.py", f"Source Isolation triggered for {target_sutta}. Isolated {len(isolated)} chunks.")
        return isolated
    return chunks

async def retrieve_hybrid(query: str, k: int, book: str = "all", embed_model: Any = None) -> List[Chunk]:
    """
    Routes query to LanceDB ONLY as per user request.
    """
    # Monolith fetches MANY candidates for re-ranking
    k_per_book = 200
    candidates: List[Chunk] = []

    # 1. Epistemic Classification BEFORE retrieval
    allowed_layers = classify_query_epistemic_layers(query)
    dbg("H2", "router.py", f"Epistemic Classifier allowed layers for '{query}': {allowed_layers}")

    # 1.5 System Context Fetch
    candidates.extend(retrieve_system_context(query))

    # 2. Vector Search (LanceDB ONLY)
    if embed_model:
        try:
            q_emb = await asyncio.to_thread(embed_model.encode, [query])
            q_emb = q_emb[0].tolist()

            # Using LanceDB (damadev knowledge)
            candidates.extend(await asyncio.to_thread(
                retrieve_lance,
                query=query,
                k=k_per_book,
                q_emb=q_emb,
                allowed_layers=allowed_layers
            ))

        except Exception as e:
            dbg("H2", "router.py", "LanceDB search failed", {"error": str(e)})

    # 3. Initial Dedupe & Source Isolation
    pool = dedupe_chunks(candidates)
    pool = filter_source_isolation(pool, query)

    # 4. Stratified Epistemic Reranking / Sorting
    pool.sort(key=lambda c: -score_chunk_epistemic(c, query))

    # 5. Sutta ID De-clustering before Reranker (max 2 per Sutta ID)
    pool = filter_declutter(pool, max_per_sutta=2)

    # Take top N for the heavy Reranker
    rerank_pool = pool[:max(k * 4, 20)]

    # 6. CROSS-ENCODER RERANKER
    if len(rerank_pool) > k:
        try:
            reranker = get_reranker()
            if reranker:
                 pairs = [[query, c.text] for c in rerank_pool]
                 scores = reranker.predict(pairs)
                 
                 from ..rag import load_rag_config
                 cfg = load_rag_config()
                 boost_weight = cfg["retrieval"].get("lexical_boost_weight", 1.0)
                 
                 scored_pairs = []
                 for c, ce_score in zip(rerank_pool, scores):
                     ep_score = score_chunk_epistemic(c, query, boost_weight)
                     # Hybrid score: CE Score + 5.0 * Epistemic Score
                     hybrid_score = ce_score + (ep_score * 5.0)
                     scored_pairs.append((c, hybrid_score))
                     
                 scored_pairs.sort(key=lambda x: -x[1])
                 rerank_pool = [c for c, _ in scored_pairs]
        except Exception as e:
            dbg("H2", "router.py", "Reranker failed", {"error": str(e)})

    # 7. Final De-clustering post-Reranker & Pair Injection
    rerank_pool = filter_declutter(rerank_pool, max_per_sutta=2)
    seeded = vertex_quota_pick(rerank_pool, k)
    final = inject_pair_both_ways(seeded, pool, cap=14)

    return final
