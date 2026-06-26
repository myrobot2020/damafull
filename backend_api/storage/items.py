import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Set
from ..settings import settings
from ..models import ItemDetail
from ..utils.strings import normalize_suttaid_an1, normalize_suttaid_an2, normalize_commentary_id, construct_sc_url
from ..utils.debug import dbg

# We'll use a local cache for items to avoid repeated disk reads
_items_cache: Dict[str, List[ItemDetail]] = {}

def load_items(book: str = "an1") -> List[ItemDetail]:
    global _items_cache
    b = book.strip().lower()
    if b not in ("an1", "an2", "an3"):
        b = "an1"

    if b in _items_cache:
        return _items_cache[b]

    path_map = {
        "an1": settings.AN1_JSON,
        "an2": settings.AN2_JSON,
        "an3": settings.AN3_JSON
    }
    path = path_map[b]

    if not path.exists():
        dbg("H1", "storage/items.py:load_items", "JSON missing", {"book": b, "path": str(path)})
        return []

    try:
        raw = path.read_text(encoding="utf-8", errors="ignore")
        # For now, we'll assume a clean parse or reuse the lenient logic if needed.
        # Importing from an1_build_index for the complex parser if available.
        from .parsers import parse_json_lenient, extract_records_fallback
        try:
            data = parse_json_lenient(raw)
        except Exception:
            data = extract_records_fallback(raw)
    except Exception as e:
        dbg("H1", "storage/items.py:load_items", "Load failed", {"book": b, "error": str(e)})
        return []

    items: List[ItemDetail] = []
    if isinstance(data, list):
        for obj in data:
            if not isinstance(obj, dict): continue

            if b in ("an2", "an3"):
                sid = normalize_suttaid_an2(obj.get("sutta_id") or obj.get("suttaid"))
            else:
                sid = normalize_suttaid_an1(obj.get("suttaid"))

            sutta = str(obj.get("sutta") or "").strip()
            if not sid or not sutta: continue

            comm = str(obj.get("commentary") or obj.get("commentry") or "").strip()
            cid = normalize_commentary_id(obj.get("commentary_id") or "")
            if not cid and sid:
                cid = normalize_commentary_id("c" + sid)

            sc_id = str(obj.get("sc_id") or "").strip()
            if not sc_id:
                sc_id = sid.lower().replace(" ", "")
                if sc_id.startswith("an") and len(sc_id) > 2:
                    pass
                else:
                    sc_id = "an" + sc_id

            sc_url = str(obj.get("sc_url") or "").strip()
            if not sc_url:
                sc_url = "No link available"

            items.append(ItemDetail(
                suttaid=sid,
                sutta=sutta,
                commentry=comm,
                commentary_id=cid,
                sc_id=sc_id,
                sc_url=sc_url,
                sc_sutta=str(obj.get("sc_sutta") or "").strip(),
                aud_file=str(obj.get("aud_file") or "").strip(),
                aud_start_s=float(obj.get("aud_start_s") or 0.0),
                aud_end_s=float(obj.get("aud_end_s") or 0.0),
                chain=obj.get("chain") if isinstance(obj.get("chain"), dict) else None,
                sutta_name=str(obj.get("sutta_name") or obj.get("sutta_name_en") or "").strip()
            ))

    _items_cache[b] = items
    return items

def get_merged_items() -> List[ItemDetail]:
    seen: Set[str] = set()
    out: List[ItemDetail] = []
    for b in ("an1", "an2", "an3"):
        for it in load_items(b):
            if it.suttaid not in seen:
                out.append(it)
                seen.add(it.suttaid)
    return out

def find_item_by_suttaid(suttaid: str) -> Optional[ItemDetail]:
    want1 = normalize_suttaid_an1(suttaid)
    want2 = normalize_suttaid_an2(suttaid)
    for it in get_merged_items():
        if it.suttaid == want1 or it.suttaid == want2:
            return it
    return None

def find_item_by_commentary_id(commentary_id: str) -> Optional[ItemDetail]:
    want = normalize_commentary_id(commentary_id)
    for it in get_merged_items():
        if it.commentary_id == want:
            return it
    return None
