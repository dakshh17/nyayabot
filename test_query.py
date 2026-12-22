import asyncio
import os
import sys

# Add project root
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from src.core.database import AsyncSessionLocal
from src.services.query_analyzer import QueryAnalyzer
from src.services.retriever import LegalRetriever
from src.services.reranker import LegalReranker
from src.services.generator import LegalGenerator
from src.models.schemas import PersonaEnum

async def test_full_query():
    query = "A shopkeeper took ₹50,000 from me promising to deliver electronics but disappeared and blocked my number. What offences are committed under the new Bharatiya Nyaya Sanhita, what is the punishment, and how do I file a Zero FIR?"
    
    async with AsyncSessionLocal() as db:
        analyzer = QueryAnalyzer()
        intent = await analyzer.analyze_query(query, preferred_persona=PersonaEnum.CITIZEN)
        print("1. Intent Extracted: OK")
        print("   Acts:", intent.extracted_acts, "Sections:", intent.extracted_sections)

        retriever = LegalRetriever(db_session=db)
        sources, advisories = await retriever.search(intent=intent)
        print(f"2. Retrieved {len(sources)} sources. Advisories: {advisories}")
        for s in sources:
            print(f"   - [{s.doc_title}] {s.section} (Score: {s.relevance_score})")

        reranker = LegalReranker()
        top_sources, is_confident = reranker.rerank(sources, intent)
        print(f"3. Reranked {len(top_sources)} sources, is_confident={is_confident}")

        generator = LegalGenerator()
        print("4. Streaming Response:")
        async for chunk in generator.generate_response_stream(query, intent, top_sources, advisories, is_confident):
            print(chunk, end="")

if __name__ == "__main__":
    asyncio.run(test_full_query())
