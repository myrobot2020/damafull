"""Safe Local Tracing integration - captures inputs, outputs, and latencies."""
import os
import functools
import time
import json
from typing import Any, Dict, Optional, Callable
from pathlib import Path
from datetime import datetime
from .utils.debug import dbg
from .settings import settings
from .storage.sqlite_store import list_trace_runs, upsert_trace_run

TRACES_DIR = settings.TRACES_DIR
TRACES_DIR.mkdir(parents=True, exist_ok=True)

def write_trace(trace_data: Dict[str, Any]):
    """Write trace to local JSON file."""
    try:
        try:
            upsert_trace_run(settings.CHAT_SQLITE_PATH, {
                "run_id": str(trace_data.get("run_id", "unknown")),
                "title": str(trace_data.get("query", "unknown"))[:240],
                "status": str(trace_data.get("status", "running")),
                "created_at": datetime.now().isoformat(timespec="seconds") + "Z",
                "duration_ms": int(trace_data.get("duration_ms") or 0),
                "source": str(trace_data.get("name", "")),
                "note": str(trace_data.get("error", ""))[:500] if trace_data.get("status") == "error" else str(trace_data.get("answer_preview", ""))[:500],
            })
        except Exception:
            pass
        ts = datetime.now().strftime('%Y%m%d_%H%M%S')
        rid = trace_data.get('run_id', 'unknown')
        trace_file = TRACES_DIR / f"trace_{ts}_{rid}.json"
        with open(trace_file, 'w', encoding='utf-8') as f:
            json.dump(trace_data, f, indent=2, default=str)
    except Exception as e:
        dbg("H4", "observability.py", f"Failed to write trace: {e}")

def trace_async(func: Callable):
    @functools.wraps(func)
    async def wrapper(*args, **kwargs):
        run_id = f"{func.__name__}_{int(time.time()*1000)}"
        start_time = time.time()

        # Extract query for logging
        query = "unknown"
        if len(args) > 0:
            # Check if first arg is QueryRequest (from lang app)
            if hasattr(args[0], 'question'):
                query = args[0].question
            elif isinstance(args[0], str):
                query = args[0]

        trace = {
            "run_id": run_id,
            "name": f"{func.__module__}.{func.__name__}",
            "query": query,
            "start_time": start_time,
            "status": "running"
        }

        try:
            result = await func(*args, **kwargs)
            trace["status"] = "success"

            # --- PHASE 3 PATCH: SILENT CRASH DETECTION ---
            # Check for error patterns in the result even if status is 'success'
            result_str = str(result).lower()
            silent_error_patterns = ["stack trace", "segmentation fault", "traceback", "fatal error"]
            if any(p in result_str for p in silent_error_patterns):
                trace["status"] = "critical_warning"
                trace["error_fingerprint"] = "SILENT_FAILURE_DETECTED"
            # ---------------------------------------------

            trace["end_time"] = time.time()
            trace["duration_ms"] = (trace["end_time"] - start_time) * 1000

            # Specifically handle run_rag result (List[Chunk], str)
            if isinstance(result, tuple) and len(result) >= 2:
                trace["chunks_count"] = len(result[0])
                trace["answer_length"] = len(result[1]) if result[1] else 0
                trace["answer_preview"] = result[1][:200] if result[1] else ""

            write_trace(trace)
            return result
        except Exception as e:
            trace["status"] = "error"
            trace["error"] = str(e)
            trace["end_time"] = time.time()
            trace["duration_ms"] = (trace["end_time"] - start_time) * 1000
            write_trace(trace)
            raise
    return wrapper

def generate_dashboard_html():
    """Generate a static HTML dashboard from traces."""
    traces = []
    try:
        traces = list_trace_runs(settings.CHAT_SQLITE_PATH, 100)
    except Exception:
        for trace_file in sorted(TRACES_DIR.glob("trace_*.json"), reverse=True)[:100]:
            try:
                with open(trace_file, 'r', encoding='utf-8') as f:
                    traces.append(json.load(f))
            except:
                pass

    html = f'''
    <!DOCTYPE html>
    <html>
    <head>
        <title>AgentTrace Dashboard</title>
        <meta name="viewport" content="width=device-width, initial-scale=1">
        <style>
            body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif; margin: 0; background: #0a0a0a; color: #e0e0e0; line-height: 1.5; }}
            .container {{ max-width: 1000px; margin: 0 auto; padding: 20px; }}
            h1 {{ color: #00ff41; border-bottom: 1px solid #333; padding-bottom: 10px; font-family: monospace; }}
            .trace {{ border: 1px solid #333; margin: 15px 0; padding: 15px; border-radius: 8px; transition: transform 0.1s; background: #111; }}
            .trace:hover {{ border-color: #555; }}
            .success {{ border-left: 5px solid #00ff41; }}
            .error {{ border-left: 5px solid #ff4141; background: #1a0a0a; }}
            .query {{ font-weight: bold; font-size: 1.1em; color: #fff; margin-bottom: 10px; display: block; }}
            .meta {{ display: flex; gap: 20px; font-size: 0.9em; color: #888; flex-wrap: wrap; margin-bottom: 10px; }}
            .meta span {{ background: #222; padding: 2px 8px; border-radius: 4px; }}
            .preview {{ background: #050505; padding: 10px; border-radius: 4px; font-size: 0.9em; border: 1px solid #222; overflow-x: auto; }}
            .error-msg {{ color: #ff8888; font-family: monospace; }}
            .no-traces {{ text-align: center; padding: 50px; color: #666; font-style: italic; }}
        </style>
    </head>
    <body>
        <div class="container">
            <h1>🔍 AgentTrace - Local Dashboard</h1>
            <p>Showing last {len(traces)} traces from <code>{TRACES_DIR}</code></p>

            {'' if traces else '<div class="no-traces">No traces found yet. Run some queries!</div>'}

            {''.join(f'''
            <div class="trace {t.get('status')}">
                <div class="query">📝 {t.get('query', 'N/A')}</div>
                <div class="meta">
                    <span>⏱️ {t.get('duration_ms', 0):.0f}ms</span>
                    <span>📊 {t.get('status')}</span>
                    <span>📚 {t.get('chunks_count', 'N/A')} chunks</span>
                    <span>🕐 {datetime.fromtimestamp(t.get('start_time', 0)).strftime('%H:%M:%S')}</span>
                    <span>🆔 {t.get('run_id', '')[-8:]}</span>
                </div>
                {f'<div class="preview">💬 {t.get("answer_preview")}...</div>' if t.get('answer_preview') else ''}
                {f'<div class="error-msg">❌ {t.get("error")}</div>' if t.get('status') == 'error' else ''}
            </div>
            ''' for t in traces)}
        </div>
    </body>
    </html>
    '''
    return html
