import pytest
from src.models.schemas import IncidentTimeline, PersonaEnum, QueryIntent
from src.services.authority_guard import AuthorityGuard


def test_full_overruling_suppression(sample_good_law_chunk, sample_overruled_chunk):
    """
    Test that fully overruled precedents (ADM Jabalpur) are completely suppressed by AuthorityGuard.
    """
    intent = QueryIntent(
        persona=PersonaEnum.CITIZEN,
        extracted_acts=["Constitution of India"],
        extracted_sections=["Article 21"],
        extracted_citations=["ADM Jabalpur", "Puttaswamy"],
        incident_timeline=IncidentTimeline(is_pre_july_2024=False),
        search_query_optimized="Right to life habeas corpus emergency",
        confidence=0.9
    )

    candidates = [sample_good_law_chunk, sample_overruled_chunk]
    guarded, advisories = AuthorityGuard.filter_and_guard(candidates, intent)

    assert len(guarded) == 1
    assert guarded[0].chunk_id == sample_good_law_chunk.chunk_id
    assert all(c.is_good_law for c in guarded)
    assert not any(c.doc_title == "ADM Jabalpur v. Shivkant Shukla" for c in guarded)


def test_partial_overruling_severability(
    sample_partially_overruled_valid_chunk,
    sample_partially_overruled_invalid_chunk
):
    """
    Test that partial overruling (Doctrine of Severability) suppresses invalidated chunks
    while retaining unaffected valid legal ratios.
    """
    intent = QueryIntent(
        persona=PersonaEnum.ADVOCATE,
        extracted_acts=["Constitution of India"],
        extracted_sections=["Article 14"],
        extracted_citations=["Suresh Koushal", "Navtej Johar"],
        incident_timeline=IncidentTimeline(is_pre_july_2024=False),
        search_query_optimized="Presumption of constitutionality and legislative powers",
        confidence=0.9
    )

    candidates = [sample_partially_overruled_valid_chunk, sample_partially_overruled_invalid_chunk]
    guarded, advisories = AuthorityGuard.filter_and_guard(candidates, intent)

    # Only the valid chunk should survive
    assert len(guarded) == 1
    assert guarded[0].chunk_id == sample_partially_overruled_valid_chunk.chunk_id
    assert guarded[0].section == "377-general"
    assert guarded[0].is_good_law is True


def test_transition_advisories_generated():
    """
    Test that statutory bridge advisories (e.g. IPC 420 -> BNS 318(4)) are automatically generated.
    """
    intent = QueryIntent(
        persona=PersonaEnum.CITIZEN,
        extracted_acts=["Indian Penal Code"],
        extracted_sections=["Section 420"],
        extracted_citations=[],
        incident_timeline=IncidentTimeline(is_pre_july_2024=False),
        search_query_optimized="penalty for cheating under section 420 ipc",
        confidence=0.95
    )

    guarded, advisories = AuthorityGuard.filter_and_guard([], intent)
    assert len(advisories) > 0
    assert any("BNS" in adv or "318" in adv for adv in advisories)
