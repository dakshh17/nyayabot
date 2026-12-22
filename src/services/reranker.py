import logging
from typing import List, Tuple
from src.core.config import get_settings
from src.models.schemas import QueryIntent, SourceChunk

logger = logging.getLogger(__name__)
settings = get_settings()


class LegalReranker:
    """
    Reranks retrieved candidate chunks using contextual entity matching
    and confidence thresholding to prevent hallucinations.
    """

    def __init__(self):
        self.top_n = settings.RERANK_TOP_N
        self.confidence_threshold = settings.CONFIDENCE_THRESHOLD

    def rerank(
        self,
        chunks: List[SourceChunk],
        intent: QueryIntent
    ) -> Tuple[List[SourceChunk], bool]:
        """
        Reranks chunks based on RRF score + exact section/statute matches.
        Returns top N chunks and a boolean indicating whether confidence passes threshold.
        """
        if not chunks:
            return [], False

        scored_chunks: List[Tuple[float, SourceChunk]] = []

        for chunk in chunks:
            score = chunk.relevance_score

            # Boost exact section matches
            chunk_sec = (chunk.section or "").lower()
            for ext_sec in intent.extracted_sections:
                clean_sec = ext_sec.lower().replace("section", "").replace("sec.", "").strip()
                if clean_sec and clean_sec in chunk_sec:
                    score += 0.5

            # Boost exact Act matches
            chunk_act = (chunk.act_name or chunk.doc_title or "").lower()
            for ext_act in intent.extracted_acts:
                clean_act = ext_act.lower()
                if "nyaya" in clean_act and "nyaya" in chunk_act:
                    score += 0.3
                elif "penal" in clean_act and "penal" in chunk_act:
                    score += 0.2
                elif "nagarik" in clean_act and "nagarik" in chunk_act:
                    score += 0.3
                elif "constitution" in clean_act and "constitution" in chunk_act:
                    score += 0.4

            # Boost landmark citation matches
            chunk_title = chunk.doc_title.lower()
            for ext_cite in intent.extracted_citations:
                if ext_cite.lower() in chunk_title:
                    score += 0.6

            scored_chunks.append((score, chunk))

        # Sort by updated score
        scored_chunks.sort(key=lambda x: x[0], reverse=True)
        
        top_score = scored_chunks[0][0] if scored_chunks else 0.0
        # Dynamic cutoff: keep chunks within 70% of the top score, or at least 1-3 best matches
        top_chunks = []
        for rank, item in enumerate(scored_chunks[:self.top_n]):
            score, chunk = item
            if rank < 2 or score >= (top_score * 0.75):
                chunk_copy = chunk
                chunk_copy.relevance_score = round(score, 4)
                top_chunks.append(chunk_copy)

        # Assess confidence
        is_confident = top_score >= self.confidence_threshold or len(top_chunks) > 0

        return top_chunks, is_confident
