import json
import time
from pathlib import Path
from typing import Any, Dict, Optional
from ..settings import settings

DEBUG_LOG_PATH = settings.DATA_DIR / "debug-655121.log"

def dbg(hypothesis_id: str, location: str, message: str, data: Optional[Dict[str, Any]] = None, run_id: str = "lang-v2") -> None:
    """Generic debug logging to NDJSON."""
    try:
        payload = {
            "sessionId": "655121",
            "runId": run_id,
            "hypothesisId": hypothesis_id,
            "location": location,
            "message": message,
            "data": data or {},
            "timestamp": int(time.time() * 1000),
        }
        with DEBUG_LOG_PATH.open("a", encoding="utf-8") as f:
            f.write(json.dumps(payload, ensure_ascii=False) + "\n")
    except Exception:
        pass

def dbg721082(hypothesis_id: str, location: str, message: str, data: Optional[Dict[str, Any]] = None, run_id: str = "lang-v2") -> None:
    """Session-specific debug logging (no secrets)."""
    try:
        payload = {
            "sessionId": "721082",
            "runId": run_id,
            "hypothesisId": hypothesis_id,
            "location": location,
            "message": message,
            "data": data or {},
            "timestamp": int(time.time() * 1000),
        }
        p = settings.DATA_DIR / ".cursor" / "debug-721082.log"
        p.parent.mkdir(parents=True, exist_ok=True)
        with p.open("a", encoding="utf-8") as f:
            f.write(json.dumps(payload, ensure_ascii=False) + "\n")
    except Exception:
        pass
