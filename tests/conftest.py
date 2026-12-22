import os
import uuid
import pytest
from src.models.schemas import IncidentTimeline, PersonaEnum, QueryIntent, SourceChunk

# Set test environment
os.environ["ENVIRONMENT"] = "testing"
os.environ["GEMINI_API_KEY"] = "test_key"


@pytest.fixture
def sample_good_law_chunk() -> SourceChunk:
    return SourceChunk(
        document_id=uuid.uuid4(),
        chunk_id=uuid.uuid4(),
        doc_title="Bharatiya Nyaya Sanhita, 2023",
        doc_type="statute",
        citation="Act No. 45 of 2023",
        act_name="Bharatiya Nyaya Sanhita",
        section="318",
        chapter="Chapter XVII",
        court=None,
        date_of_decision="2023-12-25",
        chunk_text="Whoever cheats and thereby dishonestly induces the person deceived...",
        is_good_law=True,
        is_active_statute=True,
        relevance_score=0.92
    )


@pytest.fixture
def sample_overruled_chunk() -> SourceChunk:
    return SourceChunk(
        document_id=uuid.uuid4(),
        chunk_id=uuid.uuid4(),
        doc_title="ADM Jabalpur v. Shivkant Shukla",
        doc_type="sc_judgment",
        citation="(1976) 2 SCC 521",
        act_name=None,
        section=None,
        chapter=None,
        court="Supreme Court of India",
        date_of_decision="1976-04-28",
        chunk_text="In view of the Presidential Order issued under Article 359(1)...",
        is_good_law=False,  # Overruled by Puttaswamy
        is_active_statute=False,
        relevance_score=0.88
    )


@pytest.fixture
def sample_repealed_ipc_chunk() -> SourceChunk:
    return SourceChunk(
        document_id=uuid.uuid4(),
        chunk_id=uuid.uuid4(),
        doc_title="Indian Penal Code, 1860 (Repealed)",
        doc_type="statute",
        citation="Act No. 45 of 1860",
        act_name="Indian Penal Code",
        section="420",
        chapter="Chapter XVII",
        court=None,
        date_of_decision="1860-10-06",
        chunk_text="Whoever cheats and thereby dishonestly induces the person deceived...",
        is_good_law=False,  # Repealed by BNS 2023
        is_active_statute=False,
        relevance_score=0.95
    )


@pytest.fixture
def sample_partially_overruled_valid_chunk() -> SourceChunk:
    return SourceChunk(
        document_id=uuid.uuid4(),
        chunk_id=uuid.uuid4(),
        doc_title="Suresh Kumar Koushal v. Naz Foundation",
        doc_type="sc_judgment",
        citation="(2014) 1 SCC 1",
        act_name=None,
        section="377-general",
        chapter=None,
        court="Supreme Court of India",
        date_of_decision="2013-12-11",
        chunk_text="Discussion on general legislative powers and presumption of constitutionality of statutes...",
        is_good_law=True,  # Retained valid ratio
        is_active_statute=False,
        relevance_score=0.75
    )


@pytest.fixture
def sample_partially_overruled_invalid_chunk() -> SourceChunk:
    return SourceChunk(
        document_id=uuid.uuid4(),
        chunk_id=uuid.uuid4(),
        doc_title="Suresh Kumar Koushal v. Naz Foundation",
        doc_type="sc_judgment",
        citation="(2014) 1 SCC 1",
        act_name=None,
        section="377-consensual",
        chapter=None,
        court="Supreme Court of India",
        date_of_decision="2013-12-11",
        chunk_text="Section 377 IPC does not suffer from constitutional infirmity regarding consensual acts...",
        is_good_law=False,  # Struck down by Navtej Johar
        is_active_statute=False,
        relevance_score=0.89
    )
