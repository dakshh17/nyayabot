"""
Tests for scenario classification and multi-issue response composition.

Covers:
  - Multi-issue query (false marriage + cheating + extortion + zero FIR + anticipatory bail)
  - Single-issue isolation for all 11 scenario types
  - "recordings" false-positive regression (must not trigger privacy_21)
  - Shopkeeper template leakage regression
"""
import uuid
import pytest
from src.models.schemas import IncidentTimeline, PersonaEnum, QueryIntent, SourceChunk
from src.services.generator import LegalGenerator


# ── Helpers ──────────────────────────────────────────────────────────

def _src(section, act_name="Bharatiya Nyaya Sanhita",
         doc_title="Bharatiya Nyaya Sanhita, 2023",
         chunk_text="Operative statutory text for testing purposes.",
         is_good_law=True):
    """Shorthand factory for SourceChunk."""
    return SourceChunk(
        document_id=uuid.uuid4(),
        chunk_id=uuid.uuid4(),
        doc_title=doc_title,
        doc_type="statute",
        act_name=act_name,
        section=section,
        chunk_text=chunk_text,
        is_good_law=is_good_law,
        is_active_statute=True,
        relevance_score=0.9,
    )


def _intent(persona=PersonaEnum.CITIZEN, acts=None, sections=None):
    return QueryIntent(
        persona=persona,
        extracted_acts=acts or [],
        extracted_sections=sections or [],
        incident_timeline=IncidentTimeline(is_pre_july_2024=False),
        search_query_optimized="test",
        confidence=0.95,
    )


def _generate(query, sources, intent=None, advisories=None):
    """Run the synthetic fallback generator and return joined output text."""
    gen = LegalGenerator(client=None)
    intent = intent or _intent()
    parts = gen._generate_synthetic_grounded_response(
        query, intent, sources, advisories or []
    )
    return "".join(parts)


def _classify(query, sources):
    """Run classifier and return list of matched scenario dicts."""
    gen = LegalGenerator(client=None)
    return gen._classify_scenario(query, sources)


# ── Multi-issue: the exact repro query from the bug report ───────────

MULTI_ISSUE_QUERY = (
    "My boyfriend promised to marry me and we were in a physical relationship "
    "for two years. He also took Rs 15 lakh from me saying he needed it for his "
    "business. Now he is threatening to leak intimate recordings of us unless I "
    "give him more money. He has blocked my number and disappeared. I want to "
    "file a Zero FIR at my local police station and also need anticipatory bail "
    "because his family is threatening to file a false dowry case against me."
)

MULTI_ISSUE_SOURCES = [
    _src("69", chunk_text="Whoever by deceitful means or by making a promise to marry to a woman without any intention of fulfilling the same, and has sexual intercourse with her, shall be punished."),
    _src("318", chunk_text="Whoever cheats and thereby dishonestly induces the person deceived to deliver any property shall be punished with imprisonment which may extend to seven years."),
    _src("482", "Bharatiya Nagarik Suraksha Sanhita",
         "Bharatiya Nagarik Suraksha Sanhita, 2023",
         chunk_text="Where any person has reason to believe that he may be arrested on accusation of having committed a non-bailable offence, he may apply for anticipatory bail."),
    _src("173", "Bharatiya Nagarik Suraksha Sanhita",
         "Bharatiya Nagarik Suraksha Sanhita, 2023",
         chunk_text="Every information relating to the commission of a cognizable offence, irrespective of area, shall be registered as Zero FIR."),
]


class TestMultiIssueClassification:
    """Classifier must return multiple scored matches for multi-issue queries."""

    def test_classifier_returns_multiple_scenarios(self):
        matches = _classify(MULTI_ISSUE_QUERY, MULTI_ISSUE_SOURCES)
        names = {m["name"] for m in matches}
        assert "false_marriage" in names, f"Expected false_marriage in {names}"
        assert "anticipatory_bail_oppose" in names, f"Expected anticipatory_bail_oppose in {names}"
        # privacy_21 must NOT trigger (no covert surveillance in this query)
        assert "privacy_21" not in names, f"privacy_21 should not match: {names}"

    def test_classifier_returns_scored_dicts(self):
        matches = _classify(MULTI_ISSUE_QUERY, MULTI_ISSUE_SOURCES)
        assert len(matches) >= 2, "Multi-issue query should yield 2+ scenario matches"
        for m in matches:
            assert "name" in m
            assert "score" in m
            assert "evidence" in m
            assert isinstance(m["score"], (int, float))
            assert m["score"] > 0

    def test_output_contains_section_69(self):
        output = _generate(MULTI_ISSUE_QUERY, MULTI_ISSUE_SOURCES)
        assert "69" in output, "Output must reference Section 69 BNS (false promise of marriage)"

    def test_output_contains_section_318(self):
        output = _generate(MULTI_ISSUE_QUERY, MULTI_ISSUE_SOURCES)
        assert "318" in output, "Output must reference Section 318 BNS (cheating)"

    def test_output_contains_anticipatory_bail(self):
        output = _generate(MULTI_ISSUE_QUERY, MULTI_ISSUE_SOURCES)
        lower = output.lower()
        assert "anticipatory bail" in lower or "482" in output, \
            "Output must address anticipatory bail"

    def test_output_contains_zero_fir(self):
        output = _generate(MULTI_ISSUE_QUERY, MULTI_ISSUE_SOURCES)
        lower = output.lower()
        assert "zero fir" in lower or "173" in output, \
            "Output must address Zero FIR procedure"

    def test_output_does_not_contain_phone_tapping_template(self):
        output = _generate(MULTI_ISSUE_QUERY, MULTI_ISSUE_SOURCES)
        assert "employer is recording your private phone calls" not in output
        assert "Puttaswamy" not in output
        assert "workplace monitoring" not in output.lower()

