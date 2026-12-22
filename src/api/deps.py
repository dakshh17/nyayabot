from typing import AsyncGenerator
from google import genai
from openai import AsyncOpenAI
import redis.asyncio as aioredis
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.config import get_settings
from src.core.database import AsyncSessionLocal

settings = get_settings()

_gemini_client: genai.Client | None = None
_redis_pool: aioredis.Redis | None = None


def get_gemini_client() -> genai.Client:
    global _gemini_client
    if _gemini_client is None:
        api_key = settings.GEMINI_API_KEY or "dummy_key_for_dev"
        _gemini_client = genai.Client(api_key=api_key)
    return _gemini_client

_openrouter_client: AsyncOpenAI | None = None

def get_openrouter_client() -> AsyncOpenAI:
    global _openrouter_client
    if _openrouter_client is None:
        api_key = settings.OPENROUTER_API_KEY or "dummy_key_for_dev"
        _openrouter_client = AsyncOpenAI(
            base_url="https://openrouter.ai/api/v1",
            api_key=api_key
        )
    return _openrouter_client


async def get_redis_client() -> AsyncGenerator[aioredis.Redis, None]:
    global _redis_pool
    if _redis_pool is None:
        _redis_pool = aioredis.from_url(
            settings.REDIS_URL,
            encoding="utf-8",
            decode_responses=True
        )
    try:
        yield _redis_pool
    except Exception:
        pass


async def get_db_session() -> AsyncGenerator[AsyncSession | None, None]:
    if settings.DISABLE_DB or AsyncSessionLocal is None:
        yield None
        return
    async with AsyncSessionLocal() as session:
        try:
            yield session
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()
