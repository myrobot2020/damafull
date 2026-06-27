import os
from pathlib import Path
from pydantic_settings import BaseSettings
from dotenv import load_dotenv

# Base directory for the 'lang' server
BASE_DIR = Path(__file__).resolve().parent

# Load .env from backend_api/ or root
load_dotenv(BASE_DIR / ".env")
load_dotenv(BASE_DIR.parent / ".env")

class Settings(BaseSettings):
    # App Info
    APP_NAME: str = "damachat-lang"
    BUILD_ID: str = "2026-05-15-lang-ecosystem-alpha"

    # Environment & Provider
    DAMA_RUNTIME: str = os.environ.get("DAMA_RUNTIME", "local").lower()
    DAMA_LLM: str = os.environ.get("DAMA_LLM", "ollama").lower()

    # Paths (Looking at project root for data by default)
    @property
    def DATA_DIR(self) -> Path:
        raw = os.environ.get("DAMA_DATA_DIR", "").strip()
        if raw:
            # If relative, anchor to BASE_DIR (the backend_api/ folder)
            p = Path(raw)
            if not p.is_absolute():
                return (BASE_DIR / p).resolve()
            return p.resolve()
        return BASE_DIR.resolve()

    # Sutta Storage Paths
    @property
    def AN1_JSON(self) -> Path: return self.DATA_DIR / "an1.json"
    @property
    def AN2_JSON(self) -> Path: return self.DATA_DIR / "an2.json"
    @property
    def AN3_JSON(self) -> Path: return self.DATA_DIR / "an3.json"

    # Vector DB Config
    @property
    def CHROMA_AN1_DIR(self) -> Path: return self.DATA_DIR / "rag_index_an1"
    @property
    def CHROMA_AN2_DIR(self) -> Path: return self.DATA_DIR / "rag_index_an2"
    @property
    def CHROMA_AN3_DIR(self) -> Path: return self.DATA_DIR / "rag_index_an3"

    CHROMA_COLLECTIONS: dict = {
        "an1": "an1_sutta",
        "an2": "an2_sutta",
        "an3": "an3_sutta",
    }

    # LanceDB Config
    @property
    def LANCE_DB_PATH(self) -> Path:
        raw = os.environ.get("DAMA_LANCE_DB_PATH", "").strip()
        if raw:
            p = Path(raw)
            return p.resolve() if p.is_absolute() else (BASE_DIR / p).resolve()
        # Default fallback to original location if not in env
        fallback = Path(r"C:\Users\ADMIN\Desktop\damadev\data\damalance")
        return fallback if fallback.exists() else (BASE_DIR / "../databases/damalance").resolve()

    MAX_COSINE_DISTANCE: float = 0.8

    # Ollama Config
    OLLAMA_BASE_URL: str = os.environ.get("OLLAMA_BASE_URL", "http://localhost:11434")
    OLLAMA_MODEL: str = os.environ.get("OLLAMA_MODEL", "mistral:instruct")

    # Vertex Config
    GOOGLE_CLOUD_PROJECT: str = os.environ.get("GOOGLE_CLOUD_PROJECT", "")
    GOOGLE_CLOUD_REGION: str = os.environ.get("GOOGLE_CLOUD_REGION", "us-central1")

    # Conversation History
    @property
    def CONVERSATIONS_DIR(self) -> Path: return self.DATA_DIR / "global_chat_history"

    @property
    def CHAT_SQLITE_PATH(self) -> Path:
        raw = os.environ.get("DAMA_CHAT_SQLITE_PATH", "").strip()
        if raw:
            p = Path(raw)
            return p.resolve() if p.is_absolute() else (BASE_DIR / p).resolve()
        return (BASE_DIR / "../databases/pipeline.sqlite3").resolve()

    @property
    def AUTH_DB_PATH(self) -> Path:
        raw = os.environ.get("DAMA_AUTH_DB_PATH", "").strip()
        if raw:
            p = Path(raw)
            return p.resolve() if p.is_absolute() else (BASE_DIR / p).resolve()
        return (BASE_DIR / "../databases/dama_users.sqlite").resolve()

    # Tracing
    @property
    def TRACES_DIR(self) -> Path: return self.DATA_DIR / "traces"
    LANGSMITH_API_URL: str = os.environ.get("LANGSMITH_API_URL", "").strip()
    LANGSMITH_API_KEY: str = os.environ.get("LANGSMITH_API_KEY", "").strip()

    # Gong Asset
    @property
    def GONG_MP3_PATH(self) -> Path:
        env_gong = os.environ.get("DAMA_GONG_MP3", "").strip()
        if env_gong:
            return Path(env_gong).expanduser().resolve()
        default_mp3 = BASE_DIR / "freesound_community-gong-79191.mp3"
        if default_mp3.is_file():
            return default_mp3
        return BASE_DIR / "temp_gong.wav"

    class Config:
        env_file = [".env", str(BASE_DIR.parent / ".env")]
        extra = "allow"

settings = Settings()
