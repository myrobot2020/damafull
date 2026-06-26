from typing import Annotated, Optional
from fastapi import APIRouter, Depends, HTTPException, Request, Header
from ..models import QueryRequest, QueryResponse
from ..rag import run_rag
from ..dependencies import get_embed_model
from ..auth.deps import require_api_user

router = APIRouter()

@router.post("/query", response_model=QueryResponse)
async def api_query(
    request: Request,
    req: QueryRequest,
    authorization: Annotated[Optional[str], Header()] = None,
    embed_model = Depends(get_embed_model)
):
    # Enforce auth
    require_api_user(request, authorization)

    try:
        chunks, answer = await run_rag(req, embed_model)
        return QueryResponse(chunks=chunks, answer=answer, used_llm=req.use_llm)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
