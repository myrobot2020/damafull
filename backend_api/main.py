import os
import sys
from pathlib import Path
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.sessions import SessionMiddleware

# Ensure project root is in path
ROOT_DIR = Path(__file__).resolve().parent
if str(ROOT_DIR) not in sys.path:
    sys.path.append(str(ROOT_DIR))

from .routes import query, audio, items, conversations, analytics, system
from .settings import settings

import dama_auth_ui
from dama_auth_ui import register_auth_ui_routes, session_secret, session_https_only

app = FastAPI(
    title=settings.APP_NAME,
    version=settings.BUILD_ID,
    description="Refactored modular damachat API"
)

# 0. CORS Middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Adjust in production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 1. Sessions Middleware
app.add_middleware(
    SessionMiddleware,
    secret_key=session_secret(),
    session_cookie="dama_session",
    max_age=14 * 24 * 3600,
    same_site="lax",
    https_only=session_https_only(),
)

# 2. Mount Static Assets
if (ROOT_DIR / "static").is_dir():
    app.mount("/static", StaticFiles(directory=str(ROOT_DIR / "static")), name="static")

if (ROOT_DIR / "aud").is_dir():
    app.mount("/aud", StaticFiles(directory=str(ROOT_DIR / "aud")), name="aud")

# 3. Register Auth & UI Routes
register_auth_ui_routes(app, ROOT_DIR)

# 4. Include Modular API Routers
app.include_router(query.router, prefix="/api", tags=["RAG"])
app.include_router(audio.router, prefix="/api", tags=["Assets"])
app.include_router(items.router, prefix="/api", tags=["Data"])
app.include_router(conversations.router, prefix="/api", tags=["History"])
app.include_router(analytics.router, prefix="/api", tags=["Analytics"])
app.include_router(system.router, prefix="/api", tags=["System"])

# Serve gong from root-ish as UI expects /assets/gong.mp3
@app.get("/assets/gong.mp3", include_in_schema=False)
def serve_gong_via_main():
    from .routes.system import serve_gong_mp3
    return serve_gong_mp3()

@app.get("/health")
def health_check():
    return {"status": "ok", "build": settings.BUILD_ID, "mode": settings.DAMA_RUNTIME}

if __name__ == "__main__":
    import uvicorn
    port = int(os.environ.get("PORT", 8001))
    uvicorn.run(app, host="0.0.0.0", port=port)
