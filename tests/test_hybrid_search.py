import uuid
import pytest
from src.models.schemas import IncidentTimeline, PersonaEnum, QueryIntent, SourceChunk
from src.services.reranker import LegalReranker
from src.services.retriever import LegalRetriever


def test_reciprocal_rank_fusion():
    """
    Test that RRF combines dense and sparse ranks and correctly elevates common results.
    """
    # Create mock retriever with dummy session
    retriever = LegalRetriever(db_session=None)

    id_a = uuid.uuid4()
    id_b = uuid.uuid4()
    id_c = uuid.uuid4()

    chunk_a = SourceChunk(
        document_id=uuid.uuid4(),
        chunk_id=id_a,
        doc_title="BNS Section 318",
        doc_type="statute",
        chunk_text="Cheating",
        is_good_law=True,
        is_active_statute=True
    )
    chunk_b = SourceChunk(
        document_id=uuid.uuid4(),
        chunk_id=id_b,
        doc_title="BNS Section 303",
        doc_type="statute",
        chunk_text="Theft",
        is_good_law=True,
        is_active_statute=True
    )
    chunk_c = SourceChunk(
        document_id=uuid.uuid4(),
        chunk_id=id_c,
        doc_title="Constitution Article 21",
        doc_type="constitution",
        chunk_text="Life and Liberty",
        is_good_law=True,
        is_active_statute=True
    )

    # Dense ranked: A, B
    dense = [chunk_a, chunk_b]
    # Sparse ranked: A, C
    sparse = [chunk_a, chunk_c]

    fused = retriever._reciprocal_rank_fusion(dense, sparse)

    # Chunk A was #1 in both, so it should have the highest RRF score
    assert len(fused) == 3
    assert fused[0].chunk_id == id_a
    assert fused[0].relevance_score > fused[1].relevance_score


def test_reranker_exact_match_boost(sample_good_law_chunk):
    """
    Test that reranker boosts scores for exact section and Act mentions.
    """
    reranker = LegalReranker()

    intent = QueryIntent(
        persona=PersonaEnum.CITIZEN,
        extracted_acts=["Bharatiya Nyaya Sanhita"],
        extracted_sections=["Section 318"],
        extracted_citations=[],
        incident_timeline=IncidentTimeline(is_pre_july_2024=False),
        search_query_optimized="BNS Section 318 cheating punishment",
        confidence=0.9
    )

    initial_score = sample_good_law_chunk.relevance_score
    top_chunks, is_confident = reranker.rerank([sample_good_law_chunk], intent)

    assert len(top_chunks) == 1
    assert is_confident is True
    # The chunk matched both section 318 and BNS, so its score should be boosted
    assert top_chunks[0].relevance_score > initial_score
