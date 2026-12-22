"""
Run 5 diverse complex queries through the full pipeline locally and print results.
This is a debug script to understand what the engine currently produces.
"""
import asyncio
import os
import sys
import json

sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

from src.core.database import AsyncSessionLocal
from src.services.query_analyzer import QueryAnalyzer
from src.services.retriever import LegalRetriever
from src.services.reranker import LegalReranker
from src.services.generator import LegalGenerator
from src.models.schemas import PersonaEnum

QUERIES = [
    {
        "id": 1,
        "label": "Adultery & Constitutional Validity",
        "persona": PersonaEnum.ADVOCATE,
        "q": "My husband filed a criminal adultery case against the man I was seeing. Can adultery still be prosecuted as a crime in India after the Supreme Court's ruling in Joseph Shine v. Union of India? What is the constitutional basis for striking it down?"
    },
    {
        "id": 2,
        "label": "Privacy & Phone Tapping",
        "persona": PersonaEnum.CITIZEN,
        "q": "My employer is secretly recording my phone calls without my consent using company phones. Is this legal? What does the Puttaswamy judgment say about my right to privacy and what can I do about it?"
    },
    {
        "id": 3,
        "label": "Section 377 & Decriminalization",
        "persona": PersonaEnum.ADVOCATE,
        "q": "After Navtej Singh Johar v. Union of India, is consensual same-sex conduct between adults still a criminal offence under Section 377 IPC? What parts of Section 377 remain valid law and what did the Supreme Court actually overrule?"
    },
    {
        "id": 4,
        "label": "Zero FIR for Mob Lynching",
        "persona": PersonaEnum.CITIZEN,
        "q": "A mob attacked my brother based on rumours and he was severely beaten. The local police refused to file an FIR because they said the attackers are influential locals. What section under the new BNS covers mob lynching and how do we file a Zero FIR under BNSS?"
    },
    {
        "id": 5,
        "label": "Anticipatory Bail Application",
        "persona": PersonaEnum.ADVOCATE,
        "q": "My client has been accused of defamation under Section 356 BNS. The complainant has moved to have him arrested. Can we apply for anticipatory bail under Section 482 BNSS before the arrest is made, and what is the procedure?"
    },
]

async def test_one(query_obj):
    q = query_obj["q"]
    async with AsyncSessionLocal() as db:
        analyzer = QueryAnalyzer()
        intent = await analyzer.analyze_query(q, preferred_persona=query_obj["persona"])

        retriever = LegalRetriever(db_session=db)
        sources, advisories = await retriever.search(intent=intent)

        reranker = LegalReranker()
        top_sources, is_confident = reranker.rerank(sources, intent)

        generator = LegalGenerator()
        full_text = ""
        async for chunk in generator.generate_response_stream(q, intent, top_sources, advisories, is_confident):
            if chunk.startswith("event: delta"):
                data_line = chunk.split("data: ", 1)[1].strip()
                text = json.loads(data_line).get("text", "")
                full_text += text

    return {
        "id": query_obj["id"],
        "label": query_obj["label"],
        "retrieved_sources": [(s.doc_title, s.section, round(s.relevance_score, 2)) for s in top_sources],
        "extracted_acts": intent.extracted_acts,
        "extracted_sections": intent.extracted_sections,
        "is_confident": is_confident,
        "answer_preview": full_text[:500],
        "answer_full": full_text,
    }

async def main():
    for q in QUERIES:
        print(f"\n{'='*70}")
        print(f"QUERY {q['id']}: {q['label']}")
        print(f"{'='*70}")
        try:
            result = await test_one(q)
            print(f"Extracted Acts  : {result['extracted_acts']}")
            print(f"Extracted Secs  : {result['extracted_sections']}")
            print(f"Retrieved Sources ({len(result['retrieved_sources'])}):")
            for doc, sec, score in result['retrieved_sources']:
                print(f"  [{score}] {doc} | Sec: {sec}")
            print(f"Confident       : {result['is_confident']}")
            print(f"\n--- ANSWER (first 500 chars) ---")
            print(result["answer_preview"])
            print(f"\n--- FULL ANSWER ---")
            print(result["answer_full"])
        except Exception as e:
            import traceback
            print(f"ERROR: {e}")
            traceback.print_exc()

if __name__ == "__main__":
    asyncio.run(main())
