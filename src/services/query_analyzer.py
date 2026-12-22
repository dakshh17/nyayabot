import datetime
import json
import logging
import re
from typing import Optional
from openai import AsyncOpenAI

from src.core.config import get_settings
from src.models.schemas import IncidentTimeline, PersonaEnum, QueryIntent

logger = logging.getLogger(__name__)
settings = get_settings()


class QueryAnalyzer:
    """
    Parses user queries using Gemini 1.5 Flash to extract intent, persona,
    statutory sections, case citations, and incident timeline for retroactivity routing.
    """

    def __init__(self, client: Optional[AsyncOpenAI] = None, use_llm: bool = True):
        self.model = settings.OPENROUTER_FLASH_MODEL
        self.use_llm = use_llm
        if not use_llm:
            self.client = None
        elif client is not None:
            self.client = client
        elif settings.OPENROUTER_API_KEY and settings.OPENROUTER_API_KEY != "dummy_key_for_dev":
            self.client = AsyncOpenAI(base_url="https://openrouter.ai/api/v1", api_key=settings.OPENROUTER_API_KEY, timeout=30.0)
        else:
            self.client = None

    async def analyze_query(
        self,
        query: str,
        preferred_persona: Optional[PersonaEnum] = None,
        provided_incident_date: Optional[str] = None
    ) -> QueryIntent:
        """
        Analyzes the user's legal query and extracts structured intent.
        """
        # If provided explicitly, check retroactivity
        if provided_incident_date:
            try:
                inc_date = datetime.date.fromisoformat(provided_incident_date)
                cutoff = datetime.date.fromisoformat(settings.RETROACTIVITY_CUTOFF_DATE)
                is_pre = inc_date < cutoff
                timeline = IncidentTimeline(
                    is_pre_july_2024=is_pre,
                    detected_date=provided_incident_date,
                    reason=f"Explicitly specified incident date {provided_incident_date} ({'Pre' if is_pre else 'Post'}-July 1, 2024)."
                )
            except Exception:
                timeline = self._heuristic_timeline_check(query)
        else:
            timeline = self._heuristic_timeline_check(query)

        # Fast heuristic extraction for baseline
        acts, sections, citations = self._extract_regex_entities(query)

        # Call OpenRouter (OpenAI SDK) if enabled and configured
        if self.use_llm and self.client and settings.OPENROUTER_API_KEY and settings.OPENROUTER_API_KEY != "dummy_key_for_dev":
            try:
                prompt = f"""You are a Legal Intent Classifier for the Indian Legal System.
Analyze the user query: "{query}"

Respond ONLY with a valid, concise JSON object (max 5 items per array, search_query_optimized under 25 words) matching this exact schema:
{{
  "persona": "citizen" or "advocate",
  "extracted_acts": ["list of statutes/acts mentioned or relevant e.g. BNS, IPC, CrPC, BNSS, Constitution"],
  "extracted_sections": ["list of section numbers e.g. 318, 420, 377, Article 21"],
  "extracted_citations": ["list of court citations or case names e.g. Puttaswamy, Navtej Johar, (2018) 10 SCC 1"],
  "incident_date": "YYYY-MM-DD" or null,
  "is_pre_july_2024": boolean (true if the query clearly refers to an incident occurring before July 1, 2024),
  "search_query_optimized": "Cleaned search query optimized for vector and keyword search",
  "confidence": 0.95
}}
"""
                req_kwargs = {
                    "model": self.model,
                    "messages": [{"role": "user", "content": prompt}],
                    "temperature": 0.1,
                    "max_tokens": 768,
                }
                if "nemotron" in self.model.lower() or self.model.endswith(":free"):
                    req_kwargs["extra_body"] = {"reasoning": {"effort": "none"}}
                else:
                    req_kwargs["response_format"] = {"type": "json_object"}

                response = await self.client.chat.completions.create(**req_kwargs)

                if response.choices and response.choices[0].message.content:
                    raw_content = response.choices[0].message.content.strip()
                    raw_content = re.sub(r'^```(?:json)?\s*|\s*```$', '', raw_content, flags=re.I | re.S).strip()
                    data = json.loads(raw_content)
                    detected_persona = preferred_persona or (
                        PersonaEnum.ADVOCATE if data.get("persona") == "advocate" else PersonaEnum.CITIZEN
                    )
                    
                    return QueryIntent(
                        persona=detected_persona,
                        extracted_acts=list(set(acts + data.get("extracted_acts", []))),
                        extracted_sections=list(set(sections + data.get("extracted_sections", []))),
                        extracted_citations=list(set(citations + data.get("extracted_citations", []))),
                        incident_timeline=timeline,
                        search_query_optimized=data.get("search_query_optimized", query),
                        confidence=float(data.get("confidence", 0.9))
                    )
            except Exception as e:
                logger.warning(f"OpenRouter query analysis error ({e}), falling back to deterministic extraction.")

        # Fallback Intent
        return QueryIntent(
            persona=preferred_persona or self._detect_persona_heuristic(query),
            extracted_acts=acts,
            extracted_sections=sections,
            extracted_citations=citations,
            incident_timeline=timeline,
            search_query_optimized=query.strip(),
            confidence=0.85
        )

    def _extract_regex_entities(self, text: str) -> tuple[list[str], list[str], list[str]]:
        acts: list[str] = []
        sections: list[str] = []
        citations: list[str] = []
        text_lower = text.lower()

        # Detect Acts
        if re.search(r'\b(bns|bharatiya nyaya sanhita)\b', text, re.I):
            acts.append("Bharatiya Nyaya Sanhita")
        if re.search(r'\b(ipc|indian penal code)\b', text, re.I):
            acts.append("Indian Penal Code")
        if re.search(r'\b(bnss|bharatiya nagarik suraksha)\b', text, re.I):
            acts.append("Bharatiya Nagarik Suraksha Sanhita")
        if re.search(r'\b(crpc|code of criminal procedure)\b', text, re.I):
            acts.append("Code of Criminal Procedure")
        if re.search(r'\b(constitution|article\s+\d+|fundamental right)\b', text, re.I):
            acts.append("Constitution of India")

        # Legal Concept to Section/Act Bridge:
        # Cheating / Fraud
        if re.search(r'\b(cheat|cheated|cheating|fraud|scam|disappeared with money|took money|delivery of property)\b', text_lower):
            if "Bharatiya Nyaya Sanhita" not in acts and "Indian Penal Code" not in acts:
                acts.append("Bharatiya Nyaya Sanhita")
            sections.append("Section 318")

        # Zero FIR / Police Complaint
        if re.search(r'\b(zero fir|fir|police station|police refuse|complaint|e-fir|cognizable)\b', text_lower):
            if "Bharatiya Nagarik Suraksha Sanhita" not in acts:
                acts.append("Bharatiya Nagarik Suraksha Sanhita")
            sections.append("Section 173")

        # Theft / Stolen
        if re.search(r'\b(theft|stolen|stealing|robbed|movable property)\b', text_lower):
            acts.append("Bharatiya Nyaya Sanhita")
            sections.append("Section 303")

        # Murder / Mob Lynching
        if re.search(r'\b(murder|killed|mob lynching|lynching)\b', text_lower):
            acts.append("Bharatiya Nyaya Sanhita")
            sections.append("Section 103")

        # Defamation
        if re.search(r'\b(defamation|defame|reputation|slander|libel)\b', text_lower):
            acts.append("Bharatiya Nyaya Sanhita")
            sections.append("Section 356")

        # False Promise of Marriage / Section 69
        if re.search(r'\b(promise to marry|false promise|deceitful means)\b', text_lower):
            acts.append("Bharatiya Nyaya Sanhita")
            sections.append("Section 69")

        # Anticipatory Bail
        if re.search(r'\b(anticipatory bail|arrest apprehension|non-bailable bail)\b', text_lower):
            acts.append("Bharatiya Nagarik Suraksha Sanhita")
            sections.append("Section 482")

        # Article 21 / Privacy / Liberty
        if re.search(r'\b(privacy|right to privacy|life and personal liberty|dignity|phone tapping)\b', text_lower):
            acts.append("Constitution of India")
            sections.append("Article 21")
            citations.append("Justice K.S. Puttaswamy v. Union of India")

        # Emergency / ADM Jabalpur
        if re.search(r'\b(emergency|habeas corpus|adm jabalpur|shivkant)\b', text_lower):
            acts.append("Constitution of India")
            sections.append("Article 21")
            citations.append("ADM Jabalpur v. Shivkant Shukla")
            citations.append("Justice K.S. Puttaswamy v. Union of India")

        # Section 377 / Consensual Acts
        if re.search(r'\b(377|unnatural|homosexual|consensual|koushal|navtej)\b', text_lower):
            sections.append("Section 377")
            citations.append("Navtej Singh Johar v. Union of India")
            citations.append("Suresh Kumar Koushal v. Naz Foundation")

        # Adultery / Section 497
        if re.search(r'\b(adultery|497|joseph shine|sowmithri)\b', text_lower):
            sections.append("Section 497")
            citations.append("Joseph Shine v. Union of India")

        # Explicit Section & Article numbers
        sec_matches = re.findall(r'\b(?:Section|Sec\.?|s\.)\s*(\d+[A-Z]?)\b', text, re.I)
        for s in sec_matches:
            sections.append(f"Section {s}")
        
        art_matches = re.findall(r'\b(?:Article|Art\.?)\s*(\d+[A-Z]?)\b', text, re.I)
        for a in art_matches:
            sections.append(f"Article {a}")

        return list(set(acts)), list(set(sections)), list(set(citations))

    def _heuristic_timeline_check(self, text: str) -> IncidentTimeline:
        # Check for spanning offense first
        spanning_pattern = r'\b(?:since|from|between)\s+(?:19\d\d|20\d\d).*?(?:till|to|until|and)\s+(?:now|202[4-9])'
        if re.search(spanning_pattern, text, re.I) or re.search(r'\bspanning|continuous(?:ly)?\b', text, re.I):
            # Verify it actually spans the July 2024 boundary
            has_pre = bool(re.search(r'\b(19\d\d|20[01]\d|202[0-3])\b', text))
            has_post = bool(re.search(r'\b(202[5-9])\b', text)) or re.search(r'(?:now|today|present|currently)', text, re.I)
            if has_pre and has_post:
                return IncidentTimeline(
                    is_pre_july_2024=None,
                    is_spanning=True,
                    detected_date="Spanning",
                    reason="Query explicitly references a continuous or spanning offense across the July 2024 boundary."
                )

        # --- Natural language month parsing for year 2024 ---
        pre_july_months = r'(?:january|february|march|april|may|june|jan|feb|mar|apr|jun)'
        post_july_months = r'(?:july|august|september|october|november|december|jul|aug|sep|sept|oct|nov|dec)'

        # "May 2024", "June 2024", "January 2024", etc.  → pre-July 2024
        pre_2024_month = re.search(rf'\b{pre_july_months}\s+(?:\d{{1,2}},?\s+)?2024\b', text, re.I)
        # "July 2024", "August 2024", "September 2024", etc.  → post-July 2024
        post_2024_month = re.search(rf'\b{post_july_months}\s+(?:\d{{1,2}},?\s+)?2024\b', text, re.I)
        # "July 10, 2024" etc. — need to check day: July 1+ is post
        july_day_match = re.search(r'\bjuly\s+(\d{1,2}),?\s+2024\b', text, re.I)

        # Relative date indicators (always map to post-July 2024 since current date is Aug 2026)
        relative_post = re.search(r'\b(?:yesterday|today|last\s+(?:week|month|night)|this\s+(?:week|month)|just\s+now|recently|recently)\b', text, re.I)

        # ISO format dates
        pre_iso = re.search(r'\b(2024-(?:0[1-6])-(?:[0-2]\d|3[01]))\b', text)
        post_iso = re.search(r'\b(2024-(?:0[7-9]|1[0-2])-(?:[0-2]\d|3[01]))\b', text)

        # Year-only captures (excluding 2024 which needs month context)
        pre_years = re.findall(r'\b(19\d\d|20[01]\d|202[0-3])\b', text)
        post_years = re.findall(r'\b(202[5-9])\b', text)

        # Explicit phrasing
        explicit_pre = re.search(r'before july (?:1,? )?2024|prior to july 2024|under (?:the )?old law|old ipc|under ipc', text, re.I)
        explicit_post = re.search(r'after july (?:1,? )?2024|under (?:the )?new law|new bns|under bns|under bnss', text, re.I)

        # --- Decision logic ---

        # Strong pre-July signals
        is_pre = bool(pre_years or pre_iso or pre_2024_month or explicit_pre)
        # Strong post-July signals
        is_post = bool(post_years or post_iso or post_2024_month or explicit_post or relative_post)

        # Handle July day specifically: July 1+ = post
        if july_day_match:
            day = int(july_day_match.group(1))
            if day >= 1:
                is_post = True
            # July itself without day → treat as boundary, post
            
        # Bare "2024" without month context — check if any other signal resolves it
        bare_2024 = re.search(r'\b2024\b', text) and not (pre_2024_month or post_2024_month or july_day_match or pre_iso or post_iso)

        # If both pre and post signals found → spanning
        if is_pre and is_post:
            return IncidentTimeline(
                is_pre_july_2024=None,
                is_spanning=True,
                detected_date="Spanning",
                reason="Query references dates both before and after July 1, 2024."
            )

        # Pre-July 2024
        if is_pre:
            detected = pre_iso.group(0) if pre_iso else (pre_2024_month.group(0) if pre_2024_month else (f"{pre_years[0]}" if pre_years else None))
            return IncidentTimeline(
                is_pre_july_2024=True,
                detected_date=detected,
                reason="Query references a date prior to July 1, 2024."
            )

        # Post-July 2024
        if is_post:
            detected = post_iso.group(0) if post_iso else (post_2024_month.group(0) if post_2024_month else (relative_post.group(0) if relative_post else (f"{post_years[0]}" if post_years else None)))
            return IncidentTimeline(
                is_pre_july_2024=False,
                detected_date=detected,
                reason="Query references a date on or after July 1, 2024."
            )

        # Bare "2024" without month → ambiguous but don't block; default to dual-path
        if bare_2024:
            return IncidentTimeline(
                is_pre_july_2024=None,
                is_spanning=True,
                detected_date="2024 (month unspecified)",
                reason="Year 2024 mentioned without month. Treating as dual-path (both IPC and BNS discussed)."
            )

        # Truly ambiguous / no date at all
        return IncidentTimeline(
            is_pre_july_2024=None,
            detected_date=None,
            reason="Ambiguous or missing date. Explicit clarification required."
        )

    def _detect_persona_heuristic(self, query: str) -> PersonaEnum:
        advocate_keywords = [
            "ratio decidendi", "obiter dicta", "locus standi", "per incuriam",
            "statutory interpretation", "bench strength", "sub-silentio", "ultra vires",
            "overrule", "quash", "scc citation", "special leave petition", "slp"
        ]
        query_lower = query.lower()
        if any(kw in query_lower for kw in advocate_keywords):
            return PersonaEnum.ADVOCATE
        return PersonaEnum.CITIZEN
