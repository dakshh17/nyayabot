from typing import Any, Dict, List


class StructuralChunker:
    """
    Structure-aware chunking engine that preserves legal hierarchy,
    statutory context (Act, Chapter, Section), and judicial ratios.
    """

    def __init__(self, max_chunk_chars: int = 2000, overlap_chars: int = 200):
        self.max_chunk_chars = max_chunk_chars
        self.overlap_chars = overlap_chars

    def chunk_statute_section(self, section_data: Dict[str, Any]) -> List[Dict[str, Any]]:
        """
        Creates semantic chunks for a statute section, keeping header context attached.
        """
        act_name = section_data.get("act_name", "")
        section_num = section_data.get("section", "")
        title = section_data.get("title", "")
        chapter = section_data.get("chapter", "")
        full_text = section_data.get("text", "")

        header_prefix = f"[{act_name}] {title} ({chapter})\n\n"
        chunks = []

        if len(full_text) <= self.max_chunk_chars:
            chunks.append({
                "chunk_text": f"{header_prefix}{full_text}",
                "metadata": {
                    "act": act_name,
                    "section": section_num,
                    "chapter": chapter,
                    "title": title,
                    "structure_type": "statute_section"
                }
            })
        else:
            # Split into sub-chunks while maintaining the section header prefix
            paragraphs = full_text.split("\n\n")
            current_buffer = header_prefix
            part = 1

            for p in paragraphs:
                if len(current_buffer) + len(p) + 2 > self.max_chunk_chars:
                    chunks.append({
                        "chunk_text": current_buffer.strip(),
                        "metadata": {
                            "act": act_name,
                            "section": section_num,
                            "chapter": chapter,
                            "title": f"{title} (Part {part})",
                            "structure_type": "statute_section_part",
                            "part": part
                        }
                    })
                    part += 1
                    current_buffer = header_prefix + p + "\n\n"
                else:
                    current_buffer += p + "\n\n"

            if current_buffer.strip() != header_prefix.strip():
                chunks.append({
                    "chunk_text": current_buffer.strip(),
                    "metadata": {
                        "act": act_name,
                        "section": section_num,
                        "chapter": chapter,
                        "title": f"{title} (Part {part})",
                        "structure_type": "statute_section_part",
                        "part": part
                    }
                })

        return chunks

    def chunk_judgment_segment(self, segment_data: Dict[str, Any]) -> List[Dict[str, Any]]:
        """
        Creates semantic chunks for judicial opinions, preserving bench and segment tags.
        """
        title = segment_data.get("title", "")
        citation = segment_data.get("citation", "")
        court = segment_data.get("court", "")
        bench = segment_data.get("bench", "")
        segment_type = segment_data.get("segment_type", "RATIO")
        text = segment_data.get("text", "")

        header_prefix = f"[{court or 'Supreme Court'} - {citation or title}] [{segment_type}]\n\n"
        chunks = []

        if len(text) <= self.max_chunk_chars:
            chunks.append({
                "chunk_text": f"{header_prefix}{text}",
                "metadata": {
                    "doc_title": title,
                    "citation": citation,
                    "court": court,
                    "bench": bench,
                    "segment_type": segment_type,
                    "structure_type": "judgment_segment"
                }
            })
        else:
            paragraphs = text.split("\n\n")
            current_buffer = header_prefix
            part = 1

            for p in paragraphs:
                if len(current_buffer) + len(p) + 2 > self.max_chunk_chars:
                    chunks.append({
                        "chunk_text": current_buffer.strip(),
                        "metadata": {
                            "doc_title": title,
                            "citation": citation,
                            "court": court,
                            "bench": bench,
                            "segment_type": segment_type,
                            "structure_type": "judgment_segment_part",
                            "part": part
                        }
                    })
                    part += 1
                    current_buffer = header_prefix + p + "\n\n"
                else:
                    current_buffer += p + "\n\n"

            if current_buffer.strip() != header_prefix.strip():
                chunks.append({
                    "chunk_text": current_buffer.strip(),
                    "metadata": {
                        "doc_title": title,
                        "citation": citation,
                        "court": court,
                        "bench": bench,
                        "segment_type": segment_type,
                        "structure_type": "judgment_segment_part",
                        "part": part
                    }
                })

        return chunks
