import os
from pathlib import Path
from pydantic_settings import BaseSettings

# Base directory for the 'lang' server
BASE_DIR = Path(__file__).resolve().parent

class Settings(BaseSettings):
    # App Info
    APP_NAME: str = "damachat-lang"
    BUILD_ID: str = "2026-05-15-lang-ecosystem-alpha"

    # Environment & Provider
    DAMA_RUNTIME: str = os.environ.get("DAMA_RUNTIME", "local").lower()
    DAMA_LLM: str = os.environ.get("DAMA_LLM", "ollama").lower()

    # Paths (Looking at project root for data by default)
    DATA_DIR: Path = Path(os.environ.get("DAMA_DATA_DIR", BASE_DIR)).resolve()

    # Sutta Storage Paths
    AN1_JSON: Path = DATA_DIR / "an1.json"
    AN2_JSON: Path = DATA_DIR / "an2.json"
    AN3_JSON: Path = DATA_DIR / "an3.json"

    # Vector DB Config
    CHROMA_AN1_DIR: Path = DATA_DIR / "rag_index_an1"
    CHROMA_AN2_DIR: Path = DATA_DIR / "rag_index_an2"
    CHROMA_AN3_DIR: Path = DATA_DIR / "rag_index_an3"

    CHROMA_COLLECTIONS: dict = {
        "an1": "an1_sutta",
        "an2": "an2_sutta",
        "an3": "an3_sutta",
    }

    # LanceDB Config
    LANCE_DB_PATH: Path = Path(
        os.environ.get(
            "DAMA_LANCE_DB_PATH",
            r"C:\Users\ADMIN\Desktop\damadev\data\damalance",
        )
    ).resolve()

    MAX_COSINE_DISTANCE: float = 0.8

    # Ollama Config
    OLLAMA_BASE_URL: str = os.environ.get("OLLAMA_BASE_URL", "http://localhost:11434")
    OLLAMA_MODEL: str = os.environ.get("OLLAMA_MODEL", "mistral:instruct")

    # Vertex Config
    GOOGLE_CLOUD_PROJECT: str = os.environ.get("GOOGLE_CLOUD_PROJECT", "")
    GOOGLE_CLOUD_REGION: str = os.environ.get("GOOGLE_CLOUD_REGION", "us-central1")

    # Conversation History
    CONVERSATIONS_DIR: Path = DATA_DIR / "global_chat_history"
    CHAT_SQLITE_PATH: Path = Path(
        os.environ.get(
            "DAMA_CHAT_SQLITE_PATH",
            r"C:\Users\ADMIN\Desktop\damadev\data\work\streaming\pipeline.sqlite3",
        )
    ).expanduser().resolve()

    # Tracing
    TRACES_DIR: Path = DATA_DIR / "traces"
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
        env_file = ".env"
        extra = "allow"

settings = Settings()