# ── New False Implications & Cyber Extortion Tests ────────────────────

class TestFalseImplicationClassification:
    def test_false_implication_and_cheating(self):
        query = (
            "A business rival filed a false cheating FIR against me for a deal "
            "that went sour. The police just called me in for questioning. "
            "I need anticipatory bail and want to quash the FIR."
        )
        sources = [
            _src("318", chunk_text="Whoever cheats..."),
            _src("482", chunk_text="Anticipatory bail..."),
        ]
        matches = _classify(query, sources)
        names = {m["name"] for m in matches}
        assert "cheating_fraud" in names, "Must detect cheating_fraud"
        assert "anticipatory_bail_oppose" in names, "Must detect anticipatory_bail"

class TestCyberExtortionClassification:
    def test_deepfake_extortion_and_defamation(self):
        query = (
            "Someone created a deepfake video of me and is threatening to leak it "
            "unless I pay extortion money. This is severely damaging my reputation and causing defamation."
        )
        sources = [
            _src("66E", chunk_text="privacy violation..."),
            _src("356", chunk_text="defamation..."),
            _src("308", chunk_text="extortion...")
        ]
        matches = _classify(query, sources)
        names = {m["name"] for m in matches}
        assert "cyber_extortion" in names, "Must detect cyber_extortion"
        assert "defamation" in names, "Must detect defamation"


# ── "recordings" false-positive regression ───────────────────────────

class TestRecordingsFalsePositive:
    """The word 'recordings' in an extortion/blackmail context must NOT
    trigger the privacy_21 (workplace phone tapping) scenario."""

    def test_classifier_excludes_privacy_21(self):
        query = (
            "He is threatening to leak intimate recordings of us on social "
            "media and demanding five lakh rupees to not publish them."
        )
        sources = [_src("308", chunk_text="Whoever puts any person in fear of injury and thereby dishonestly induces...")]
        matches = _classify(query, sources)
        names = {m["name"] for m in matches}
        assert "privacy_21" not in names

    def test_output_has_no_surveillance_content(self):
        query = (
            "Someone has private recordings of me and is blackmailing me "
            "to pay money otherwise they will upload the recordings online."
        )
        sources = [_src("308", chunk_text="Extortion provisions...")]
        output = _generate(query, sources)
        assert "employer is recording" not in output.lower()
        assert "phone tapping" not in output.lower()
        assert "covert surveillance" not in output.lower()


# ── Shopkeeper template leakage regression ───────────────────────────

@pytest.mark.parametrize("query", [
    "My boyfriend promised to marry me and took Rs 10 lakh, now he has disappeared",
    "Someone is blackmailing me with intimate photos and demanding money",
    "Can a person accused of defamation get anticipatory bail under BNSS?",
    "What is the punishment for mob lynching under BNS Section 103?",
    "Is adultery still a criminal offence after Joseph Shine?",
    "Is consensual same-sex conduct between adults a crime after Navtej Johar?",
])
def test_shopkeeper_template_never_leaks(query):
    """The hardcoded shopkeeper/Rs50000 wording must never appear for
    any query that is not actually about that exact fact pattern."""
    sources = [_src("318", chunk_text="Whoever cheats...")]
    output = _generate(query, sources)
    assert "shopkeeper" not in output.lower()
    assert "\u20b950,000" not in output  # ₹50,000


# ── Single-issue scenario isolation tests ────────────────────────────

