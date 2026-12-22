import logging
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession
from google import genai
from openai import AsyncOpenAI

from src.api.deps import get_db_session, get_openrouter_client
from src.core.config import get_settings
from src.models.schemas import ChatRequest
from src.services.generator import LegalGenerator
from src.services.query_analyzer import QueryAnalyzer
from src.services.reranker import LegalReranker
from src.services.retriever import LegalRetriever

logger = logging.getLogger(__name__)
router = APIRouter()
settings = get_settings()


@router.post("/chat", summary="Stream legal awareness & research consultation")
async def chat_stream(
    request: ChatRequest,
    db: AsyncSession | None = Depends(get_db_session),
    openrouter_client: AsyncOpenAI = Depends(get_openrouter_client)
):
    """
    Core consultation endpoint.
    Performs query analysis, optional hybrid pgvector retrieval (skipped when DISABLE_DB=True),
    authority guarding, reranking, and streams grounded responses via Server-Sent Events (SSE).
    """
    try:
        standalone_mode = settings.DISABLE_DB or db is None

        # 1. Query Analysis & Intent Extraction
        # In standalone (no-DB) mode, skip the extra LLM call (deterministic regex + Art 20(1) timeline
        # parser is instant and doubles free-tier daily chat capacity from 25/day to 50/day).
        analyzer = QueryAnalyzer(
            client=openrouter_client if not standalone_mode else None,
            use_llm=not standalone_mode
        )
        intent = await analyzer.analyze_query(
            query=request.query,
            preferred_persona=request.persona,
            provided_incident_date=request.incident_date
        )

        if standalone_mode:
            # DB-free testing mode: run full query analysis + prompt firewalls + LLM pipeline directly
            top_sources = []
            advisories = []
            is_confident = True
        else:
            # 2. Hybrid Retrieval (Dense + Sparse + RRF + Good-Law Guard)
            retriever = LegalRetriever(db_session=db)
            retrieved_chunks, advisories = await retriever.search(intent=intent)

            # 3. Contextual Reranker & Confidence Gate
            reranker = LegalReranker()
            top_sources, is_confident = reranker.rerank(chunks=retrieved_chunks, intent=intent)

        # 4. SSE Generator
        generator = LegalGenerator(client=openrouter_client)
        stream_generator = generator.generate_response_stream(
            query=request.query,
            intent=intent,
            sources=top_sources,
            advisories=advisories,
            is_confident=is_confident,
            standalone_mode=standalone_mode
        )

        return StreamingResponse(
            stream_generator,
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "Connection": "keep-alive",
                "X-Accel-Buffering": "no"
            }
        )
    except Exception as e:
        logger.error(f"Error in chat_stream endpoint: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))
