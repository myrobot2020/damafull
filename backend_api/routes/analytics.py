import sys
from pathlib import Path
from typing import Annotated, Optional
from fastapi import APIRouter, Request, Header, HTTPException

# Ensure root is in path
ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.append(str(ROOT_DIR))

from ..models import FeedbackRequest, PedagogyEventIn
from ..auth.deps import require_api_user
from ..settings import settings
import dama_firebase_auth as dama_fb
import dama_diy_auth as dama_diy

router = APIRouter()

@router.post("/feedback")
async def api_feedback(
    request: Request,
    req: FeedbackRequest,
    authorization: Annotated[Optional[str], Header()] = None
):
    auth = require_api_user(request, authorization)
    payload = {
        "message_id": req.message_id,
        "rating": req.rating,
        "sources": req.sources[:20],
        "question": (req.question or "")[:500],
    }
    try:
        if auth.firebase_uid:
            dama_fb.append_pedagogy_event(auth.firebase_uid, "feedback_thumb", payload)
        elif auth.diy_user_id is not None:
            dama_diy.append_pedagogy_event(settings.BASE_DIR, auth.diy_user_id, "feedback_thumb", payload)
    except Exception:
        pass
    return {"ok": True}

@router.post("/pedagogy/event")
async def api_pedagogy_event(
    request: Request,
    body: PedagogyEventIn,
    authorization: Annotated[Optional[str], Header()] = None
):
    auth = require_api_user(request, authorization)
    k = (body.kind or "").strip()
    if auth.firebase_uid:
        eid = dama_fb.append_pedagogy_event(auth.firebase_uid, k, body.payload)
        return {"ok": True, "id": eid}
    if auth.diy_user_id is not None:
        rid = dama_diy.append_pedagogy_event(settings.BASE_DIR, auth.diy_user_id, k, body.payload)
        return {"ok": True, "id": rid}
    raise HTTPException(status_code=500, detail="no user context")

@router.get("/pedagogy/events")
async def api_pedagogy_events_list(
    request: Request,
    authorization: Annotated[Optional[str], Header()] = None,
    limit: int = 100
):
    auth = require_api_user(request, authorization)
    if auth.firebase_uid:
        return {"events": dama_fb.list_pedagogy_events(auth.firebase_uid, limit)}
    elif auth.diy_user_id is not None:
        return {"events": dama_diy.list_pedagogy_events(settings.BASE_DIR, auth.diy_user_id, limit)}
    return {"events": []}
