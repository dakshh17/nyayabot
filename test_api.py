import asyncio
import os
import sys

# Add project root
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from google import genai
from src.core.config import get_settings

async def test():
    settings = get_settings()
    print("API Key:", settings.GEMINI_API_KEY[:10] + "..." if settings.GEMINI_API_KEY else "None")
    client = genai.Client(api_key=settings.GEMINI_API_KEY)
    
    # 1. Test generate_content with flash
    try:
        res = await client.aio.models.generate_content(
            model="gemini-1.5-flash",
            contents="Say 'API Connected' in 2 words."
        )
        print("Flash Response:", res.text)
    except Exception as e:
        print("Flash Error:", e)

    # 2. Test embed_content
    try:
        emb_res = await client.aio.models.embed_content(
            model="text-embedding-004",
            contents="Section 318 of BNS"
        )
        print("Embedding Success, length:", len(emb_res.embedding.values) if hasattr(emb_res, 'embedding') else "ok")
    except Exception as e:
        print("Embedding Error:", e)

if __name__ == "__main__":
    asyncio.run(test())
