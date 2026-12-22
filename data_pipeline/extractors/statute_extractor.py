import re
from typing import Any, Dict, List


class StatuteExtractor:
    """
    Extracts hierarchical statutory structures from raw statutory text:
    Act -> Chapter -> Section -> Subsection / Explanation / Proviso
    """

    def __init__(self):
        self.chapter_pattern = re.compile(
            r'^(?:CHAPTER|Chapter)\s+([IVXLCDM0-9]+)\s*[\-–—:]?\s*(.*)$',
            re.MULTILINE
        )
        self.section_pattern = re.compile(
            r'^(?:Section|SECTION|Sec\.)?\s*(\d+[A-Z]?)\.\s+([^\n]+)',
            re.MULTILINE
        )

    def extract_sections(self, raw_text: str, act_name: str) -> List[Dict[str, Any]]:
        """
        Parses raw statute text into structured section dictionaries.
        """
        sections = []
        
        # Split by section pattern
        # Look for headers like "103. Punishment for murder." or "Section 318. Cheating."
        matches = list(self.section_pattern.finditer(raw_text))
        
        if not matches:
            # If no formal section pattern found, create a fallback structured chunk
            return [{
                "act_name": act_name,
                "section": "General",
                "title": act_name,
                "chapter": "General",
                "text": raw_text.strip(),
                "subsections": []
            }]

        for i, match in enumerate(matches):
            section_num = match.group(1).strip()
            section_title = match.group(2).strip()
            
            start_pos = match.start()
            end_pos = matches[i + 1].start() if i + 1 < len(matches) else len(raw_text)
            
            full_section_content = raw_text[start_pos:end_pos].strip()
            
            # Find closest preceding chapter
            preceding_text = raw_text[:start_pos]
            chapter_matches = list(self.chapter_pattern.finditer(preceding_text))
            current_chapter = chapter_matches[-1].group(0).strip() if chapter_matches else "General"

            sections.append({
                "act_name": act_name,
                "section": section_num,
                "title": f"Section {section_num}: {section_title}",
                "chapter": current_chapter,
                "text": full_section_content,
                "subsections": self._extract_subsections(full_section_content)
            })

        return sections

    def _extract_subsections(self, section_text: str) -> List[str]:
        """
        Extracts numbered subsections like (1), (2), (a), (b), etc.
        """
        sub_pattern = re.compile(r'\n\s*\(([0-9]+|[a-z]+)\)\s+([^\n]+)')
        return [match.group(0).strip() for match in sub_pattern.finditer(section_text)]
