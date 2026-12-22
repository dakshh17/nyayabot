import logging
from typing import List, Tuple
from src.models.schemas import IncidentTimeline, QueryIntent, SourceChunk

logger = logging.getLogger(__name__)

# Cross-statutory bridge dictionary (IPC/CrPC to BNS/BNSS)
STATUTE_TRANSITION_MAP = {
    "ipc 420": {"new_act": "Bharatiya Nyaya Sanhita, 2023", "new_sec": "Section 318(4)", "topic": "Cheating"},
    "ipc 378": {"new_act": "Bharatiya Nyaya Sanhita, 2023", "new_sec": "Section 303", "topic": "Theft"},
    "ipc 379": {"new_act": "Bharatiya Nyaya Sanhita, 2023", "new_sec": "Section 303", "topic": "Punishment for Theft"},
    "ipc 302": {"new_act": "Bharatiya Nyaya Sanhita, 2023", "new_sec": "Section 103", "topic": "Murder"},
    "ipc 499": {"new_act": "Bharatiya Nyaya Sanhita, 2023", "new_sec": "Section 356", "topic": "Defamation"},
    "ipc 500": {"new_act": "Bharatiya Nyaya Sanhita, 2023", "new_sec": "Section 356", "topic": "Punishment for Defamation"},
    "ipc 497": {"new_act": "None (Omitted)", "new_sec": "Struck Down", "topic": "Adultery (Decriminalized in Joseph Shine v. UOI)"},
    "ipc 377": {"new_act": "BNS / Decriminalized", "new_sec": "Consensual decriminalized", "topic": "Unnatural Offences (Navtej Johar)"},
    "crpc 154": {"new_act": "Bharatiya Nagarik Suraksha Sanhita, 2023", "new_sec": "Section 173", "topic": "Zero FIR / Cognizable Complaints"},
    "crpc 438": {"new_act": "Bharatiya Nagarik Suraksha Sanhita, 2023", "new_sec": "Section 482", "topic": "Anticipatory Bail"},
}


class AuthorityGuard:
    """
    Guards retrieval results against invalidated precedent, repealed statutes,
    and applies retroactivity routing for Indian criminal law (Pre- vs Post-July 1, 2024).
    """

    @staticmethod
    def filter_and_guard(
        chunks: List[SourceChunk],
        intent: QueryIntent
    ) -> Tuple[List[SourceChunk], List[str]]:
        """
        Filters out bad law, handles retroactivity, and generates transition advisory notes.
        """
        valid_chunks: List[SourceChunk] = []
        advisories: List[str] = []
        is_pre_2024 = intent.incident_timeline.is_pre_july_2024

        for chunk in chunks:
            # 1. Zero-Hallucination & Good Law Filter:
            # Suppress any chunk explicitly flagged as bad law
            if not chunk.is_good_law:
                logger.info(f"AuthorityGuard suppressed bad-law chunk: {chunk.doc_title} (ID: {chunk.chunk_id})")
                continue

            # 2. Retroactivity Routing:
            if not is_pre_2024:
                # Post-July 1, 2024 (or general current awareness):
                # Suppress inactive / repealed statutes (e.g. IPC 1860, CrPC 1973)
                if not chunk.is_active_statute and chunk.doc_type == "statute":
                    logger.info(f"AuthorityGuard suppressed repealed statute for post-2024 query: {chunk.doc_title}")
                    # Look up transition map for advisory
                    sec_key = f"ipc {chunk.section}".lower() if chunk.section else ""
                    if sec_key in STATUTE_TRANSITION_MAP:
                        target = STATUTE_TRANSITION_MAP[sec_key]
                        advisories.append(
                            f"Note: Section {chunk.section} IPC is repealed for offences after July 1, 2024. "
                            f"The reigning active provision is {target['new_sec']} of {target['new_act']}."
                        )
                    continue
            else:
                # Pre-July 1, 2024 incident:
                # Permit IPC / CrPC chunks, but attach cross-statute reference to new BNS codes
                if not chunk.is_active_statute and chunk.doc_type == "statute":
                    sec_key = f"ipc {chunk.section}".lower() if chunk.section else ""
                    if sec_key in STATUTE_TRANSITION_MAP:
                        target = STATUTE_TRANSITION_MAP[sec_key]
                        chunk.cross_reference_act = target["new_act"]
                        chunk.cross_reference_section = target["new_sec"]
                        chunk.notes = (
                            f"[Retroactivity Note: Since this incident occurred prior to July 1, 2024, "
                            f"it is substantively tried under IPC {chunk.section}. "
                            f"The corresponding modern provision is {target['new_sec']} BNS.]"
                        )

            valid_chunks.append(chunk)

        # Check for query-level cross references
        for act in intent.extracted_acts:
            for sec in intent.extracted_sections:
                clean_sec = sec.replace("Section", "").replace("Sec.", "").strip()
                key = f"ipc {clean_sec}".lower()
                if key in STATUTE_TRANSITION_MAP:
                    target = STATUTE_TRANSITION_MAP[key]
                    adv = (
                        f"Statutory Bridge: IPC Section {clean_sec} ({target['topic']}) -> "
                        f"Active Law: {target['new_sec']} of {target['new_act']}."
                    )
                    if adv not in advisories:
                        advisories.append(adv)

        return valid_chunks, advisories
