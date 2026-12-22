import asyncio
import datetime
import logging
import os
import sys
from typing import Dict, List
import uuid

# Ensure project root is in Python sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from sqlalchemy.ext.asyncio import AsyncSession
from src.core.database import AsyncSessionLocal, engine
from src.models.db_models import LegalChunk, LegalDocument, PrecedentGraph
from data_pipeline.chunkers.structural_chunker import StructuralChunker
from data_pipeline.chunkers.precedent_linker import PrecedentLinker
from data_pipeline.embedder import LegalEmbedder

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

chunker = StructuralChunker()
embedder = LegalEmbedder()


async def seed_database():
    """
    Seeds the database with foundational Indian legal statutes, constitutional provisions,
    landmark precedents, and precedent overruling links with full & partial scopes.
    """
    async with AsyncSessionLocal() as session:
        logger.info("Starting NyayaBot seed data ingestion...")

        # ----------------------------------------------------------------------
        # 1. Active Statutes (BNS 2023, BNSS 2023, Constitution)
        # ----------------------------------------------------------------------
        bns_doc = LegalDocument(
            id=uuid.uuid4(),
            doc_type="statute",
            title="Bharatiya Nyaya Sanhita, 2023",
            act_name="Bharatiya Nyaya Sanhita",
            citation="Act No. 45 of 2023",
            court=None,
            bench=None,
            date_of_decision=datetime.date(2023, 12, 25),
            is_good_law=True,
            is_active_statute=True,
            source_url="https://indiacode.nic.in",
            full_text="The Bharatiya Nyaya Sanhita, 2023 (BNS) consolidates and amends the law relating to offences in India."
        )
        session.add(bns_doc)

        bnss_doc = LegalDocument(
            id=uuid.uuid4(),
            doc_type="statute",
            title="Bharatiya Nagarik Suraksha Sanhita, 2023",
            act_name="Bharatiya Nagarik Suraksha Sanhita",
            citation="Act No. 46 of 2023",
            court=None,
            bench=None,
            date_of_decision=datetime.date(2023, 12, 25),
            is_good_law=True,
            is_active_statute=True,
            source_url="https://indiacode.nic.in",
            full_text="The Bharatiya Nagarik Suraksha Sanhita, 2023 (BNSS) governs the procedure for criminal investigation and trial."
        )
        session.add(bnss_doc)

        const_doc = LegalDocument(
            id=uuid.uuid4(),
            doc_type="constitution",
            title="Constitution of India, 1950",
            act_name="Constitution of India",
            citation="Constitution of India",
            court=None,
            bench=None,
            date_of_decision=datetime.date(1950, 1, 26),
            is_good_law=True,
            is_active_statute=True,
            source_url="https://legislative.gov.in/constitution-of-india",
            full_text="The Constitution of India is the supreme law of India."
        )
        session.add(const_doc)

        # ----------------------------------------------------------------------
        # 2. Repealed Statutes (IPC 1860, CrPC 1973) - For Pre-July 1, 2024 retroactivity
        # ----------------------------------------------------------------------
        ipc_doc = LegalDocument(
            id=uuid.uuid4(),
            doc_type="statute",
            title="Indian Penal Code, 1860 (Repealed / Pre-July 2024)",
            act_name="Indian Penal Code",
            citation="Act No. 45 of 1860",
            court=None,
            bench=None,
            date_of_decision=datetime.date(1860, 10, 6),
            is_good_law=False,  # Flagged as repealed by BNS 2023 for post-July 2024
            is_active_statute=False,
            source_url="https://indiacode.nic.in",
            full_text="The Indian Penal Code, 1860 was the official criminal code of India, repealed and replaced by BNS on July 1, 2024."
        )
        session.add(ipc_doc)

        crpc_doc = LegalDocument(
            id=uuid.uuid4(),
            doc_type="statute",
            title="Code of Criminal Procedure, 1973 (Repealed / Pre-July 2024)",
            act_name="Code of Criminal Procedure",
            citation="Act No. 2 of 1974",
            court=None,
            bench=None,
            date_of_decision=datetime.date(1974, 1, 25),
            is_good_law=False,
            is_active_statute=False,
            source_url="https://indiacode.nic.in",
            full_text="The Code of Criminal Procedure, 1973 was repealed and replaced by BNSS on July 1, 2024."
        )
        session.add(crpc_doc)

        # ----------------------------------------------------------------------
        # 3. Landmark Judgments & Precedents
        # ----------------------------------------------------------------------
        puttaswamy_doc = LegalDocument(
            id=uuid.uuid4(),
            doc_type="sc_judgment",
            title="Justice K.S. Puttaswamy (Retd.) and Anr. v. Union of India and Ors.",
            citation="(2017) 10 SCC 1",
            court="Supreme Court of India",
            bench="9-Judge Constitution Bench (J.S. Khehar C.J., J. Chelameswar, S.A. Bobde, R.K. Agrawal, R.F. Nariman, A.M. Sapre, D.Y. Chandrachud, S.K. Kaul, S. Abdul Nazeer JJ.)",
            date_of_decision=datetime.date(2017, 8, 24),
            is_good_law=True,
            is_active_statute=True,
            full_text="Right to Privacy is protected as an intrinsic part of the right to life and personal liberty under Article 21 and as a part of the freedoms guaranteed by Part III of the Constitution."
        )
        session.add(puttaswamy_doc)

        adm_jabalpur_doc = LegalDocument(
            id=uuid.uuid4(),
            doc_type="sc_judgment",
            title="Additional District Magistrate, Jabalpur v. Shivkant Shukla",
            citation="(1976) 2 SCC 521",
            court="Supreme Court of India",
            bench="5-Judge Bench (A.N. Ray C.J., H.R. Khanna, M.H. Beg, Y.V. Chandrachud, P.N. Bhagwati JJ.)",
            date_of_decision=datetime.date(1976, 4, 28),
            is_good_law=False,  # Fully overruled by Puttaswamy
            is_active_statute=False,
            full_text="Held that during an emergency proclaimed under Article 359, no person has any locus standi to move any writ petition under Article 226 for habeas corpus (Overruled by Puttaswamy)."
        )
        session.add(adm_jabalpur_doc)

        navtej_doc = LegalDocument(
            id=uuid.uuid4(),
            doc_type="sc_judgment",
            title="Navtej Singh Johar and Ors. v. Union of India and Ors.",
            citation="(2018) 10 SCC 1",
            court="Supreme Court of India",
            bench="5-Judge Constitution Bench (Dipak Misra C.J., R.F. Nariman, A.M. Khanwilkar, D.Y. Chandrachud, Indu Malhotra JJ.)",
            date_of_decision=datetime.date(2018, 9, 6),
            is_good_law=True,
            is_active_statute=True,
            full_text="Section 377 IPC, so far as it penalises consensual sexual acts of adults in private, is violative of Articles 14, 15, 19, and 21 of the Constitution. Suresh Koushal is overruled in so far as consensual acts are concerned."
        )
        session.add(navtej_doc)

        koushal_doc = LegalDocument(
            id=uuid.uuid4(),
            doc_type="sc_judgment",
            title="Suresh Kumar Koushal and Anr. v. Naz Foundation and Ors.",
            citation="(2014) 1 SCC 1",
            court="Supreme Court of India",
            bench="2-Judge Bench (G.S. Singhvi, S.J. Mukhopadhaya JJ.)",
            date_of_decision=datetime.date(2013, 12, 11),
            is_good_law=False,  # Partially overruled by Navtej Johar
            is_active_statute=False,
            full_text="Held that Section 377 IPC does not suffer from constitutional infirmity and that the LGBT community constitutes only a minuscule fraction of the population."
        )
        session.add(koushal_doc)

        joseph_shine_doc = LegalDocument(
            id=uuid.uuid4(),
            doc_type="sc_judgment",
            title="Joseph Shine v. Union of India",
            citation="(2018) 2 SCC 189",
            court="Supreme Court of India",
            bench="5-Judge Constitution Bench (Dipak Misra C.J., R.F. Nariman, A.M. Khanwilkar, D.Y. Chandrachud, Indu Malhotra JJ.)",
            date_of_decision=datetime.date(2018, 9, 27),
            is_good_law=True,
            is_active_statute=True,
            full_text="Section 497 of the Indian Penal Code (Adultery) is unconstitutional being violative of Articles 14, 15, and 21 of the Constitution. Sowmithri Vishnu overruled."
        )
        session.add(joseph_shine_doc)

        sowmithri_doc = LegalDocument(
            id=uuid.uuid4(),
            doc_type="sc_judgment",
            title="Sowmithri Vishnu v. Union of India",
            citation="(1985) Supp SCC 137",
            court="Supreme Court of India",
            bench="3-Judge Bench (Y.V. Chandrachud C.J., R.S. Pathak, A.N. Sen JJ.)",
            date_of_decision=datetime.date(1985, 5, 27),
            is_good_law=False,  # Overruled by Joseph Shine
            is_active_statute=False,
            full_text="Upheld the constitutionality of Section 497 IPC holding that the law does not envisage husband and wife as striking at each other with the weapon of criminal law."
        )
        session.add(sowmithri_doc)

        maneka_doc = LegalDocument(
            id=uuid.uuid4(),
            doc_type="sc_judgment",
            title="Maneka Gandhi v. Union of India",
            citation="(1978) 1 SCC 248",
            court="Supreme Court of India",
            bench="7-Judge Bench (M.H. Beg C.J., Y.V. Chandrachud, P.N. Bhagwati, V.R. Krishna Iyer, N.L. Untwalia, S. Murtaza Fazal Ali, P.S. Kailasam JJ.)",
            date_of_decision=datetime.date(1978, 1, 25),
            is_good_law=True,
            is_active_statute=True,
            full_text="Procedure established by law under Article 21 must be just, fair, and reasonable, and not arbitrary, fanciful, or oppressive. Articles 14, 19, and 21 form a golden triangle."
        )
        session.add(maneka_doc)

        await session.flush()

        # ----------------------------------------------------------------------
        # 4. Create Precedent Links (Graph Edges)
        # ----------------------------------------------------------------------
        linker = PrecedentLinker(session)

        # 4a. BNS REPEALS IPC (Statutory transition)
        await linker.add_precedent_edge(
            citing_doc_id=bns_doc.id,
            cited_doc_id=ipc_doc.id,
            relationship_type="REPEALS",
            scope="FULL",
            notes="BNS 2023 repeals and replaces the IPC 1860 with effect from July 1, 2024."
        )

        # 4b. BNSS REPEALS CrPC
        await linker.add_precedent_edge(
            citing_doc_id=bnss_doc.id,
            cited_doc_id=crpc_doc.id,
            relationship_type="REPEALS",
            scope="FULL",
            notes="BNSS 2023 repeals and replaces the CrPC 1973 with effect from July 1, 2024."
        )

        # 4c. Puttaswamy FULLY OVERRULES ADM Jabalpur
        await linker.add_precedent_edge(
            citing_doc_id=puttaswamy_doc.id,
            cited_doc_id=adm_jabalpur_doc.id,
            relationship_type="OVERRULES",
            scope="FULL",
            notes="ADM Jabalpur ruling that fundamental rights can be suspended during emergency is expressly overruled by 9-judge bench."
        )

        # 4d. Navtej Johar PARTIALLY OVERRULES Suresh Koushal
        await linker.add_precedent_edge(
            citing_doc_id=navtej_doc.id,
            cited_doc_id=koushal_doc.id,
            relationship_type="OVERRULES",
            scope="PARTIAL",
            affected_sections=["377", "consensual", "homosexuality", "decriminalization"],
            notes="Suresh Koushal overruled in so far as it sustained criminalization of consensual adult sexual acts under Section 377."
        )

        # 4e. Joseph Shine FULLY OVERRULES Sowmithri Vishnu
        await linker.add_precedent_edge(
            citing_doc_id=joseph_shine_doc.id,
            cited_doc_id=sowmithri_doc.id,
            relationship_type="OVERRULES",
            scope="FULL",
            affected_sections=["497", "adultery"],
            notes="Section 497 IPC struck down as unconstitutional; Sowmithri Vishnu overruled."
        )

        # ----------------------------------------------------------------------
        # 5. Populate Raw Chunks and Compute Embeddings
        # ----------------------------------------------------------------------
        raw_chunks_data: List[Dict] = []

        # --- BNS 2023 Chunks ---
        raw_chunks_data.append({
            "doc_id": bns_doc.id,
            "text": "[Bharatiya Nyaya Sanhita, 2023] Section 318. Cheating.\n\n(1) Whoever, by deceiving any person, fraudulently or dishonestly induces the person so deceived to deliver any property to any person, or to consent that any person shall retain any property, or intentionally induces the person so deceived to do or omit to do anything which he would not do or omit if he were not so deceived, and which act or omission causes or is likely to cause damage or harm to that person in body, mind, reputation or property, is said to 'cheat'.\n\n(2) Whoever cheats shall be punished with imprisonment of either description for a term which may extend to three years, or with fine, or with both.\n\n(4) Whoever cheats and thereby dishonestly induces the person deceived to deliver any property to any person, or to make, alter or destroy the whole or any part of a valuable security, or anything which is signed or sealed, and which is capable of being converted into a valuable security, shall be punished with imprisonment of either description for a term which may extend to seven years, and shall also be liable to fine.\n[Cross-Reference: Replaces Section 420 IPC 1860].",
            "metadata": {
                "act": "Bharatiya Nyaya Sanhita",
                "section": "318",
                "chapter": "Chapter XVII - Of Offences Against Property",
                "title": "Section 318: Cheating",
                "structure_type": "statute_section",
                "cross_reference_act": "Indian Penal Code",
                "cross_reference_section": "420"
            },
            "is_good_law": True
        })

        raw_chunks_data.append({
            "doc_id": bns_doc.id,
            "text": "[Bharatiya Nyaya Sanhita, 2023] Section 303. Theft.\n\n(1) Whoever, intending to take dishonestly any movable property out of the possession of any person without that person's consent, moves that property in order to such taking, is said to commit theft.\n\n(2) Whoever commits theft shall be punished with imprisonment of either description for a term which may extend to three years, or with fine, or with both.\n[Cross-Reference: Replaces Sections 378 and 379 IPC 1860].",
            "metadata": {
                "act": "Bharatiya Nyaya Sanhita",
                "section": "303",
                "chapter": "Chapter XVII - Of Offences Against Property",
                "title": "Section 303: Theft",
                "structure_type": "statute_section",
                "cross_reference_act": "Indian Penal Code",
                "cross_reference_section": "378, 379"
            },
            "is_good_law": True
        })

        raw_chunks_data.append({
            "doc_id": bns_doc.id,
            "text": "[Bharatiya Nyaya Sanhita, 2023] Section 103. Punishment for murder.\n\n(1) Whoever commits murder shall be punished with death or imprisonment for life, and shall also be liable to fine.\n\n(2) When a group of five or more persons acting in concert commits murder on the ground of race, caste or community, sex, place of birth, language, personal belief or any other similar ground, each member of such group shall be punished with death or with imprisonment for life, and shall also be liable to fine (Mob Lynching).\n[Cross-Reference: Replaces Section 302 IPC 1860].",
            "metadata": {
                "act": "Bharatiya Nyaya Sanhita",
                "section": "103",
                "chapter": "Chapter VI - Of Offences Affecting the Human Body",
                "title": "Section 103: Punishment for murder",
                "structure_type": "statute_section",
                "cross_reference_act": "Indian Penal Code",
                "cross_reference_section": "302"
            },
            "is_good_law": True
        })

        raw_chunks_data.append({
            "doc_id": bns_doc.id,
            "text": "[Bharatiya Nyaya Sanhita, 2023] Section 356. Defamation.\n\n(1) Whoever, by words either spoken or intended to be read, or by signs or by visible representations, makes or publishes concerning any person any imputation intending to harm, or knowing or having reason to believe that such imputation will harm, the reputation of such person, is said, except in the cases hereinafter expected, to defame that person.\n\n(2) Whoever defames another shall be punished with simple imprisonment for a term which may extend to two years, or with fine, or with both, or with community service.\n[Cross-Reference: Replaces Section 499 and 500 IPC 1860].",
            "metadata": {
                "act": "Bharatiya Nyaya Sanhita",
                "section": "356",
                "chapter": "Chapter XIX - Of Defamation",
                "title": "Section 356: Defamation",
                "structure_type": "statute_section",
                "cross_reference_act": "Indian Penal Code",
                "cross_reference_section": "499, 500"
            },
            "is_good_law": True
        })

        raw_chunks_data.append({
            "doc_id": bns_doc.id,
            "text": "[Bharatiya Nyaya Sanhita, 2023] Section 69. Sexual intercourse by employing deceitful means, etc.\n\nWhoever, by deceitful means or by making promise to marry to a woman without any intention of fulfilling the same, and has sexual intercourse with her, such sexual intercourse not amounting to the offence of rape, shall be punished with imprisonment of either description for a term which may extend to ten years and shall also be liable to fine.\nExplanation.— 'Deceitful means' shall include false promise of employment or promotion, or inducement, or marrying after suppressing identity.",
            "metadata": {
                "act": "Bharatiya Nyaya Sanhita",
                "section": "69",
                "chapter": "Chapter V - Of Offences Against Women and Children",
                "title": "Section 69: Deceitful intercourse / False promise of marriage",
                "structure_type": "statute_section"
            },
            "is_good_law": True
        })

        # --- BNSS 2023 Chunks ---
        raw_chunks_data.append({
            "doc_id": bnss_doc.id,
            "text": "[Bharatiya Nagarik Suraksha Sanhita, 2023] Section 173. Information in cognizable cases & Zero FIR.\n\n(1) Every information relating to the commission of a cognizable offence, irrespective of the area where the offence was committed, may be given orally or by electronic communication to an officer in charge of a police station (Zero FIR). If given electronically, it shall be taken on record upon being signed within three days.\n\n(2) A copy of the information recorded under sub-section (1) shall be given forthwith, free of cost, to the informant or the victim.\n\n(3) Without prejudice to the provisions contained in section 175, on receipt of information relating to the commission of a cognizable offence, which is made punishable for three years or more but less than seven years, the officer in charge of the police station may, with the prior permission from an officer not below the rank of Deputy Superintendent of Police, conduct a preliminary enquiry within a period of fourteen days.\n[Cross-Reference: Replaces Section 154 CrPC 1973].",
            "metadata": {
                "act": "Bharatiya Nagarik Suraksha Sanhita",
                "section": "173",
                "chapter": "Chapter XII - Information to the Police and Their Powers to Investigate",
                "title": "Section 173: Zero FIR & Cognizable Complaints",
                "structure_type": "statute_section",
                "cross_reference_act": "Code of Criminal Procedure",
                "cross_reference_section": "154"
            },
            "is_good_law": True
        })

        raw_chunks_data.append({
            "doc_id": bnss_doc.id,
            "text": "[Bharatiya Nagarik Suraksha Sanhita, 2023] Section 482. Direction for grant of bail to person apprehending arrest (Anticipatory Bail).\n\n(1) Where any person has reason to believe that he may be arrested on accusation of having committed a non-bailable offence, he may apply to the High Court or the Court of Session for a direction under this section that in the event of such arrest, he shall be released on bail.\n[Cross-Reference: Replaces Section 438 CrPC 1973].",
            "metadata": {
                "act": "Bharatiya Nagarik Suraksha Sanhita",
                "section": "482",
                "chapter": "Chapter XXXV - Provisions as to Bail and Bonds",
                "title": "Section 482: Anticipatory Bail",
                "structure_type": "statute_section",
                "cross_reference_act": "Code of Criminal Procedure",
                "cross_reference_section": "438"
            },
            "is_good_law": True
        })

        # --- Constitution of India Chunks ---
        raw_chunks_data.append({
            "doc_id": const_doc.id,
            "text": "[Constitution of India, 1950] Article 14. Equality before law.\n\nThe State shall not deny to any person equality before the law or the equal protection of the laws within the territory of India.\nEquality is a dynamic concept with many aspects and dimensions and it cannot be 'cribbed, cabined and confined' within traditional and doctrinaire limits.",
            "metadata": {
                "act": "Constitution of India",
                "section": "Article 14",
                "chapter": "Part III - Fundamental Rights",
                "title": "Article 14: Equality before law",
                "structure_type": "constitutional_article"
            },
            "is_good_law": True
        })

        raw_chunks_data.append({
            "doc_id": const_doc.id,
            "text": "[Constitution of India, 1950] Article 21. Protection of life and personal liberty.\n\nNo person shall be deprived of his life or personal liberty except according to procedure established by law.\nArticle 21 guarantees the right to live with human dignity, the right to privacy, right to clean environment, and procedural fairness against arbitrary state action.",
            "metadata": {
                "act": "Constitution of India",
                "section": "Article 21",
                "chapter": "Part III - Fundamental Rights",
                "title": "Article 21: Protection of life and personal liberty",
                "structure_type": "constitutional_article"
            },
            "is_good_law": True
        })

        raw_chunks_data.append({
            "doc_id": const_doc.id,
            "text": "[Constitution of India, 1950] Article 32. Remedies for enforcement of rights conferred by this Part.\n\n(1) The right to move the Supreme Court by appropriate proceedings for the enforcement of the rights conferred by this Part is guaranteed.\n(2) The Supreme Court shall have power to issue directions or orders or writs, including writs in the nature of habeas corpus, mandamus, prohibition, quo warranto and certiorari, whichever may be appropriate, for the enforcement of any of the rights conferred by this Part.",
            "metadata": {
                "act": "Constitution of India",
                "section": "Article 32",
                "chapter": "Part III - Fundamental Rights",
                "title": "Article 32: Constitutional Remedies and Writs",
                "structure_type": "constitutional_article"
            },
            "is_good_law": True
        })

        # --- Repealed IPC 1860 Chunks (For historical / pre-July 2024 queries) ---
        raw_chunks_data.append({
            "doc_id": ipc_doc.id,
            "text": "[Indian Penal Code, 1860 - REPEALED] Section 420. Cheating and dishonestly inducing delivery of property.\n\nWhoever cheats and thereby dishonestly induces the person deceived to deliver any property to any person, or to make, alter or destroy the whole or any part of a valuable security, or anything which is signed or sealed, and which is capable of being converted into a valuable security, shall be punished with imprisonment of either description for a term which may extend to seven years, and shall also be liable to fine.\n[STATUS: REPEALED by BNS 2023 Section 318(4). For offences post July 1, 2024, charge under BNS 318(4)].",
            "metadata": {
                "act": "Indian Penal Code",
                "section": "420",
                "chapter": "Chapter XVII - Of Offences Against Property",
                "title": "Section 420: Cheating (Repealed)",
                "structure_type": "statute_section",
                "cross_reference_act": "Bharatiya Nyaya Sanhita",
                "cross_reference_section": "318(4)"
            },
            "is_good_law": False  # Repealed act
        })

        raw_chunks_data.append({
            "doc_id": ipc_doc.id,
            "text": "[Indian Penal Code, 1860 - REPEALED / INVALIDATED] Section 497. Adultery.\n\nWhoever has sexual intercourse with a person who is and whom he knows or has reason to believe to be the wife of another man, without the consent or connivance of that man, such sexual intercourse not amounting to the offence of rape, is guilty of the offence of adultery.\n[STATUS: STRUCK DOWN by Supreme Court in Joseph Shine v. Union of India (2018) as unconstitutional, and omitted in BNS 2023].",
            "metadata": {
                "act": "Indian Penal Code",
                "section": "497",
                "chapter": "Chapter XX - Of Offences Relating to Marriage",
                "title": "Section 497: Adultery (Struck Down)",
                "structure_type": "statute_section"
            },
            "is_good_law": False  # Struck down
        })

        raw_chunks_data.append({
            "doc_id": ipc_doc.id,
            "text": "[Indian Penal Code, 1860 - REPEALED / PARTIALLY STRUCK DOWN] Section 377. Unnatural offences.\n\nWhoever voluntarily has carnal intercourse against the order of nature with any man, woman or animal, shall be punished with imprisonment for life, or with imprisonment of either description for a term which may extend to ten years, and shall also be liable to fine.\n[STATUS: PARTIALLY INVALIDATED by Navtej Singh Johar v. UOI (2018) for consensual adult acts; bestiality/non-consensual acts retained until BNS 2023].",
            "metadata": {
                "act": "Indian Penal Code",
                "section": "377",
                "chapter": "Chapter XVI - Of Offences Affecting the Human Body",
                "title": "Section 377: Unnatural offences (Partially Invalidated)",
                "structure_type": "statute_section"
            },
            "is_good_law": False  # Invalidated for consensual acts & repealed by BNS
        })

        # --- Judgment Ratios & Chunks ---
        # Puttaswamy (Good Law)
        raw_chunks_data.append({
            "doc_id": puttaswamy_doc.id,
            "text": "[Supreme Court of India - (2017) 10 SCC 1] [RATIO DECIDENDI]\n\nPrivacy is the constitutional core of human dignity. The right of privacy is a fundamental right. It is a right which protects the inner sphere of the individual from interference by both State and non-State actors and allows the individuals to make autonomous life choices. The right to privacy is an intrinsic part of the right to life and personal liberty under Article 21 and forms part of the freedoms guaranteed by Part III of the Constitution. ADM Jabalpur v. Shivkant Shukla is expressly overruled.",
            "metadata": {
                "doc_title": "Justice K.S. Puttaswamy v. Union of India",
                "citation": "(2017) 10 SCC 1",
                "court": "Supreme Court of India",
                "bench": "9-Judge Constitution Bench",
                "segment_type": "RATIO",
                "structure_type": "judgment_segment",
                "overrules": "ADM Jabalpur v. Shivkant Shukla"
            },
            "is_good_law": True
        })

        # ADM Jabalpur (Overruled - Bad Law)
        raw_chunks_data.append({
            "doc_id": adm_jabalpur_doc.id,
            "text": "[Supreme Court of India - (1976) 2 SCC 521] [RATIO DECIDENDI - OVERRULED]\n\nIn view of the Presidential Order issued under Article 359(1) of the Constitution, no person has any locus standi to move any writ petition under Article 226 before a High Court for Habeas Corpus or any other writ or order or direction to challenge the legality of an order of detention.\n[OVERRULED IN TOTO by 9-Judge Bench in Justice K.S. Puttaswamy v. Union of India (2017)].",
            "metadata": {
                "doc_title": "ADM Jabalpur v. Shivkant Shukla",
                "citation": "(1976) 2 SCC 521",
                "court": "Supreme Court of India",
                "bench": "5-Judge Bench",
                "segment_type": "RATIO",
                "structure_type": "judgment_segment",
                "overruled_by": "(2017) 10 SCC 1"
            },
            "is_good_law": False  # Fully Overruled
        })

        # Navtej Singh Johar (Good Law)
        raw_chunks_data.append({
            "doc_id": navtej_doc.id,
            "text": "[Supreme Court of India - (2018) 10 SCC 1] [RATIO DECIDENDI]\n\nConstitutional morality requires that rights of sexual minorities be protected. Consensual sex between consenting adults in private, whether homosexual or heterosexual, does not violate constitutional principles. Section 377 IPC, in so far as it penalises consensual sexual acts of adults in private, is violative of Articles 14, 15, 19 and 21 of the Constitution. The judgment in Suresh Kumar Koushal v. Naz Foundation is hereby overruled to that extent.",
            "metadata": {
                "doc_title": "Navtej Singh Johar v. Union of India",
                "citation": "(2018) 10 SCC 1",
                "court": "Supreme Court of India",
                "bench": "5-Judge Constitution Bench",
                "segment_type": "RATIO",
                "structure_type": "judgment_segment",
                "overrules_partial": "Suresh Kumar Koushal v. Naz Foundation"
            },
            "is_good_law": True
        })

        # Suresh Koushal (Partially Overruled Chunk: consensual acts suppressed)
        raw_chunks_data.append({
            "doc_id": koushal_doc.id,
            "text": "[Supreme Court of India - (2014) 1 SCC 1] [RATIO - INVALIDATED / OVERRULED]\n\nSection 377 IPC does not suffer from the vice of unconstitutionality. Those who indulge in carnal intercourse in the ordinary course and those who indulge in carnal intercourse against the order of nature constitute different classes. LGBT persons constitute only a miniscule fraction of the country's population.\n[OVERRULED by Constitution Bench in Navtej Singh Johar v. UOI (2018)].",
            "metadata": {
                "doc_title": "Suresh Kumar Koushal v. Naz Foundation",
                "citation": "(2014) 1 SCC 1",
                "court": "Supreme Court of India",
                "bench": "2-Judge Bench",
                "segment_type": "RATIO",
                "structure_type": "judgment_segment",
                "section": "377-consensual",
                "overruled_by": "(2018) 10 SCC 1"
            },
            "is_good_law": False  # Invalidated chunk
        })

        # Joseph Shine (Good Law)
        raw_chunks_data.append({
            "doc_id": joseph_shine_doc.id,
            "text": "[Supreme Court of India - (2018) 2 SCC 189] [RATIO DECIDENDI]\n\nSection 497 of the Indian Penal Code treats a married woman as the chattel or property of her husband by stipulating that adultery is an offence only without the consent or connivance of the husband. This is a blatant violation of Article 14 (Equality) and Article 21 (Dignity and Autonomy). Section 497 IPC is declared unconstitutional and void. Sowmithri Vishnu (1985) is overruled.",
            "metadata": {
                "doc_title": "Joseph Shine v. Union of India",
                "citation": "(2018) 2 SCC 189",
                "court": "Supreme Court of India",
                "bench": "5-Judge Constitution Bench",
                "segment_type": "RATIO",
                "structure_type": "judgment_segment",
                "overrules": "Sowmithri Vishnu v. Union of India"
            },
            "is_good_law": True
        })

        # Maneka Gandhi (Good Law)
        raw_chunks_data.append({
            "doc_id": maneka_doc.id,
            "text": "[Supreme Court of India - (1978) 1 SCC 248] [RATIO DECIDENDI]\n\nThe procedure prescribed by law has to be fair, just and reasonable, not fanciful, oppressive or arbitrary. The principle of reasonableness pervades Article 14 like a brooding omnipresence and the procedure contemplated by Article 21 must answer the test of reasonableness in order to be in conformity with Article 14. Articles 14, 19, and 21 are not mutually exclusive water-tight compartments but form a golden triangle of constitutional protection.",
            "metadata": {
                "doc_title": "Maneka Gandhi v. Union of India",
                "citation": "(1978) 1 SCC 248",
                "court": "Supreme Court of India",
                "bench": "7-Judge Bench",
                "segment_type": "RATIO",
                "structure_type": "judgment_segment"
            },
            "is_good_law": True
        })

        # ----------------------------------------------------------------------
        # 6. Generate Asymmetric Document Embeddings & Store Chunks
        # ----------------------------------------------------------------------
        texts_to_embed = [c["text"] for c in raw_chunks_data]
        logger.info(f"Generating asymmetric document embeddings for {len(texts_to_embed)} chunks...")
        embeddings = await embedder.embed_documents_async(texts_to_embed)

        for idx, item in enumerate(raw_chunks_data):
            chunk = LegalChunk(
                id=uuid.uuid4(),
                document_id=item["doc_id"],
                chunk_index=idx,
                chunk_text=item["text"],
                metadata_=item["metadata"],
                is_good_law=item["is_good_law"],
                embedding=embeddings[idx] if idx < len(embeddings) else None
            )
            session.add(chunk)

        await session.commit()
        logger.info(f"Successfully seeded database with {len(raw_chunks_data)} legal chunks and precedent graph!")


if __name__ == "__main__":
    asyncio.run(seed_database())
