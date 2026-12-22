import logging
from typing import Dict, List, Optional, Tuple
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.config import get_settings
from data_pipeline.embedder import LegalEmbedder
from src.models.schemas import QueryIntent, SourceChunk
from src.services.authority_guard import AuthorityGuard

logger = logging.getLogger(__name__)
settings = get_settings()


class LegalRetriever:
    """
    Hybrid Retrieval Engine combining:
    1. Dense vector search with Google text-embedding-004 (task_type="RETRIEVAL_QUERY")
    2. Sparse full-text search with PostgreSQL GIN tsvector
    3. Reciprocal Rank Fusion (RRF)
    4. Authority Gatekeeper & Retroactivity Filtering
    """

    def __init__(self, db_session: AsyncSession, embedder: Optional[LegalEmbedder] = None):
        self.session = db_session
        self.embedder = embedder or LegalEmbedder()
        self.top_k = settings.RETRIEVAL_TOP_K
        self.rrf_k = settings.RRF_K

    async def search(self, intent: QueryIntent) -> Tuple[List[SourceChunk], List[str]]:
        """
        Executes hybrid retrieval and returns authority-guarded source chunks.
        """
        query_text = intent.search_query_optimized or "legal rights"
        
        # 1. Dense Embedding with RETRIEVAL_QUERY
        query_vector = await self.embedder.embed_query_async(query_text)

        # 2. Execute Dense Search in DB
        try:
            dense_results = await self._dense_search(query_vector)
        except Exception as e:
            logger.warning(f"Dense vector search failed: {e}")
            await self.session.rollback()
            dense_results = []

        # 3. Execute Sparse Search in DB
        try:
            sparse_results = await self._sparse_search(query_text, intent=intent)
        except Exception as e:
            logger.warning(f"Sparse search failed: {e}")
            await self.session.rollback()
            sparse_results = []

        # 4. Reciprocal Rank Fusion (RRF)
        fused_chunks = self._reciprocal_rank_fusion(dense_results, sparse_results)

        # 5. Authority Guard & Retroactivity Router
        guarded_chunks, advisories = AuthorityGuard.filter_and_guard(fused_chunks, intent)

        return guarded_chunks[:settings.RERANK_TOP_N], advisories

    async def _dense_search(self, query_vector: List[float]) -> List[SourceChunk]:
        """
        Cosine similarity search on pgvector HNSW index.
        """
        try:
            vector_str = "[" + ",".join(str(f) for f in query_vector) + "]"
            sql = text("""
                SELECT 
                    c.id AS chunk_id,
                    c.document_id,
                    c.chunk_text,
                    c.metadata AS chunk_meta,
                    c.is_good_law AS chunk_good_law,
                    d.title AS doc_title,
                    d.doc_type,
                    d.citation,
                    d.court,
                    d.bench,
                    d.date_of_decision,
                    d.act_name,
                    d.is_good_law AS doc_good_law,
                    d.is_active_statute,
                    1 - (c.embedding <=> CAST(:query_vector AS vector)) AS similarity
                FROM legal_chunks c
                JOIN legal_documents d ON c.document_id = d.id
                WHERE c.embedding IS NOT NULL
                ORDER BY c.embedding <=> CAST(:query_vector AS vector)
                LIMIT :limit
            """)
            result = await self.session.execute(sql, {"query_vector": vector_str, "limit": self.top_k})
            rows = result.fetchall()

            chunks: List[SourceChunk] = []
            for row in rows:
                meta = row.chunk_meta or {}
                chunks.append(SourceChunk(
                    document_id=row.document_id,
                    chunk_id=row.chunk_id,
                    doc_title=row.doc_title,
                    doc_type=row.doc_type,
                    citation=row.citation,
                    act_name=row.act_name or meta.get("act"),
                    section=meta.get("section"),
                    chapter=meta.get("chapter"),
                    court=row.court,
                    date_of_decision=str(row.date_of_decision) if row.date_of_decision else None,
                    chunk_text=row.chunk_text,
                    is_good_law=bool(row.chunk_good_law and row.doc_good_law),
                    is_active_statute=bool(row.is_active_statute),
                    relevance_score=float(row.similarity) if row.similarity is not None else 0.0,
                    notes=meta.get("notes")
                ))
            return chunks
        except Exception as e:
            logger.warning(f"Dense vector search failed ({e}), continuing with sparse fallback.")
            await self.session.rollback()
            return []

    async def _sparse_search(self, query_text: str, intent: Optional[QueryIntent] = None) -> List[SourceChunk]:
        """
        PostgreSQL search with flexible token matching, intent keywords, and ILIKE fallback.
        """
        try:
            # Extract clean words
            raw_words = [w.lower() for w in query_text.replace("'", " ").replace(",", " ").replace(".", " ").replace("?", " ").replace("₹", " ").split() if len(w) >= 3 and not w.isdigit()]
            stop_words = {"what", "is", "the", "for", "and", "under", "new", "how", "do", "file", "from", "in", "to", "of", "an", "can", "are", "about", "with", "took", "but", "by", "promising"}
            filtered_words = [w for w in raw_words if w not in stop_words]
            
            clean_search_text = " ".join(filtered_words[:6]) if filtered_words else query_text

            # Include intent extracted sections e.g. "318", "173"
            extra_keywords = []
            if intent:
                for sec in intent.extracted_sections:
                    clean_s = sec.lower().replace("section", "").replace("article", "").strip()
                    if clean_s:
                        extra_keywords.append(clean_s)
                for act in intent.extracted_acts:
                    if "nyaya" in act.lower():
                        extra_keywords.append("nyaya")
                    elif "nagarik" in act.lower():
                        extra_keywords.append("nagarik")

            kw1 = extra_keywords[0] if len(extra_keywords) > 0 else (filtered_words[0] if filtered_words else "cheating")
            kw2 = extra_keywords[1] if len(extra_keywords) > 1 else (filtered_words[1] if len(filtered_words) > 1 else kw1)
            kw3 = extra_keywords[2] if len(extra_keywords) > 2 else kw1

            sql = text("""
                SELECT 
                    c.id AS chunk_id,
                    c.document_id,
                    c.chunk_text,
                    c.metadata AS chunk_meta,
                    c.is_good_law AS chunk_good_law,
                    d.title AS doc_title,
                    d.doc_type,
                    d.citation,
                    d.court,
                    d.bench,
                    d.date_of_decision,
                    d.act_name,
                    d.is_good_law AS doc_good_law,
                    d.is_active_statute,
                    ts_rank_cd(c.tsv_content, plainto_tsquery('english', :search_text)) AS rank
                FROM legal_chunks c
                JOIN legal_documents d ON c.document_id = d.id
                WHERE c.tsv_content @@ plainto_tsquery('english', :search_text)
                   OR c.chunk_text ILIKE '%' || :kw1 || '%'
                   OR c.chunk_text ILIKE '%' || :kw2 || '%'
                   OR c.chunk_text ILIKE '%' || :kw3 || '%'
                ORDER BY rank DESC, c.chunk_index ASC
                LIMIT :limit
            """)
            result = await self.session.execute(sql, {
                "search_text": clean_search_text,
                "kw1": kw1,
                "kw2": kw2,
                "kw3": kw3,
                "limit": self.top_k
            })
            rows = result.fetchall()

            chunks: List[SourceChunk] = []
            for row in rows:
                meta = row.chunk_meta or {}
                score = float(row.rank) if row.rank is not None and row.rank > 0 else 0.5
                chunks.append(SourceChunk(
                    document_id=row.document_id,
                    chunk_id=row.chunk_id,
                    doc_title=row.doc_title,
                    doc_type=row.doc_type,
                    citation=row.citation,
                    act_name=row.act_name or meta.get("act"),
                    section=meta.get("section"),
                    chapter=meta.get("chapter"),
                    court=row.court,
                    date_of_decision=str(row.date_of_decision) if row.date_of_decision else None,
                    chunk_text=row.chunk_text,
                    is_good_law=bool(row.chunk_good_law and row.doc_good_law),
                    is_active_statute=bool(row.is_active_statute),
                    relevance_score=score,
                    notes=meta.get("notes")
                ))
            return chunks
        except Exception as e:
            logger.warning(f"Sparse search failed ({e}).")
            await self.session.rollback()
            return []

    def _reciprocal_rank_fusion(
        self,
        dense_results: List[SourceChunk],
        sparse_results: List[SourceChunk]
    ) -> List[SourceChunk]:
        """
        Combines rankings from dense and sparse search using Reciprocal Rank Fusion (RRF).
        RRF Score(d) = sum(1 / (k + rank))
        """
        scores: Dict[str, float] = {}
        chunk_map: Dict[str, SourceChunk] = {}

        # Dense ranks
        for rank, chunk in enumerate(dense_results):
            cid = str(chunk.chunk_id)
            scores[cid] = scores.get(cid, 0.0) + (1.0 / (self.rrf_k + rank + 1))
            chunk_map[cid] = chunk

        # Sparse ranks
        for rank, chunk in enumerate(sparse_results):
            cid = str(chunk.chunk_id)
            scores[cid] = scores.get(cid, 0.0) + (1.0 / (self.rrf_k + rank + 1))
            if cid not in chunk_map:
                chunk_map[cid] = chunk

        # Sort combined results by RRF score
        sorted_cids = sorted(scores.keys(), key=lambda cid: scores[cid], reverse=True)
        
        final_list = []
        for cid in sorted_cids:
            chunk = chunk_map[cid]
            chunk.relevance_score = round(scores[cid] * 100.0, 4)
            final_list.append(chunk)

        return final_list
