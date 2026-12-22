from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from src.api.deps import get_db_session
from src.core.config import get_settings
from src.models.schemas import HealthResponse

router = APIRouter()
settings = get_settings()


@router.get("/health", response_model=HealthResponse, summary="Service health & DB probe")
async def health_check(db: AsyncSession | None = Depends(get_db_session)):
    """
    Health check endpoint verifying database connectivity and API key configuration.
    """
    if settings.DISABLE_DB or db is None:
        db_status = "disabled"
        mode = "standalone"
    else:
        mode = "rag"
        try:
            await db.execute(text("SELECT 1"))
            db_status = "healthy"
        except Exception:
            db_status = "disconnected"

    has_gemini = bool(settings.GEMINI_API_KEY and settings.GEMINI_API_KEY != "your_gemini_api_key_here")
    has_openrouter = bool(settings.OPENROUTER_API_KEY and settings.OPENROUTER_API_KEY != "dummy_key_for_dev")

    is_healthy = db_status in ("healthy", "disabled") and has_openrouter

    return HealthResponse(
        status="healthy" if is_healthy else "degraded",
        database=db_status,
        gemini_configured=has_gemini,
        openrouter_configured=has_openrouter,
        mode=mode,
        version="1.0.0"
    )
