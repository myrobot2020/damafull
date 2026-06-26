from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field, field_validator

class ChatMessage(BaseModel):
    role: str
    content: str

class Chunk(BaseModel):
    source: str = ""
    suttaid: str = ""
    commentary_id: str = ""
    kind: str = ""
    book: str = ""
    distance: Optional[float] = None
    text: str
    epistemic_layer: Optional[str] = None

class QueryRequest(BaseModel):
    question: str = Field(min_length=1)
    k: int = Field(default=6, ge=1, le=20)
    use_llm: bool = Field(default=True)
    book: str = Field(
        default="all",
        description="Books: an1/an2/an3/all.",
    )
    history: Optional[List[ChatMessage]] = Field(default=None)

    @field_validator("book")
    @classmethod
    def norm_query_book(cls, v: str) -> str:
        b = (v or "all").strip().lower()
        return b if b in ("an1", "an2", "an3", "all") else "all"

class QueryResponse(BaseModel):
    chunks: List[Chunk]
    answer: str = ""
    used_llm: bool = False

class BuildResponse(BaseModel):
    ok: bool
    collection_count: int

class ItemSummary(BaseModel):
    suttaid: str
    title: str = ""
    has_commentary: bool = False

class ItemDetail(BaseModel):
    suttaid: str
    sutta: str
    commentry: str = ""
    commentary_id: str = ""
    sc_id: str = ""
    sc_url: str = ""
    sc_sutta: str = ""
    aud_file: str = ""
    aud_start_s: float = 0.0
    aud_end_s: float = 0.0
    chain: Optional[Dict[str, Any]] = None
    sutta_name: str = ""

class ChatHistoryAppend(BaseModel):
    question: str = ""
    answer: str = ""
    latency_ms: int = Field(default=0, ge=0, le=3_600_000)

class ConversationCreate(BaseModel):
    title: str = Field(default="", max_length=240)

class FeedbackRequest(BaseModel):
    message_id: str = Field(min_length=1)
    rating: int = Field(ge=-1, le=1)
    question: str = ""
    answer: str = ""
    sources: List[str] = []

class PedagogyEventIn(BaseModel):
    kind: str = Field(min_length=1, max_length=128)
    payload: Dict[str, Any] = Field(default_factory=dict)
