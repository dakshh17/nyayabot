from typing import List, Optional
from uuid import UUID
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.db_models import LegalChunk, LegalDocument, PrecedentGraph


class PrecedentLinker:
    """
    Manages judicial precedent graph relationships and dynamic overruling propagation.
    Implements granular full vs partial overruling (doctrine of severability).
    """

    def __init__(self, db_session: AsyncSession):
        self.session = db_session

    async def add_precedent_edge(
        self,
        citing_doc_id: UUID,
        cited_doc_id: UUID,
        relationship_type: str,  # 'OVERRULES', 'REPEALS', 'AFFIRMS', 'DISTINGUISHES'
        scope: str = "FULL",     # 'FULL' vs 'PARTIAL'
        affected_sections: Optional[List[str]] = None,
        notes: Optional[str] = None
    ) -> PrecedentGraph:
        """
        Creates or updates a precedent relationship and updates good-law validity flags.
        """
        # 1. Insert or update precedent edge
        stmt = select(PrecedentGraph).where(
            PrecedentGraph.citing_doc_id == citing_doc_id,
            PrecedentGraph.cited_doc_id == cited_doc_id,
            PrecedentGraph.relationship_type == relationship_type
        )
        result = await self.session.execute(stmt)
        edge = result.scalar_one_or_none()

        if not edge:
            edge = PrecedentGraph(
                citing_doc_id=citing_doc_id,
                cited_doc_id=cited_doc_id,
                relationship_type=relationship_type,
                scope=scope,
                affected_sections=affected_sections or [],
                notes=notes
            )
            self.session.add(edge)
        else:
            edge.scope = scope
            edge.affected_sections = affected_sections or []
            edge.notes = notes

        # 2. Propagate authority invalidation if relationship is OVERRULES or REPEALS
        if relationship_type in ["OVERRULES", "REPEALS"]:
            await self._propagate_invalidation(
                citing_doc_id=citing_doc_id,
                cited_doc_id=cited_doc_id,
                scope=scope,
                affected_sections=affected_sections or []
            )

        await self.session.flush()
        return edge

    async def _propagate_invalidation(
        self,
        citing_doc_id: UUID,
        cited_doc_id: UUID,
        scope: str,
        affected_sections: List[str]
    ):
        """
        Applies overruling invalidation dynamically.
        """
        if scope.upper() == "FULL":
            # Document level: Mark is_good_law = FALSE, set overruled_by_id
            await self.session.execute(
                update(LegalDocument)
                .where(LegalDocument.id == cited_doc_id)
                .values(is_good_law=False, overruled_by_id=citing_doc_id)
            )
            # Chunk level: Mark all chunks of cited document as is_good_law = FALSE
            await self.session.execute(
                update(LegalChunk)
                .where(LegalChunk.document_id == cited_doc_id)
                .values(is_good_law=False)
            )
        elif scope.upper() == "PARTIAL":
            # Partial overruling: Document remains good law in other respects,
            # but specific chunks matching the affected sections/propositions are invalidated.
            stmt = select(LegalChunk).where(LegalChunk.document_id == cited_doc_id)
            result = await self.session.execute(stmt)
            chunks = result.scalars().all()

            for chunk in chunks:
                chunk_meta = chunk.metadata_ or {}
                chunk_sec = str(chunk_meta.get("section", "")).lower()
                chunk_title = str(chunk_meta.get("title", "")).lower()
                chunk_text = chunk.chunk_text.lower()

                # Check if this chunk matches any affected section or keyword
                should_suppress = False
                for aff in affected_sections:
                    aff_lower = aff.lower()
                    if (
                        aff_lower in chunk_sec
                        or aff_lower in chunk_title
                        or aff_lower in chunk_text
                    ):
                        should_suppress = True
                        break

                if should_suppress:
                    chunk.is_good_law = False
                else:
                    chunk.is_good_law = True
