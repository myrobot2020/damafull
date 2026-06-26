import re
import hashlib
from typing import List, Set, Tuple
from ..models import Chunk

def get_chunk_key(c: Chunk) -> tuple:
    """Stable key for deduplication based on ID, kind and content hash."""
    h = hashlib.md5(c.text.encode()).hexdigest()
    return (c.suttaid, c.kind, h)

def dedupe_chunks(chunks: List[Chunk]) -> List[Chunk]:
    seen = set()
    out = []
    for c in chunks:
        key = get_chunk_key(c)
        if key not in seen:
            seen.add(key)
            out.append(c)
    return out

def inject_pair_both_ways(top: List[Chunk], pool: List[Chunk], cap: int = 14) -> List[Chunk]:
    """
    If we have a sutta, pull its commentary (and vice versa) from the candidate pool.
    This is essential for the 'Lang' ecosystem to provide complete context.
    """
    merged = dedupe_chunks(list(top))

    # Two passes to capture cross-references if they exist
    for _ in range(2):
        sids = {c.suttaid for c in merged if c.suttaid}
        # Build lookup for what we already have
        have = {(c.suttaid, (c.kind or "").lower()) for c in merged if c.suttaid}

        for sid in sids:
            for kind_need in ("commentary", "sutta"):
                if (sid, kind_need) in have: continue

                # Look for the missing half in the wider pool
                for c in pool:
                    if c.suttaid == sid and (c.kind or "").lower() == kind_need:
                        merged.append(c)
                        # Mark as added so we don't try to add it again in this pass
                        have.add((sid, kind_need))
                        break
        merged = dedupe_chunks(merged)

    return merged[:cap]

def extract_body_from_chunk(text: str, kind: str) -> str:
    """Removes the 'SUTTA:' or 'TEACHER COMMENTARY:' headers for cleaner LLM context."""
    t = str(text or "")
    k = str(kind or "").strip().lower()
    if k == "commentary":
        for head in ["TEACHER COMMENTARY:\n", "TEACHER COMMENTARY:"]:
            if head in t:
                return t.split(head, 1)[1].strip()
    else:
        for head in ["SUTTA:\n", "SUTTA:"]:
            if head in t:
                return t.split(head, 1)[1].strip()
    return t.strip()

def vertex_quota_pick(sorted_chunks: List[Chunk], k: int) -> List[Chunk]:
    """
    Ensures a fair representation of results across different books (an1/an2/an3).
    Useful when 'all' is searched to prevent one book from dominating.
    """
    if k <= 0 or not sorted_chunks:
        return []

    # Map chunks to books
    books_present = sorted(
        {c.book for c in sorted_chunks if c.book in ("an1", "an2", "an3")}
    )
    if not books_present:
        return sorted_chunks[:k]

    n = len(books_present)
    base, rem = divmod(k, n)
    quota = {b: base for b in books_present}
    for i in range(rem):
        quota[books_present[i]] += 1

    picked = []
    seen = set()

    # First pass: try to fill quotas from the best-scored results
    for c in sorted_chunks:
        if len(picked) >= k: break
        b = c.book if c.book in quota else books_present[0]
        key = get_chunk_key(c)
        if key in seen: continue

        if quota.get(b, 0) > 0:
            picked.append(c)
            seen.add(key)
            quota[b] -= 1

    # Second pass: fill any remaining slots from the top scores (ignoring quota)
    if len(picked) < k:
        for c in sorted_chunks:
            if len(picked) >= k: break
            key = get_chunk_key(c)
            if key not in seen:
                picked.append(c)
                seen.add(key)

    return picked[:k]
