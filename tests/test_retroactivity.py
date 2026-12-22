import pytest
from src.models.schemas import IncidentTimeline, PersonaEnum, QueryIntent
from src.services.authority_guard import AuthorityGuard
from src.services.query_analyzer import QueryAnalyzer


def test_post_july_2024_criminal_split(sample_good_law_chunk, sample_repealed_ipc_chunk):
    """
    Test that queries for incidents post-July 1, 2024 route exclusively to active codes (BNS)
    and suppress repealed statutes (IPC).
    """
    post_2024_intent = QueryIntent(
        persona=PersonaEnum.CITIZEN,
        extracted_acts=["Bharatiya Nyaya Sanhita"],
        extracted_sections=["Section 318"],
        extracted_citations=[],
        incident_timeline=IncidentTimeline(
            is_pre_july_2024=False,
            detected_date="2024-08-10",
            reason="Incident happened in August 2024"
        ),
        search_query_optimized="cheating and fraudulent inducement penalty",
        confidence=0.95
    )

    candidates = [sample_good_law_chunk, sample_repealed_ipc_chunk]
    guarded, advisories = AuthorityGuard.filter_and_guard(candidates, post_2024_intent)

    assert len(guarded) == 1
    assert guarded[0].act_name == "Bharatiya Nyaya Sanhita"
    assert guarded[0].section == "318"
    assert guarded[0].is_active_statute is True


def test_pre_july_2024_criminal_split(sample_good_law_chunk, sample_repealed_ipc_chunk):
    """
    Test that queries for incidents prior to July 1, 2024 permit IPC retrieval
    with attached retroactivity annotations and BNS cross-references.
    """
    pre_2024_intent = QueryIntent(
        persona=PersonaEnum.CITIZEN,
        extracted_acts=["Indian Penal Code"],
        extracted_sections=["Section 420"],
        extracted_citations=[],
        incident_timeline=IncidentTimeline(
            is_pre_july_2024=True,
            detected_date="2023-05-15",
            reason="Incident happened in May 2023"
        ),
        search_query_optimized="cheating FIR filed in May 2023",
        confidence=0.95
    )

    candidates = [sample_good_law_chunk, sample_repealed_ipc_chunk]
    # Mark repealed chunk good_law=True in context of historical trial
    sample_repealed_ipc_chunk.is_good_law = True

    guarded, advisories = AuthorityGuard.filter_and_guard(candidates, pre_2024_intent)

    assert len(guarded) == 2
    ipc_res = [c for c in guarded if c.act_name == "Indian Penal Code"][0]
    assert ipc_res.cross_reference_act == "Bharatiya Nyaya Sanhita, 2023"
    assert ipc_res.cross_reference_section == "Section 318(4)"
    assert "Retroactivity Note" in ipc_res.notes


@pytest.mark.asyncio
async def test_query_analyzer_timeline_heuristic():
    analyzer = QueryAnalyzer()
    
    # Pre-2024 query
    intent_pre = await analyzer.analyze_query("I was cheated in March 2022 by a contractor, what section applies?")
    assert intent_pre.incident_timeline.is_pre_july_2024 is True
    
    # Post-2024 query
    intent_post = await analyzer.analyze_query("I was cheated in August 2025 by a contractor, what section applies?")
    assert intent_post.incident_timeline.is_pre_july_2024 is False

    # Exact date on boundary
    intent_exact = await analyzer.analyze_query("I was cheated on 2024-07-01 by a contractor, what section applies?")
    assert intent_exact.incident_timeline.is_pre_july_2024 is False
    
    # Missing date query
    intent_missing = await analyzer.analyze_query("What is the legal punishment for fraud and cheating in India?")
    assert intent_missing.incident_timeline.is_pre_july_2024 is None
    
    # Spanning query
    intent_spanning = await analyzer.analyze_query("He has been continuously blackmailing me from 2023 to 2025.")
    assert intent_spanning.incident_timeline.is_spanning is True
    assert intent_spanning.incident_timeline.is_pre_july_2024 is None
