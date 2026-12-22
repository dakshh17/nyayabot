import asyncio
import os
import uuid
import logging
from src.services.generator import LegalGenerator
from src.models.schemas import QueryIntent, PersonaEnum, IncidentTimeline, SourceChunk

logging.basicConfig(level=logging.INFO)

os.environ["ENVIRONMENT"] = "testing"

def _src(section, act_name="Bharatiya Nyaya Sanhita",
         doc_title="Bharatiya Nyaya Sanhita, 2023",
         chunk_text="Operative statutory text for testing purposes.",
         is_good_law=True):
    return SourceChunk(
        document_id=uuid.uuid4(),
        chunk_id=uuid.uuid4(),
        doc_title=doc_title,
        doc_type="statute",
        act_name=act_name,
        section=section,
        chunk_text=chunk_text,
        is_good_law=is_good_law,
        is_active_statute=True,
        relevance_score=0.9,
    )

async def main():
    query = (
        "My boyfriend promised to marry me and we were in a physical relationship "
        "for two years. He also took Rs 15 lakh from me saying he needed it for his "
        "business. Now he is threatening to leak intimate recordings of us unless I "
        "give him more money. He has blocked my number and disappeared. I want to "
        "file a Zero FIR at my local police station and also need anticipatory bail "
        "because his family is threatening to file a false dowry case against me."
    )
    
    intent = QueryIntent(
        persona=PersonaEnum.CITIZEN,
        extracted_acts=[],
        extracted_sections=[],
        incident_timeline=IncidentTimeline(is_pre_july_2024=False),
        search_query_optimized="test",
        confidence=0.95,
    )
    
    sources = [
        _src("69", chunk_text="Whoever by deceitful means or by making a promise to marry to a woman without any intention of fulfilling the same, and has sexual intercourse with her, shall be punished."),
        _src("318", chunk_text="Whoever cheats and thereby dishonestly induces the person deceived to deliver any property shall be punished with imprisonment which may extend to seven years."),
        _src("482", "Bharatiya Nagarik Suraksha Sanhita",
             "Bharatiya Nagarik Suraksha Sanhita, 2023",
             chunk_text="Where any person has reason to believe that he may be arrested on accusation of having committed a non-bailable offence, he may apply for anticipatory bail."),
        _src("173", "Bharatiya Nagarik Suraksha Sanhita",
             "Bharatiya Nagarik Suraksha Sanhita, 2023",
             chunk_text="Every information relating to the commission of a cognizable offence, irrespective of area, shall be registered as Zero FIR."),
        _src("308", chunk_text="Whoever intentionally puts any person in fear of any injury and thereby dishonestly induces the person to deliver property.")
    ]
    
    print(f"--- QUERY ---\n{query}\n")
    
    generator = LegalGenerator(client=None)  # fallback mode
    
    print("\n--- GENERATED RESPONSE ---")
    
    parts = generator._generate_synthetic_grounded_response(query, intent, sources, [])
    print("".join(parts))

if __name__ == "__main__":
    asyncio.run(main())
