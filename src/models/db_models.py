import uuid
from sqlalchemy import (
    Boolean,
    Column,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    func,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, UUID
from sqlalchemy.orm import relationship
from pgvector.sqlalchemy import Vector

from src.core.database import Base


class LegalDocument(Base):
    __tablename__ = "legal_documents"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    doc_type = Column(String(50), nullable=False)  # 'statute', 'constitution', 'sc_judgment', 'hc_judgment'
    title = Column(Text, nullable=False)
    citation = Column(Text, nullable=True)
    court = Column(String(100), nullable=True)
    bench = Column(Text, nullable=True)
    date_of_decision = Column(Date, nullable=True)
    act_name = Column(Text, nullable=True)
    is_good_law = Column(Boolean, default=True, nullable=False)
    is_active_statute = Column(Boolean, default=True, nullable=False)
    overruled_by_id = Column(UUID(as_uuid=True), ForeignKey("legal_documents.id", ondelete="SET NULL"), nullable=True)
    source_url = Column(Text, nullable=True)
    full_text = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    # Relationships
    chunks = relationship("LegalChunk", back_populates="document", cascade="all, delete-orphan")
    citing_edges = relationship("PrecedentGraph", foreign_keys="[PrecedentGraph.citing_doc_id]", back_populates="citing_doc", cascade="all, delete-orphan")
    cited_edges = relationship("PrecedentGraph", foreign_keys="[PrecedentGraph.cited_doc_id]", back_populates="cited_doc", cascade="all, delete-orphan")


class PrecedentGraph(Base):
    __tablename__ = "precedent_graph"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    citing_doc_id = Column(UUID(as_uuid=True), ForeignKey("legal_documents.id", ondelete="CASCADE"), nullable=False)
    cited_doc_id = Column(UUID(as_uuid=True), ForeignKey("legal_documents.id", ondelete="CASCADE"), nullable=False)
    relationship_type = Column(String(50), nullable=False)  # 'OVERRULES', 'AFFIRMS', 'DISTINGUISHES', 'REPEALS'
    scope = Column(String(20), default="FULL", nullable=False)  # 'FULL' vs 'PARTIAL'
    affected_sections = Column(ARRAY(Text), nullable=True)  # Specific sections affected in partial overruling
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    __table_args__ = (
        UniqueConstraint("citing_doc_id", "cited_doc_id", "relationship_type", name="unique_precedent_edge"),
    )

    citing_doc = relationship("LegalDocument", foreign_keys=[citing_doc_id], back_populates="citing_edges")
    cited_doc = relationship("LegalDocument", foreign_keys=[cited_doc_id], back_populates="cited_edges")


class LegalChunk(Base):
    __tablename__ = "legal_chunks"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    document_id = Column(UUID(as_uuid=True), ForeignKey("legal_documents.id", ondelete="CASCADE"), nullable=False)
    chunk_index = Column(Integer, nullable=False)
    chunk_text = Column(Text, nullable=False)
    metadata_ = Column("metadata", JSONB, default=dict, nullable=False)
    is_good_law = Column(Boolean, default=True, nullable=False)  # Granular per-chunk status for partial overruling
    embedding = Column(Vector(768), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    document = relationship("LegalDocument", back_populates="chunks")
