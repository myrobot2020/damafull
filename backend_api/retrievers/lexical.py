import re
from typing import List, Tuple
from ..models import Chunk, ItemDetail
from ..storage.items import get_merged_items, load_items
from ..utils.strings import tokenize_query, preview_text, STOPWORDS

def lexical_score(query: str, text: str) -> int:
    """Internal lexical scoring for re-ranking with ratio scaling."""
    q = (query or "").strip().lower()
    if not q or not text: return 0
    t = text.lower()
    score = 0
    if len(q) <= 60 and q in t:
        score += 100

    tokens = tokenize_query(q, STOPWORDS)
    if tokens:
        matched = sum(1 for tok in tokens if tok in t)
        ratio = matched / len(tokens)
        score += int(ratio * 30)
    return score

def retrieve_lexical(query: str, k: int, book: str = "all") -> List[Chunk]:
    items = load_items(book) if book != "all" else get_merged_items()
    scored: List[Tuple[int, str, str, ItemDetail]] = []

    for it in items:
        # Score sutta
        s_sutta = lexical_score(query, f"{it.suttaid}\n{it.sutta}")
        if s_sutta > 0:
            scored.append((s_sutta, it.suttaid, "sutta", it))
        # Score commentary
        if it.commentry:
            s_comm = lexical_score(query, f"{it.commentary_id}\n{it.commentry}")
            if s_comm > 0:
                scored.append((s_comm, it.suttaid, "commentary", it))

    # Higher score first, then stable ID sort
    scored.sort(key=lambda x: (-x[0], x[1]))

    out = []
    for score, sid, kind, it in scored[:k*3]:
        text = f"SUTTA:\n{it.sutta}" if kind == "sutta" else f"TEACHER COMMENTARY:\n{it.commentry}"
        out.append(Chunk(
            source="lexical_fallback",
            suttaid=it.suttaid,
            commentary_id=it.commentary_id,
            kind=kind,
            book=book if book != "all" else ("an3" if "AN 3" in it.suttaid else "an2" if "AN 2" in it.suttaid else "an1"),
            text=preview_text(text),
            distance=None
        ))
    return out[:k]
