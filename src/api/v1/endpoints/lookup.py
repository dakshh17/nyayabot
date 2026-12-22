import logging
from typing import Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy import select, and_
from sqlalchemy.ext.asyncio import AsyncSession

from src.api.deps import get_db_session
from src.models.db_models import LegalChunk, LegalDocument
from src.models.schemas import LookupResponse, SourceChunk

logger = logging.getLogger(__name__)
router = APIRouter()


@router.get("/lookup", response_model=LookupResponse, summary="Direct statutory and section search")
async def statutory_lookup(
    act_name: Optional[str] = Query(None, description="Name or partial name of statute"),
    section: Optional[str] = Query(None, description="Section number e.g. 318 or Article 21"),
    keyword: Optional[str] = Query(None, description="Search keyword in provision text"),
    include_repealed: bool = Query(False, description="Whether to include repealed statutes (IPC/CrPC)"),
    limit: int = Query(10, ge=1, le=50),
    db: AsyncSession | None = Depends(get_db_session)
):
    """
    Direct lookup endpoint for statutory provisions and articles.
    """
    if db is None:
        return LookupResponse(results=[], total=0)

    stmt = select(LegalChunk, LegalDocument).join(
        LegalDocument, LegalChunk.document_id == LegalDocument.id
    )

    filters = []
    if not include_repealed:
        filters.append(LegalDocument.is_active_statute == True)
        filters.append(LegalDocument.is_good_law == True)
        filters.append(LegalChunk.is_good_law == True)

    if act_name:
        filters.append(LegalDocument.title.ilike(f"%{act_name}%"))

    if section:
        clean_sec = section.lower().replace("section", "").replace("article", "").strip()
        filters.append(LegalChunk.chunk_text.ilike(f"%{clean_sec}%"))

    if keyword:
        filters.append(LegalChunk.chunk_text.ilike(f"%{keyword}%"))

    if filters:
        stmt = stmt.where(and_(*filters))

    stmt = stmt.limit(limit)
    result = await db.execute(stmt)
    rows = result.all()

    sources = []
    for chunk, doc in rows:
        meta = chunk.metadata_ or {}
        sources.append(SourceChunk(
            document_id=doc.id,
            chunk_id=chunk.id,
            doc_title=doc.title,
            doc_type=doc.doc_type,
            citation=doc.citation,
            act_name=doc.act_name or meta.get("act"),
            section=meta.get("section"),
            chapter=meta.get("chapter"),
            court=doc.court,
            date_of_decision=str(doc.date_of_decision) if doc.date_of_decision else None,
            chunk_text=chunk.chunk_text,
            is_good_law=chunk.is_good_law and doc.is_good_law,
            is_active_statute=doc.is_active_statute,
            relevance_score=1.0,
            notes=meta.get("notes")
        ))

    return LookupResponse(results=sources, total=len(sources))
