import json
import pytest
from src.models.schemas import IncidentTimeline, PersonaEnum, QueryIntent, SourceChunk
from src.services.generator import LegalGenerator


@pytest.mark.asyncio
async def test_legal_generator_streaming_events(sample_good_law_chunk):
    """
    Test that LegalGenerator yields expected SSE events: intent, sources, delta, done
    and follows the 4-part structured delivery layout.
    """
    generator = LegalGenerator(client=None)

    intent = QueryIntent(
        persona=PersonaEnum.CITIZEN,
        extracted_acts=["Bharatiya Nyaya Sanhita"],
        extracted_sections=["Section 318"],
        extracted_citations=[],
        incident_timeline=IncidentTimeline(is_pre_july_2024=False),
        search_query_optimized="penalty for cheating under section 318 bns",
        confidence=0.95
    )

    sources = [sample_good_law_chunk]
    advisories = ["Active Law: BNS Section 318"]

    events = []
    accumulated_text = ""

    async for sse_chunk in generator.generate_response_stream(
        query="What is the punishment for cheating under BNS Section 318?",
        intent=intent,
        sources=sources,
        advisories=advisories,
        is_confident=True
    ):
        lines = sse_chunk.strip().split("\n")
        event_type = None
        data_payload = None
        for line in lines:
            if line.startswith("event: "):
                event_type = line.replace("event: ", "").strip()
            elif line.startswith("data: "):
                data_payload = json.loads(line.replace("data: ", "").strip())

        if event_type:
            events.append((event_type, data_payload))
            if event_type == "delta" and isinstance(data_payload, dict) and "text" in data_payload:
                accumulated_text += data_payload["text"]

    # Verify event sequence
    event_names = [e[0] for e in events]
    assert "intent" in event_names
    assert "sources" in event_names
    assert "delta" in event_names
    assert "done" in event_names

    # Verify 6-part Structured Output Contract in accumulated text
    assert "YOUR SITUATION" in accumulated_text
    assert "WHAT LAW APPLIES" in accumulated_text
    assert "PRELIMINARY STEPS TO TAKE RIGHT NOW" in accumulated_text
    assert "HOW TO FILE / NEXT LEGAL STEP" in accumulated_text
    assert "WHAT TO EXPECT / POSSIBLE OUTCOMES" in accumulated_text
    assert "SOURCES" in accumulated_text