class TestSingleScenarioIsolation:
    """Each scenario type in isolation should produce ONLY its own
    template content without cross-contamination from other scenarios."""

    def test_adultery_497(self):
        query = "My husband filed a criminal adultery case. Can adultery still be prosecuted after Joseph Shine?"
        sources = [_src(None, None, "Joseph Shine v. Union of India",
                        chunk_text="Section 497 IPC declared unconstitutional by Constitution Bench")]
        output = _generate(query, sources)
        assert "adultery" in output.lower() or "497" in output
        assert "Section 69" not in output
        assert "phone tapping" not in output.lower()

    def test_privacy_21(self):
        query = "My employer is secretly recording my phone calls at work without my consent. Is this legal?"
        sources = [_src("Article 21", None, "Constitution of India, 1950",
                        chunk_text="No person shall be deprived of his life or personal liberty except according to procedure established by law.")]
        output = _generate(query, sources)
        assert "privacy" in output.lower() or "Article 21" in output
        assert "cheating" not in output.lower()
        assert "Section 69" not in output

    def test_section_377(self):
        query = "Is homosexual conduct between consenting adults still a crime under Section 377 after Navtej Singh Johar?"
        sources = [_src(None, None, "Navtej Singh Johar and Ors. v. Union of India and Ors.",
                        chunk_text="Section 377 IPC insofar as it criminalises consensual sexual conduct between adults...")]
        output = _generate(query, sources)
        assert "377" in output or "navtej" in output.lower()
        assert "shopkeeper" not in output.lower()
        assert "adultery" not in output.lower()

    def test_mob_lynching(self):
        query = "A mob lynched my cousin based on caste rumours. Police is not registering FIR."
        sources = [_src("103", chunk_text="Whoever commits murder shall be punished with death or imprisonment for life.")]
        output = _generate(query, sources)
        assert "mob" in output.lower() or "103" in output
        assert "defamation" not in output.lower()
        assert "adultery" not in output.lower()

    def test_anticipatory_bail_seek(self):
        query = "My client needs anticipatory bail under Section 482 BNSS before arrest in a non-bailable case."
        sources = [_src("482", "Bharatiya Nagarik Suraksha Sanhita",
                        "Bharatiya Nagarik Suraksha Sanhita, 2023",
                        chunk_text="Where any person has reason to believe that he may be arrested...")]
        output = _generate(query, sources)
        assert "anticipatory bail" in output.lower() or "482" in output
        assert "mob" not in output.lower()
        assert "adultery" not in output.lower()

    def test_defamation(self):
        query = "What is the punishment for criminal defamation under Section 356 BNS?"
        sources = [_src("356", chunk_text="Whoever defames another shall be punished with simple imprisonment for a term which may extend to two years.")]
        output = _generate(query, sources)
        assert "defamation" in output.lower() or "356" in output
        assert "adultery" not in output.lower()
        assert "mob" not in output.lower()

    def test_false_marriage(self):
        query = "A man had sexual intercourse with me under a false promise of marriage. What is Section 69 BNS?"
        sources = [_src("69", chunk_text="Whoever by deceitful means or by making a promise to marry...")]
        output = _generate(query, sources)
        assert "69" in output or "false promise" in output.lower() or "marriage" in output.lower()
        assert "phone tapping" not in output.lower()
        assert "adultery" not in output.lower()

    def test_cheating_fraud(self):
        query = "I paid money to a seller for goods but he disappeared after blocking my number and never delivered anything."
        sources = [_src("318", chunk_text="Whoever cheats and thereby dishonestly induces the person deceived to deliver property shall be punished.")]
        output = _generate(query, sources)
        assert "318" in output or "cheating" in output.lower()
        assert "adultery" not in output.lower()

    def test_zero_fir(self):
        query = "The police are refusing to register my FIR. How can I file a Zero FIR under Section 173 BNSS?"
        sources = [_src("173", "Bharatiya Nagarik Suraksha Sanhita",
                        "Bharatiya Nagarik Suraksha Sanhita, 2023",
                        chunk_text="Every information relating to the commission of a cognizable offence shall be registered.")]
        output = _generate(query, sources)
        assert "zero fir" in output.lower() or "173" in output

    def test_theft(self):
        query = "Someone stole my laptop and movable property from my house. What is the penalty for theft?"
        sources = [_src("303", chunk_text="Whoever commits theft shall be punished with imprisonment which may extend to three years.")]
        output = _generate(query, sources)
        assert "theft" in output.lower() or "303" in output
        assert "adultery" not in output.lower()

    def test_emergency_habeas(self):
        query = "During the Emergency, can habeas corpus be suspended? What did ADM Jabalpur hold?"
        sources = [_src(None, None, "ADM Jabalpur v. Shivkant Shukla",
                        chunk_text="In view of the Presidential Order issued under Article 359(1)...")]
        output = _generate(query, sources)
        assert "emergency" in output.lower() or "habeas corpus" in output.lower()
        assert "cheating" not in output.lower()
