from __future__ import annotations

import json
import os
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

from ..settings import settings
from .sqlite_store import append_message as sqlite_append_message
from .sqlite_store import get_messages as sqlite_get_messages
from .sqlite_store import list_conversations as sqlite_list_conversations
from .sqlite_store import upsert_conversation as sqlite_upsert_conversation


def get_user_storage_dir(user_id: Optional[int]) -> Path:
    if user_id is None:
        path = settings.CONVERSATIONS_DIR
    else:
        path = settings.CONVERSATIONS_DIR / "users" / str(user_id)
    path.mkdir(parents=True, exist_ok=True)
    return path


def get_conversation_path(conversation_id: str, user_id: Optional[int]) -> Path:
    cid = str(conversation_id).strip().lower()
    base = get_user_storage_dir(user_id)
    return (base / f"{cid}.jsonl").resolve()


def read_jsonl_messages(path: Path) -> List[Dict[str, Any]]:
    messages: List[Dict[str, Any]] = []
    if not path.is_file():
        return messages
    try:
        with path.open("r", encoding="utf-8", errors="replace") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    messages.append(json.loads(line))
                except json.JSONDecodeError:
                    continue
    except Exception:
        pass
    return messages


def write_message_to_jsonl(path: Path, q: str, a: str, latency_ms: int):
    rec = {"ts": int(time.time() * 1000), "q": q, "a": a, "latency_ms": latency_ms}
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    return rec


def read_index(user_id: Optional[int]) -> List[Dict[str, Any]]:
    try:
        return sqlite_list_conversations(settings.CHAT_SQLITE_PATH, str(user_id or "public"))
    except Exception:
        path = get_user_storage_dir(user_id) / "conversations_index.json"
        if not path.is_file():
            return []
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            return []


def write_index(user_id: Optional[int], index: List[Dict[str, Any]]) -> None:
    path = get_user_storage_dir(user_id) / "conversations_index.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        for row in index:
            sqlite_upsert_conversation(
                settings.CHAT_SQLITE_PATH,
                str(user_id or "public"),
                str(row.get("id")),
                str(row.get("title") or "New chat"),
                int(row.get("updated_ts") or int(time.time() * 1000)),
            )
    except Exception:
        try:
            with path.open("w", encoding="utf-8") as f:
                json.dump(index, f, ensure_ascii=False, indent=2)
        except Exception as e:
            from ..utils.debug import dbg

            dbg(
                "H1",
                "storage/conversations.py:write_index",
                f"Failed to write index: {e}",
                {"user_id": user_id, "path": str(path)},
            )


def write_message_to_sqlite(user_id: Optional[int], conversation_id: str, q: str, a: str, latency_ms: int):
    ts = int(time.time() * 1000)
    return sqlite_append_message(
        settings.CHAT_SQLITE_PATH,
        str(user_id or "public"),
        conversation_id,
        q,
        a,
        latency_ms,
        ts,
    )


def read_messages_from_sqlite(user_id: Optional[int], conversation_id: str) -> List[Dict[str, Any]]:
    return sqlite_get_messages(settings.CHAT_SQLITE_PATH, str(user_id or "public"), conversation_id)


def prune_empty_conversations(user_id: Optional[int] = None):
    base = get_user_storage_dir(user_id)
    index = read_index(user_id)
    new_index = []

    for entry in index:
        cid = entry.get("id")
        path = get_conversation_path(cid, user_id)
        if path.is_file() and os.path.getsize(path) > 0:
            new_index.append(entry)
        elif path.is_file():
            try:
                path.unlink()
            except OSError:
                pass

    if len(new_index) != len(index):
        write_index(user_id, new_index)

