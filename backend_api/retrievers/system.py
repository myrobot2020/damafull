import sqlite3
import os
import json
import time
from pathlib import Path
from typing import List, Dict, Any
from ..settings import settings
from ..models import Chunk
from ..utils.debug import dbg

def get_db_connection(path: Path):
    if not path.exists():
        return None
    conn = sqlite3.connect(str(path))
    conn.row_factory = sqlite3.Row
    return conn

def get_system_stats() -> Dict[str, Any]:
    stats = {
        "suttas_processed": 0,
        "total_users": 0,
        "total_events": 0,
        "estimated_cost_usd": 0.0,
        "active_workers": [],
        "pipeline_status": "Unknown"
    }

    # 1. Pipeline Sutta Counts
    p_conn = get_db_connection(settings.CHAT_SQLITE_PATH)
    if p_conn:
        try:
            row = p_conn.execute("SELECT count(*) as cnt FROM stage_status WHERE stage='tally' AND status='completed'").fetchone()
            stats["suttas_processed"] = row["cnt"] if row else 0

            # Events
            row = p_conn.execute("SELECT count(*) as cnt FROM pipeline_events").fetchone()
            stats["total_events"] = row["cnt"] if row else 0

            # Workers
            workers = p_conn.execute("SELECT worker_name, status FROM worker_checkpoints").fetchall()
            stats["active_workers"] = [{"name": w["worker_name"], "status": w["status"]} for w in workers]
        except Exception as e:
            dbg("H1", "retrievers/system.py", f"Pipeline DB error: {e}")
        finally:
            p_conn.close()

    # 2. User Counts
    u_conn = get_db_connection(settings.AUTH_DB_PATH)
    if u_conn:
        try:
            row = u_conn.execute("SELECT count(*) as cnt FROM users").fetchone()
            stats["total_users"] = row["cnt"] if row else 0
        except Exception as e:
            dbg("H1", "retrievers/system.py", f"Auth DB error: {e}")
        finally:
            u_conn.close()

    # 3. Cost Estimation (Unified Model)
    # Tiers: PRO (current), Diamond (target)
    # Costs: $0.0001 per event, $0.005 per sutta, $0.01 per RAG query
    rag_queries = 0
    s_conn = get_db_connection(settings.DATA_DIR / "pipeline.sqlite3") # chat history db
    if s_conn:
        try:
            row = s_conn.execute("SELECT count(*) as cnt FROM chat_messages").fetchone()
            rag_queries = row["cnt"] if row else 0
        except: pass
        finally: s_conn.close()

    event_cost = stats["total_events"] * 0.0001
    sutta_cost = stats["suttas_processed"] * 0.005
    rag_cost = rag_queries * 0.01
    stats["estimated_cost_usd"] = round(event_cost + sutta_cost + rag_cost, 4)
    stats["tier"] = "Diamond (Forensic Mode)" if stats["estimated_cost_usd"] > 10.0 else "PRO"

    return stats

def retrieve_system_context(query: str) -> List[Chunk]:
    """Provides system stats as a grounded context chunk."""
    q_lower = query.lower()
    triggers = ["cost", "how many users", "processed", "status", "stat", "admin", "billing", "worker"]

    if not any(t in q_lower for t in triggers):
        return []

    stats = get_system_stats()

    text = (
        f"SYSTEM OPERATIONAL DATA (Snapshot at {time.ctime()}):\n"
        f"- Suttas Fully Processed: {stats['suttas_processed']}\n"
        f"- Registered Users: {stats['total_users']}\n"
        f"- Total Pipeline Events: {stats['total_events']}\n"
        f"- Estimated Platform Cost: ${stats['estimated_cost_usd']} USD\n"
        f"- Active Workers: {', '.join([f'{w['name']} ({w['status']})' for w in stats['active_workers']])}\n"
        f"- Project ID: {os.environ.get('GOOGLE_CLOUD_PROJECT', 'dama-492316')}\n"
        f"- Environment: {settings.DAMA_RUNTIME}\n"
    )

    return [Chunk(
        source="system_registry",
        suttaid="SYSTEM",
        commentary_id="GOVERNANCE",
        kind="system_stats",
        book="admin",
        distance=0.0,
        text=text,
        epistemic_layer="system"
    )]

if __name__ == "__main__":
    print(json.dumps(get_system_stats(), indent=2))
