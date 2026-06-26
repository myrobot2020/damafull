import json
import re
from typing import Any, List, Dict

def parse_json_lenient(raw: str) -> Any:
    """Lenient JSON parser that handles common issues in the sutta exports."""
    try:
        return json.loads(raw)
    except Exception:
        pass

    s = raw.lstrip("\ufeff")
    # Remove non-printable control characters
    s = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", s)

    # Common comma fixes for trailing commas or missing ones between objects
    s = re.sub(r'("sutta"\s*:\s*"(?:[^"\\\\]|\\\\.)*")(\s*\n\s*"commentry"\s*:)', r"\1,\2", s)
    s = re.sub(r'("sutta"\s*:\s*"(?:[^"\\\\]|\\\\.)*")(\s*\n\s*"commentary_id"\s*:)', r"\1,\2", s)
    s = re.sub(r'("commentary_id"\s*:\s*"(?:[^"\\\\]|\\\\.)*")(\s*\n\s*"commentary"\s*:)', r"\1,\2", s)
    s = re.sub(r'("sutta"\s*:\s*"(?:[^"\\\\]|\\\\.)*")(\s*\n\s*"commentary"\s*:)', r"\1,\2", s)
    s = re.sub(r",(\s*[}\]])", r"\1", s)

    return json.loads(s)

def extract_records_fallback(raw: str) -> List[Dict[str, Any]]:
    """Manual regex-based extraction for severely malformed JSON files."""
    records: List[Dict[str, Any]] = []
    cur: Dict[str, Any] = {}
    mode = None

    def flush():
        nonlocal cur, mode
        sid = str(cur.get("suttaid") or "").strip()
        sutta = str(cur.get("sutta") or "").strip()
        comm = str(cur.get("commentary") or cur.get("commentry") or "").strip()
        if sid and (sutta or comm):
            records.append({
                "suttaid": sid,
                "sutta": sutta,
                "commentary": comm,
                "commentary_id": cur.get("commentary_id", "").strip(),
                "sc_id": cur.get("sc_id", "").strip(),
                "sc_url": cur.get("sc_url", "").strip(),
                "aud_file": cur.get("aud_file", "").strip(),
                "aud_start_s": cur.get("aud_start_s", ""),
                "aud_end_s": cur.get("aud_end_s", ""),
                "chain": cur.get("chain")
            })
        cur = {}
        mode = None

    def unquote(s: str) -> str:
        s = (s or "").strip().rstrip(",")
        if s.startswith('"') and s.endswith('"') and len(s) >= 2:
            return s[1:-1]
        return s

    for line in (raw or "").splitlines():
        ln = line.strip()
        if not ln: continue

        if '"suttaid"' in ln or '"sutta_id"' in ln:
            flush()
            m = re.search(r'"sutta_?id"\s*:\s*"([^"]+)"', ln)
            if m: cur["suttaid"] = m.group(1)
            continue

        if '"sutta"' in ln:
            m = re.search(r'"sutta"\s*:\s*"(.*)"\s*,?\s*$', ln)
            if m:
                cur["sutta"] = m.group(1)
                mode = "sutta"
            continue

        if '"commentary"' in ln or '"commentry"' in ln:
            m = re.search(r'"commentary?"\s*:\s*"(.*)"\s*,?\s*$', ln)
            if m:
                cur["commentary"] = m.group(1)
                mode = "commentary"
            continue

        if mode == "sutta":
            cur["sutta"] = (cur.get("sutta") or "") + "\n" + unquote(ln)
        elif mode == "commentary":
            cur["commentary"] = (cur.get("commentary") or "") + "\n" + unquote(ln)

    flush()
    return records
