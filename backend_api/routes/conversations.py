import uuid
import time
import sys
from pathlib import Path
from typing import Annotated, Optional
from fastapi import APIRouter, Request, HTTPException, Header

# Ensure root is in path
ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.append(str(ROOT_DIR))

from ..models import ConversationCreate, ChatHistoryAppend
from ..auth.deps import require_api_user, fallback_diy_id_for_firebase_uid, is_firestore_unavailable
from ..storage.conversations import (
    read_index, write_index, get_conversation_path,
    read_jsonl_messages, write_message_to_jsonl, prune_empty_conversations
)
from ..storage.conversations import read_messages_from_sqlite, write_message_to_sqlite

import dama_firebase_auth as dama_fb

router = APIRouter()

@router.get("/conversations")
async def list_conversations(
    request: Request,
    authorization: Annotated[Optional[str], Header()] = None
):
    auth = require_api_user(request, authorization)
    if auth.firebase_uid:
        try:
            dama_fb.prune_empty_conversations(auth.firebase_uid)
            return {"conversations": dama_fb.list_conversations(auth.firebase_uid)}
        except Exception as e:
            if not is_firestore_unavailable(e): raise
            uid = fallback_diy_id_for_firebase_uid(auth.firebase_uid)
    else:
        uid = auth.diy_user_id

    prune_empty_conversations(uid)
    return {"conversations": read_index(uid)}

@router.post("/conversations")
async def create_conversation(
    body: ConversationCreate,
    request: Request,
    authorization: Annotated[Optional[str], Header()] = None
):
    auth = require_api_user(request, authorization)
    title = body.title or "New chat"

    if auth.firebase_uid:
        try:
            return dama_fb.create_conversation(auth.firebase_uid, title)
        except Exception as e:
            if not is_firestore_unavailable(e): raise
            uid = fallback_diy_id_for_firebase_uid(auth.firebase_uid)
    else:
        uid = auth.diy_user_id

    cid = str(uuid.uuid4())
    index = read_index(uid)
    new_entry = {
        "id": cid,
        "title": title,
        "updated_ts": int(time.time() * 1000)
    }
    index.insert(0, new_entry)
    write_index(uid, index)
    return new_entry

@router.get("/conversations/{conversation_id}/messages")
async def get_messages(
    conversation_id: str,
    request: Request,
    authorization: Annotated[Optional[str], Header()] = None
):
    auth = require_api_user(request, authorization)
    if auth.firebase_uid:
        try:
            items = dama_fb.get_messages(auth.firebase_uid, conversation_id)
            return {"conversation_id": conversation_id, "items": items}
        except Exception as e:
            if not is_firestore_unavailable(e): raise
            uid = fallback_diy_id_for_firebase_uid(auth.firebase_uid)
    else:
        uid = auth.diy_user_id

    path = get_conversation_path(conversation_id, uid)
    if uid is not None:
        try:
            return {"conversation_id": conversation_id, "items": read_messages_from_sqlite(uid, conversation_id)}
        except Exception:
            pass
    return {"conversation_id": conversation_id, "items": read_jsonl_messages(path)}

@router.post("/conversations/{conversation_id}/messages")
async def append_message(
    conversation_id: str,
    body: ChatHistoryAppend,
    request: Request,
    authorization: Annotated[Optional[str], Header()] = None
):
    auth = require_api_user(request, authorization)
    if auth.firebase_uid:
        try:
            dama_fb.append_message(
                auth.firebase_uid, conversation_id,
                question=body.question, answer=body.answer,
                latency_ms=body.latency_ms
            )
            return {"ok": True}
        except Exception as e:
            if not is_firestore_unavailable(e): raise
            uid = fallback_diy_id_for_firebase_uid(auth.firebase_uid)
    else:
        uid = auth.diy_user_id

    path = get_conversation_path(conversation_id, uid)
    if uid is not None:
        try:
            rec = write_message_to_sqlite(uid, conversation_id, body.question, body.answer, body.latency_ms)
        except Exception:
            rec = write_message_to_jsonl(path, body.question, body.answer, body.latency_ms)
    else:
        rec = write_message_to_jsonl(path, body.question, body.answer, body.latency_ms)

    index = read_index(uid)
    for entry in index:
        if str(entry["id"]).lower() == str(conversation_id).lower():
            entry["updated_ts"] = rec["ts"]
            if entry["title"] == "New chat":
                entry["title"] = (body.question[:50] + "...") if len(body.question) > 50 else body.question
            break
    write_index(uid, index)
    return {"ok": True}
