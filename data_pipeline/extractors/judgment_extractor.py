import re
from typing import Any, Dict, List


class JudgmentExtractor:
    """
    Parses judicial opinions / court judgments into structured components:
    Facts, Issues, Submissions/Arguments, Ratio Decidendi, and Order/Holding.
    """

    def __init__(self):
        self.segment_headers = {
            "FACTS": re.compile(r'(?:^|\n)\s*(?:I\.|1\.|FACTS|BRIEF FACTS|BACKGROUND|FACTUAL MATRIX)\s*[:\-–\n]', re.IGNORECASE),
            "ISSUES": re.compile(r'(?:^|\n)\s*(?:II\.|2\.|ISSUES|QUESTIONS FOR CONSIDERATION|POINTS FOR DETERMINATION)\s*[:\-–\n]', re.IGNORECASE),
            "ARGUMENTS": re.compile(r'(?:^|\n)\s*(?:III\.|3\.|SUBMISSIONS|ARGUMENTS OF COUNSEL|CONTENTIONS)\s*[:\-–\n]', re.IGNORECASE),
            "RATIO": re.compile(r'(?:^|\n)\s*(?:IV\.|4\.|RATIO DECIDENDI|ANALYSIS|FINDINGS|DISCUSSION ON LAW|REASONING)\s*[:\-–\n]', re.IGNORECASE),
            "ORDER": re.compile(r'(?:^|\n)\s*(?:V\.|5\.|ORDER|CONCLUSION|DISPOSITION|OPERATIVE ORDER|HELD)\s*[:\-–\n]', re.IGNORECASE),
        }

    def extract_segments(
        self,
        judgment_text: str,
        title: str,
        citation: str | None = None,
        court: str | None = None,
        bench: str | None = None,
        decision_date: str | None = None
    ) -> List[Dict[str, Any]]:
        """
        Splits judgment text into structured segments with metadata.
        """
        segments: List[Dict[str, Any]] = []

        # Find header occurrences
        positions: List[tuple[int, str]] = []
        for segment_type, pattern in self.segment_headers.items():
            for match in pattern.finditer(judgment_text):
                positions.append((match.start(), segment_type))

        # Sort positions chronologically
        positions.sort(key=lambda x: x[0])

        if not positions:
            # If no clear headers, split into coherent ratio and summary chunks
            paragraphs = [p.strip() for p in judgment_text.split("\n\n") if len(p.strip()) > 40]
            for idx, p in enumerate(paragraphs):
                segments.append({
                    "title": f"{title} (Part {idx + 1})",
                    "citation": citation,
                    "court": court,
                    "bench": bench,
                    "date_of_decision": decision_date,
                    "segment_type": "RATIO" if idx > 0 else "FACTS",
                    "text": p,
                    "is_ratio": idx > 0
                })
            return segments

        # Extract segmented blocks
        for i, (pos, seg_type) in enumerate(positions):
            start_pos = pos
            end_pos = positions[i + 1][0] if i + 1 < len(positions) else len(judgment_text)
            content = judgment_text[start_pos:end_pos].strip()

            if len(content) > 30:
                segments.append({
                    "title": f"{title} - {seg_type.title()}",
                    "citation": citation,
                    "court": court,
                    "bench": bench,
                    "date_of_decision": decision_date,
                    "segment_type": seg_type,
                    "text": content,
                    "is_ratio": seg_type in ["RATIO", "ORDER"]
                })

        return segments
