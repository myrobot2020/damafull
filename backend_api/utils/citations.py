import re
from typing import List, Set, Tuple
from ..models import Chunk
from .strings import normalize_suttaid_an1, normalize_commentary_id

CITE_RE = re.compile(r"\b(cAN|AN)\s*\d+(?:\.\d+)*\b", re.I)

def norm_an_ref(raw: str) -> str:
    m = re.search(r"(\d+(?:\.\d+)*)", str(raw or ""))
    return f"AN {m.group(1)}" if m else ""

def norm_can_ref(raw: str, fallback_suttaid: str = "") -> str:
    s = str(raw or "").strip()
    m = re.search(r"(\d+(?:\.\d+)*)", s)
    if not m and fallback_suttaid:
        m = re.search(r"(\d+(?:\.\d+)*)", str(fallback_suttaid))
    return f"cAN {m.group(1)}" if m else ""

def get_allowlists_from_chunks(chunks: List[Chunk]) -> Tuple[Set[str], Set[str]]:
    """Determine which citations are grounded in the retrieved context."""
    allowed_an: Set[str] = set()
    allowed_can: Set[str] = set()
    for c in chunks:
        k = (c.kind or "").strip().lower()
        if k == "sutta":
            r = norm_an_ref(c.suttaid)
            if r: allowed_an.add(r)
        elif k == "commentary":
            r = norm_can_ref(c.commentary_id, fallback_suttaid=c.suttaid)
            if r: allowed_can.add(r)
    return allowed_an, allowed_can

def get_illegal_citations(answer: str, allowed_an: Set[str], allowed_can: Set[str]) -> List[str]:
    """Find citations in the LLM answer that aren't in the allowlist."""
    bad: List[str] = []
    for m in CITE_RE.finditer(str(answer or "")):
        raw = m.group(0)
        if raw.lower().startswith("can"):
            ref = norm_can_ref(raw)
            if ref and ref not in allowed_can:
                bad.append(ref)
        else:
            ref = norm_an_ref(raw)
            if ref and ref not in allowed_an:
                bad.append(ref)
    return list(dict.fromkeys(bad))
