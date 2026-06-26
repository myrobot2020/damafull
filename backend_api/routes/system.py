import os
import json
from urllib.request import Request as UrlRequest, urlopen
from urllib.error import URLError, HTTPError
from typing import Annotated, Optional
from fastapi import APIRouter, Request, Header, HTTPException, Query
from fastapi.responses import JSONResponse, FileResponse, HTMLResponse
from ..settings import settings
from ..auth.deps import require_api_user
from ..retrievers.chroma import get_collection
from ..observability import generate_dashboard_html
from ..storage.sqlite_store import list_trace_runs

# Root imports
import an1_build_index as an1_build
import an1_vertex_core as vx

router = APIRouter()

def _collection_count_safe(book: str) -> int:
    try:
        col = get_collection(book)
        return int(col.count()) if col else 0
    except Exception:
        return 0

@router.get("/index_status")
async def api_index_status():
    if vx.an1_vertex_enabled():
        try:
            b = vx.ensure_bundle_loaded(settings.CHROMA_AN1_DIR.parent)
            rows = vx.bundle_chunk_rows(b)
            n = len(rows)
            return {
                "exists": n > 0,
                "count": n,
                "mode": "vertex",
                "build": settings.BUILD_ID
            }
        except Exception as e:
            return {"exists": False, "mode": "vertex", "error": str(e)}

    c1 = _collection_count_safe("an1")
    c2 = _collection_count_safe("an2")
    c3 = _collection_count_safe("an3")
    return {
        "exists": bool(c1 > 0 or c2 > 0 or c3 > 0),
        "count": c1,
        "an2_count": c2,
        "an3_count": c3,
        "mode": "local_chroma",
        "build": settings.BUILD_ID
    }

@router.post("/build")
async def api_build(
    request: Request,
    book: str = Query("all"),
    authorization: Annotated[Optional[str], Header()] = None
):
    require_api_user(request, authorization)
    b = (book or "all").strip().lower()

    try:
        if vx.an1_vertex_enabled():
            from an1_build_vertex_bundle import write_vertex_corpus
            an1_build.build_an2_index()
            an1_build.build_an3_index()
            corpus_dir = settings.CHROMA_AN1_DIR.parent / "vertex_corpus"
            write_vertex_corpus(corpus_dir)
            vx.invalidate_bundle_cache()
            return {"ok": True}

        if b == "an3": an1_build.build_an3_index()
        elif b == "an2": an1_build.build_an2_index()
        elif b == "an1": an1_build.build_an1_index()
        else:
            if settings.AN1_JSON.exists(): an1_build.build_an1_index()
            if settings.AN2_JSON.exists(): an1_build.build_an2_index()
            if settings.AN3_JSON.exists(): an1_build.build_an3_index()

        return {"ok": True, "collection_count": _collection_count_safe(b if b != "all" else "an1")}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/assets/gong.mp3", include_in_schema=False)
def serve_gong_mp3():
    path = settings.GONG_MP3_PATH
    if not path.is_file():
        raise HTTPException(status_code=404, detail="gong asset missing")
    media_type = "audio/mpeg" if str(path).endswith(".mp3") else "audio/wav"
    return FileResponse(path, media_type=media_type, filename="gong.mp3")

@router.get("/traces", response_class=HTMLResponse, include_in_schema=False)
async def api_traces():
    """Serves the local AgentTrace dashboard."""
    return generate_dashboard_html()

@router.get("/traces/data", include_in_schema=False)
async def api_traces_data(limit: int = 100):
    return {"traces": list_trace_runs(settings.CHAT_SQLITE_PATH, limit)}

@router.get("/traces/status", include_in_schema=False)
async def api_traces_status():
    return {
        "sqlite_path": str(settings.CHAT_SQLITE_PATH),
        "langsmith_configured": bool(settings.LANGSMITH_API_URL and settings.LANGSMITH_API_KEY),
        "langsmith_api_url": settings.LANGSMITH_API_URL,
    }

@router.get("/traces/langsmith", include_in_schema=False)
async def api_traces_langsmith(limit: int = 100):
    if not (settings.LANGSMITH_API_URL and settings.LANGSMITH_API_KEY):
        return {"runs": [], "configured": False}
    url = settings.LANGSMITH_API_URL.rstrip("/")
    candidate_urls = [
        f"{url}/runs?limit={max(1, min(limit, 1000))}",
        f"{url}/api/v1/runs?limit={max(1, min(limit, 1000))}",
    ]
    headers = {
        "Authorization": f"Bearer {settings.LANGSMITH_API_KEY}",
        "Accept": "application/json",
    }
    last_error = ""
    for endpoint in candidate_urls:
        try:
            req = UrlRequest(endpoint, headers=headers, method="GET")
            with urlopen(req, timeout=20) as resp:
                payload = json.loads(resp.read().decode("utf-8"))
            return {"configured": True, "endpoint": endpoint, "payload": payload}
        except (HTTPError, URLError, TimeoutError, json.JSONDecodeError) as e:
            last_error = str(e)
            continue
    return {"configured": True, "error": last_error, "runs": []}
