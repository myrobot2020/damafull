from __future__ import annotations

import sqlite3
import threading
from pathlib import Path
from typing import Any, Dict, List

_lock = threading.RLock()


def connect(path: Path) -> sqlite3.Connection:
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def ensure_schema(path: Path) -> None:
    with _lock:
        conn = connect(path)
        try:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS chat_conversations (
                    conversation_id TEXT PRIMARY KEY,
                    user_key TEXT NOT NULL,
                    title TEXT NOT NULL,
                    updated_ts INTEGER NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS chat_messages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    conversation_id TEXT NOT NULL,
                    user_key TEXT NOT NULL,
                    ts INTEGER NOT NULL,
                    q TEXT NOT NULL,
                    a TEXT NOT NULL,
                    latency_ms INTEGER NOT NULL DEFAULT 0
                )
                """
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_chat_messages_conv_ts ON chat_messages (conversation_id, ts)"
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS trace_runs (
                    run_id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    status TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    duration_ms INTEGER,
                    source TEXT,
                    note TEXT
                )
                """
            )
            conn.commit()
        finally:
            conn.close()


def list_conversations(path: Path, user_key: str) -> List[Dict[str, Any]]:
    ensure_schema(path)
    with _lock:
        conn = connect(path)
        try:
            rows = conn.execute(
                """
                SELECT conversation_id, title, updated_ts
                FROM chat_conversations
                WHERE user_key = ?
                ORDER BY updated_ts DESC
                """,
                (user_key,),
            ).fetchall()
        finally:
            conn.close()
    return [{"id": str(r["conversation_id"]), "title": str(r["title"]), "updated_ts": int(r["updated_ts"])} for r in rows]


def upsert_conversation(path: Path, user_key: str, conversation_id: str, title: str, updated_ts: int) -> None:
    ensure_schema(path)
    with _lock:
        conn = connect(path)
        try:
            conn.execute(
                """
                INSERT INTO chat_conversations (conversation_id, user_key, title, updated_ts)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(conversation_id) DO UPDATE SET
                    title=excluded.title,
                    updated_ts=excluded.updated_ts
                """,
                (conversation_id, user_key, title, updated_ts),
            )
            conn.commit()
        finally:
            conn.close()


def append_message(path: Path, user_key: str, conversation_id: str, q: str, a: str, latency_ms: int, ts: int) -> Dict[str, Any]:
    ensure_schema(path)
    with _lock:
        conn = connect(path)
        try:
            conn.execute(
                "INSERT INTO chat_messages (conversation_id, user_key, ts, q, a, latency_ms) VALUES (?, ?, ?, ?, ?, ?)",
                (conversation_id, user_key, ts, q, a, latency_ms),
            )
            conn.execute(
                """
                INSERT INTO chat_conversations (conversation_id, user_key, title, updated_ts)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(conversation_id) DO UPDATE SET
                    title=CASE WHEN chat_conversations.title = 'New chat' THEN excluded.title ELSE chat_conversations.title END,
                    updated_ts=excluded.updated_ts
                """,
                (conversation_id, user_key, (q[:50] + "...") if len(q) > 50 else q, ts),
            )
            conn.commit()
        finally:
            conn.close()
    return {"ts": ts, "q": q, "a": a, "latency_ms": latency_ms}


def get_messages(path: Path, user_key: str, conversation_id: str) -> List[Dict[str, Any]]:
    ensure_schema(path)
    with _lock:
        conn = connect(path)
        try:
            rows = conn.execute(
                """
                SELECT ts, q, a, latency_ms
                FROM chat_messages
                WHERE conversation_id = ? AND user_key = ?
                ORDER BY ts ASC, id ASC
                """,
                (conversation_id, user_key),
            ).fetchall()
        finally:
            conn.close()
    return [{"ts": int(r["ts"]), "q": r["q"], "a": r["a"], "latency_ms": int(r["latency_ms"])} for r in rows]


def upsert_trace_run(path: Path, row: Dict[str, Any]) -> None:
    ensure_schema(path)
    with _lock:
        conn = connect(path)
        try:
            conn.execute(
                """
                INSERT INTO trace_runs (run_id, title, status, created_at, duration_ms, source, note)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(run_id) DO UPDATE SET
                    title=excluded.title,
                    status=excluded.status,
                    created_at=excluded.created_at,
                    duration_ms=excluded.duration_ms,
                    source=excluded.source,
                    note=excluded.note
                """,
                (
                    row.get("run_id"),
                    row.get("title"),
                    row.get("status"),
                    row.get("created_at"),
                    row.get("duration_ms"),
                    row.get("source"),
                    row.get("note"),
                ),
            )
            conn.commit()
        finally:
            conn.close()


def list_trace_runs(path: Path, limit: int = 100) -> List[Dict[str, Any]]:
    ensure_schema(path)
    lim = max(1, min(int(limit), 500))
    with _lock:
        conn = connect(path)
        try:
            rows = conn.execute(
                """
                SELECT run_id, title, status, created_at, duration_ms, source, note
                FROM trace_runs
                ORDER BY created_at DESC
                LIMIT ?
                """,
                (lim,),
            ).fetchall()
        finally:
            conn.close()
    return [dict(r) for r in rows]

