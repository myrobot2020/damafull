import zlib
from typing import Annotated, Optional
from fastapi import Header, HTTPException, Request
from dataclasses import dataclass
from pathlib import Path
import sys

# Ensure root is in path to import dama_fb and dama_diy
ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.append(str(ROOT_DIR))

import dama_firebase_auth as dama_fb
import dama_diy_auth as dama_diy

@dataclass
class AuthCtx:
    firebase_uid: Optional[str] = None
    diy_user_id: Optional[int] = None

def require_api_user(request: Request, authorization: Annotated[Optional[str], Header()] = None) -> AuthCtx:
    """Port of the original _require_api_user logic."""
    if dama_fb.firebase_enabled():
        if not authorization or not authorization.strip().lower().startswith("bearer "):
            raise HTTPException(status_code=401, detail="Authorization Bearer token required")
        tok = authorization.split(" ", 1)[1].strip()
        try:
            return AuthCtx(firebase_uid=dama_fb.verify_id_token(tok))
        except Exception as e:
            raise HTTPException(status_code=401, detail=f"Invalid or expired token: {e}") from e

    if dama_diy.diy_auth_enabled() and not dama_fb.firebase_enabled():
        uid = request.session.get("uid")
        if uid is None:
            raise HTTPException(status_code=401, detail="Not logged in")
        return AuthCtx(diy_user_id=int(uid))

    return AuthCtx()

def fallback_diy_id_for_firebase_uid(uid: str) -> int:
    """Stable positive 31-bit integer id from uid for per-user local storage."""
    u = (uid or "").strip().encode("utf-8", errors="ignore")
    return int(zlib.crc32(u) & 0x7FFFFFFF)

def is_firestore_unavailable(e: Exception) -> bool:
    s = str(e or "")
    return ("firestore.googleapis.com" in s) or ("SERVICE_DISABLED" in s) or ("PermissionDenied" in s)
