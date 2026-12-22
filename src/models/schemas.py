from enum import Enum
from typing import Any, Dict, List, Optional
from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field


class PersonaEnum(str, Enum):
    CITIZEN = "citizen"
    ADVOCATE = "advocate"


class DocTypeEnum(str, Enum):
    STATUTE = "statute"
    CONSTITUTION = "constitution"
    SC_JUDGMENT = "sc_judgment"
    HC_JUDGMENT = "hc_judgment"


class RelationshipTypeEnum(str, Enum):
    OVERRULES = "OVERRULES"
    AFFIRMS = "AFFIRMS"
    DISTINGUISHES = "DISTINGUISHES"
    REPEALS = "REPEALS"


class ScopeEnum(str, Enum):
    FULL = "FULL"
    PARTIAL = "PARTIAL"


class IncidentTimeline(BaseModel):
    is_pre_july_2024: Optional[bool] = Field(
        default=None,
        description="True if the incident specifically occurred before July 1, 2024, False if after, None if unknown."
    )
    is_spanning: bool = Field(
        default=False,
        description="True if the offense spans across the July 1, 2024 boundary."
    )
    detected_date: Optional[str] = Field(
        default=None,
        description="Detected incident date or span if present"
    )
    reason: str = Field(
        default="Unspecified timeline",
        description="Explanation of why this timeline was assigned"
    )


class QueryIntent(BaseModel):
    persona: PersonaEnum = Field(default=PersonaEnum.CITIZEN)
    extracted_acts: List[str] = Field(default_factory=list, description="Acts identified in query, e.g. IPC, BNS, CrPC, Constitution")
    extracted_sections: List[str] = Field(default_factory=list, description="Specific sections mentioned, e.g. Section 420, Section 318, Section 377")
    extracted_citations: List[str] = Field(default_factory=list, description="Case citations identified, e.g. 2018 10 SCC 1")
    incident_timeline: IncidentTimeline = Field(default_factory=IncidentTimeline)
    search_query_optimized: str = Field(..., description="Cleaned, focused search query for dense & sparse retrieval")
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)


class SourceChunk(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    document_id: UUID
    chunk_id: UUID
    doc_title: str
    doc_type: str
    citation: Optional[str] = None
    act_name: Optional[str] = None
    section: Optional[str] = None
    chapter: Optional[str] = None
    court: Optional[str] = None
    date_of_decision: Optional[str] = None
    chunk_text: str
    is_good_law: bool = True
    is_active_statute: bool = True
    relevance_score: float = 0.0
    notes: Optional[str] = None
    cross_reference_act: Optional[str] = None
    cross_reference_section: Optional[str] = None


class ChatRequest(BaseModel):
    query: str = Field(..., min_length=2, max_length=10000, description="User legal query or research prompt")
    persona: Optional[PersonaEnum] = Field(default=PersonaEnum.CITIZEN, description="Target audience persona")
    session_id: Optional[str] = Field(default=None, description="Optional session tracking ID")
    incident_date: Optional[str] = Field(default=None, description="Optional incident date (YYYY-MM-DD) for retroactivity routing")


class ChatResponseChunk(BaseModel):
    event: str = Field(..., description="'intent' | 'sources' | 'delta' | 'done' | 'error' | 'disclaimer'")
    data: Any = Field(..., description="Payload data for the event")


class LookupRequest(BaseModel):
    act_name: Optional[str] = None
    section: Optional[str] = None
    keyword: Optional[str] = None
    include_repealed: bool = False
    limit: int = Field(default=10, ge=1, le=50)


class LookupResponse(BaseModel):
    results: List[SourceChunk]
    total: int


class HealthResponse(BaseModel):
    status: str
    database: str
    gemini_configured: bool
    openrouter_configured: bool = False
    mode: str = "rag"
    version: str = "1.0.0"
