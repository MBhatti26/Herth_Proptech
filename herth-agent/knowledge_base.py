"""
Herth — RAG Knowledge Base
Embeds UK lettings legislation into ChromaDB for retrieval-augmented generation.
Prevents hallucination by grounding all compliance answers in actual law.
"""

import os
import chromadb
from chromadb.config import Settings

# ============================================================
# KNOWLEDGE BASE — UK LETTINGS LEGISLATION
# ============================================================
# Each entry: (chunk_id, text, metadata)
# These are the core legislative provisions that Thea needs to reason about.
# In production, scrape full texts from legislation.gov.uk and chunk them.

LEGISLATION_CHUNKS = [
    # ── GAS SAFETY ──
    {
        "id": "gas_safety_001",
        "text": """Gas Safety (Installation and Use) Regulations 1998 — Regulation 36:
Every landlord shall ensure that each gas appliance and flue to which this regulation applies is checked for safety within 12 months of being installed, and at intervals of not more than 12 months since it was last checked. The landlord shall not permit a tenant to use any gas appliance or flue which would contravene these regulations. A record of each safety check (CP12 certificate) shall be kept for at least 2 years.""",
        "metadata": {"source": "Gas Safety Regulations 1998", "section": "Regulation 36", "topic": "gas_safety", "penalty": "Up to £6,000 per breach, 6 months imprisonment"}
    },
    {
        "id": "gas_safety_002",
        "text": """Gas Safety — Tenant Notification Requirements:
For new tenants, the gas safety certificate (CP12) MUST be provided BEFORE they occupy the property — not after move-in. For existing tenants, the certificate must be provided within 28 days of the safety check. The certificate must be provided to ALL named tenants on the tenancy agreement. Failure to provide constitutes a separate offence from failure to carry out the check.""",
        "metadata": {"source": "Gas Safety Regulations 1998", "section": "Regulation 36(6)", "topic": "gas_safety", "penalty": "Separate offence per tenant not provided"}
    },
    {
        "id": "gas_safety_003",
        "text": """Gas Safety — Early Renewal Rule:
A landlord can have the annual gas safety check carried out up to 2 months before the expiry date of the current certificate without losing the anniversary date. For example, if the certificate expires on 15 June 2026, the check can be done any time from 15 April 2026, and the next certificate will still expire on 15 June 2027. This allows landlords to plan ahead without penalty.""",
        "metadata": {"source": "Gas Safety Regulations 1998 (as amended)", "topic": "gas_safety", "type": "practical_guidance"}
    },

    # ── EICR ──
    {
        "id": "eicr_001",
        "text": """Electrical Safety Standards in the Private Rented Sector (England) Regulations 2020:
Landlords must ensure that electrical installations in their properties are inspected and tested at intervals of no more than 5 years by a qualified person. The results must be provided in an Electrical Installation Condition Report (EICR). The EICR must be provided to new tenants before they occupy the property and to existing tenants within 28 days of the inspection.""",
        "metadata": {"source": "Electrical Safety Standards Regs 2020", "section": "Regulation 3", "topic": "eicr", "penalty": "Up to £30,000 local council penalty"}
    },
    {
        "id": "eicr_002",
        "text": """EICR Classification Codes and Required Actions:
C1 (Danger Present): Immediate action required. The electrician must disconnect or otherwise make safe the affected circuit before leaving the property. C2 (Potentially Dangerous): Must be remediated within the timeframe specified by the electrician, maximum 28 days. C3 (Improvement Recommended): Not legally mandatory but recommended for safety. FI (Further Investigation): Must be investigated without delay — may conceal a C1 or C2 issue. If the EICR shows unsatisfactory results, the landlord has 28 days to complete remedial work and must provide written confirmation to both the tenant and the local housing authority.""",
        "metadata": {"source": "Electrical Safety Standards Regs 2020", "section": "Regulation 3-4", "topic": "eicr", "type": "classification"}
    },

    # ── EPC ──
    {
        "id": "epc_001",
        "text": """Energy Performance of Buildings (England and Wales) Regulations 2012 / Minimum Energy Efficiency Standards (MEES):
Current minimum EPC rating for private rented properties: E. Properties rated F or G cannot be legally let unless a valid exemption is registered. From 1 October 2030, the minimum will rise to C. Properties rated D or E must be upgraded by this date. Exemptions include: high cost exemption (where improvements would cost more than £3,500), consent exemption (where tenant refuses improvements), devaluation exemption (where improvements would reduce property value by more than 5%).""",
        "metadata": {"source": "MEES Regulations", "topic": "epc", "penalty": "Up to £30,000 per property"}
    },
    {
        "id": "epc_002",
        "text": """EPC Validity and Marketing Requirements:
An EPC is valid for 10 years from the date of issue. A valid EPC must be available before a property is marketed for sale or let. The EPC must be provided to prospective tenants free of charge. Failure to provide an EPC when marketing constitutes an offence with a fixed penalty of up to £5,000. The EPC rating must be included in property advertisements on portals such as Rightmove, Zoopla, and OnTheMarket.""",
        "metadata": {"source": "Energy Performance Regulations 2012", "topic": "epc", "penalty": "Up to £5,000"}
    },

    # ── DEPOSIT PROTECTION ──
    {
        "id": "deposit_001",
        "text": """Housing Act 2004, Sections 213-215 — Tenancy Deposit Protection:
Any deposit taken in connection with an assured shorthold tenancy (now periodic tenancy under Renters' Rights Act) must be protected in a government-approved scheme within 30 calendar days of receipt. The three approved schemes are: Deposit Protection Service (DPS), Tenancy Deposit Scheme (TDS), and MyDeposits. The landlord must also serve the tenant with prescribed information about the scheme within the same 30-day period.""",
        "metadata": {"source": "Housing Act 2004", "section": "s213-215", "topic": "deposit_protection", "penalty": "1-3x deposit amount"}
    },
    {
        "id": "deposit_002",
        "text": """Deposit Protection — Consequences of Non-Compliance:
If a deposit is not protected within 30 days, or prescribed information is not served, the court MUST order the landlord to pay compensation of between 1x and 3x the deposit amount. Even being 1 day late triggers the full penalty range. The tenant can make a claim at any time during the tenancy or within 6 years of the tenancy ending. Additionally, if the deposit is not properly protected, the landlord cannot serve a valid notice to seek possession of the property.""",
        "metadata": {"source": "Housing Act 2004", "section": "s214", "topic": "deposit_protection", "type": "penalties"}
    },
    {
        "id": "deposit_003",
        "text": """Tenant Fees Act 2019 — Deposit Cap:
The maximum deposit a landlord can require is 5 weeks' rent where the annual rent is less than £50,000, or 6 weeks' rent where the annual rent is £50,000 or more. The calculation is: (monthly rent × 12) / 52 × 5. Any holding deposit is capped at 1 week's rent. The holding deposit must be returned within 15 days of the tenancy starting or agreement that it won't proceed.""",
        "metadata": {"source": "Tenant Fees Act 2019", "section": "Schedule 1", "topic": "deposit_protection", "type": "caps"}
    },

    # ── RIGHT TO RENT ──
    {
        "id": "right_to_rent_001",
        "text": """Immigration Act 2014 — Right to Rent Checks:
All landlords must verify that tenants have the right to rent residential property in England before the start of the tenancy. Checks must be carried out on all adult occupants (aged 18+) who will use the property as their only or main home. This applies regardless of nationality — British citizens must also be checked. The check must be completed no earlier than 28 days before the start of the tenancy.""",
        "metadata": {"source": "Immigration Act 2014", "section": "Part 3", "topic": "right_to_rent", "penalty": "Up to £20,000 per occupier"}
    },
    {
        "id": "right_to_rent_002",
        "text": """Right to Rent — Document Categories:
List A (Unlimited right to rent — no repeat check needed): British passport, Irish passport, EU Settlement Scheme confirmation of settled status, UK birth/adoption certificate combined with government-issued photo ID. List B (Time-limited right — repeat check required before permission expiry): Biometric Residence Permit (BRP), visa stamps in foreign passports, EU Settlement Scheme confirmation of pre-settled status, Certificate of Application. For List B documents, a follow-up check must be conducted before the document expires.""",
        "metadata": {"source": "Immigration Act 2014 / Home Office Guidance", "topic": "right_to_rent", "type": "documents"}
    },

    # ── RENTERS' RIGHTS ACT 2025 ──
    {
        "id": "rra_001",
        "text": """Renters' Rights Act 2025 — Section 21 Abolition:
From 1 May 2026, Section 21 'no-fault' eviction notices are abolished for all tenancies in England. Landlords can no longer evict tenants without providing a specific reason. All eviction must use Section 8 of the Housing Act 1988, which requires the landlord to prove one of the specified grounds. Grounds include: rent arrears (Ground 8 — mandatory if 2+ months arrears), landlord wishes to sell (Ground 1A — new), landlord or family wishes to move in (Ground 1), antisocial behaviour (Ground 14), breach of tenancy terms (Ground 12).""",
        "metadata": {"source": "Renters' Rights Act 2025", "section": "Part 1", "topic": "renters_rights_act", "effective": "1 May 2026"}
    },
    {
        "id": "rra_002",
        "text": """Renters' Rights Act 2025 — Periodic Tenancies:
All assured shorthold tenancies in England become periodic tenancies from 1 May 2026. Fixed-term tenancies are abolished — tenants can no longer be locked into a fixed period. Tenants can end their tenancy at any time by giving 2 months' written notice. Break clauses are no longer relevant. Existing fixed-term tenancies transition to periodic at their next renewal date or immediately if already in a statutory periodic phase.""",
        "metadata": {"source": "Renters' Rights Act 2025", "section": "Part 1", "topic": "renters_rights_act", "effective": "1 May 2026"}
    },
    {
        "id": "rra_003",
        "text": """Renters' Rights Act 2025 — Written Statement of Terms:
For any new tenancy starting on or after 1 May 2026, the landlord must provide a Written Statement of Terms BEFORE the tenancy begins. This must set out: names of parties, property address, rent amount and payment frequency, tenancy start date, deposit amount and scheme details, responsibilities for repairs and maintenance, and any other material terms. Failure to provide constitutes an offence.""",
        "metadata": {"source": "Renters' Rights Act 2025", "topic": "renters_rights_act", "type": "written_statement"}
    },
    {
        "id": "rra_004",
        "text": """Renters' Rights Act 2025 — Rent Increases:
Rent can only be increased once per year using the prescribed Section 13 notice (Form 4A). The landlord must give at least 2 months' notice. The tenant can challenge the increase by applying to the First-Tier Tribunal (Property Chamber), which will determine the market rent. The Tribunal cannot set the rent higher than the amount proposed by the landlord. Above-inflation rent increases designed to force tenants out (economic eviction) are prohibited.""",
        "metadata": {"source": "Renters' Rights Act 2025", "section": "Part 2", "topic": "renters_rights_act", "type": "rent_increases"}
    },
    {
        "id": "rra_005",
        "text": """Renters' Rights Act 2025 — Information Sheet:
The Secretary of State will publish a prescribed Information Sheet that must be provided to ALL tenants — both new and existing. For existing tenants, the information sheet must be provided by 31 May 2026. For new tenants from 1 May 2026, it must be provided at the start of the tenancy. The sheet covers tenant rights under the new legislation including the right to challenge rent increases, protections against retaliatory eviction, and how to report a landlord to the local authority.""",
        "metadata": {"source": "Renters' Rights Act 2025", "topic": "renters_rights_act", "type": "info_sheet"}
    },
    {
        "id": "rra_006",
        "text": """Renters' Rights Act 2025 — Penalties and Enforcement:
Financial penalties for non-compliance: up to £7,000 for a first offence, up to £40,000 for a continuing breach (28+ days after initial penalty). Local authorities can impose civil penalties as an alternative to prosecution. A new Private Rented Sector Database will be established — landlords must register their properties. A new Private Rented Sector Ombudsman will handle tenant complaints about landlords and letting agents.""",
        "metadata": {"source": "Renters' Rights Act 2025", "topic": "renters_rights_act", "type": "enforcement"}
    },

    # ── SMOKE AND CO ALARMS ──
    {
        "id": "alarms_001",
        "text": """Smoke and Carbon Monoxide Alarm (Amendment) Regulations 2022:
Landlords must ensure at least one smoke alarm is installed on every storey of a rental property that has living accommodation. Carbon monoxide alarms must be installed in any room containing a fixed combustion appliance — this includes gas boilers, oil burners, wood burning stoves, and gas fires, but does NOT include gas cookers. All alarms must be tested on the day a new tenancy begins. Landlords must replace or repair any alarm that is found to be faulty.""",
        "metadata": {"source": "Smoke and CO Alarm Regulations 2022", "topic": "alarms", "penalty": "Up to £5,000"}
    },

    # ── MAKING TAX DIGITAL ──
    {
        "id": "mtd_001",
        "text": """Making Tax Digital for Income Tax — Landlords:
From 6 April 2026, landlords with gross rental income over £50,000 per year must keep digital records and submit quarterly updates to HMRC using MTD-compatible software. From April 2027, the threshold drops to £30,000. Quarterly updates are due by the 7th of the month following the end of each quarter. A 12-month grace period applies for the 2026/27 tax year — no penalty points for late submissions in the first year. After the grace period, penalty points accumulate and can result in a £200 fine when the threshold is reached.""",
        "metadata": {"source": "Finance Act 2022 / HMRC Guidance", "topic": "making_tax_digital", "effective": "6 April 2026"}
    },

    # ── HOUSING ACT 2004 — HMO LICENSING ──
    {
        "id": "hmo_001",
        "text": """Housing Act 2004 — Mandatory HMO Licensing:
A House in Multiple Occupation (HMO) requires a mandatory licence if it is occupied by 5 or more persons from 2 or more separate households. Additional (non-mandatory) licensing schemes may be introduced by local councils for smaller HMOs. Selective licensing may apply to all private rented properties in designated areas. Operating an unlicensed HMO is a criminal offence with an unlimited fine. Tenants can apply for a Rent Repayment Order to recover up to 12 months' rent. The licence must be displayed in the property and contains conditions including maximum occupancy, fire safety requirements, and property management standards.""",
        "metadata": {"source": "Housing Act 2004", "section": "Part 2", "topic": "hmo_licensing", "penalty": "Unlimited fine, Rent Repayment Order"}
    },

    # ── TENANT FEES ACT ──
    {
        "id": "tenant_fees_001",
        "text": """Tenant Fees Act 2019 — Prohibited Payments:
Landlords and letting agents are prohibited from charging tenants any fees except: rent, tenancy deposit (capped at 5 weeks' rent), holding deposit (capped at 1 week's rent), early termination charges (capped at landlord's actual loss), charges for default events (e.g. lost keys — must be evidenced), and changes to tenancy terms requested by the tenant (capped at £50). Any other payment demanded constitutes a prohibited payment and the tenant can recover it plus interest. A first offence is a civil penalty of up to £5,000. A second offence within 5 years is a criminal offence with an unlimited fine.""",
        "metadata": {"source": "Tenant Fees Act 2019", "topic": "tenant_fees", "penalty": "Up to £5,000 civil, unlimited fine for repeat"}
    },

    # ── CROSS-REGULATION INTERACTIONS ──
    {
        "id": "cross_001",
        "text": """Regulatory Interaction: Deposit Protection and Possession Notices:
If a tenancy deposit has not been properly protected AND prescribed information served, the landlord cannot serve a valid possession notice. This applies to both the old Section 21 (now abolished) and certain Section 8 grounds. The practical implication is that any compliance failure on deposit protection prevents the landlord from regaining possession of the property through the courts, even if they have legitimate grounds such as wanting to sell or move in.""",
        "metadata": {"source": "Housing Act 2004 / Renters' Rights Act 2025", "topic": "cross_regulation", "type": "interaction"}
    },
    {
        "id": "cross_002",
        "text": """Regulatory Interaction: EPC and Marketing:
A property cannot be marketed without a valid EPC. If the EPC has expired or the rating is below the minimum (currently E), the property cannot be advertised on Rightmove, Zoopla, or other portals. This means a compliance failure on EPC directly impacts void periods — the property sits empty, costing the landlord money, while they arrange a new assessment or carry out improvements. For properties rated F/G, this can mean weeks or months of lost rent while energy upgrades are completed.""",
        "metadata": {"source": "MEES / Energy Performance Regulations", "topic": "cross_regulation", "type": "interaction"}
    },
    {
        "id": "cross_003",
        "text": """Regulatory Interaction: Renters' Rights Act and Existing Compliance:
The Renters' Rights Act 2025 adds NEW requirements on top of existing ones — it does not replace them. From 1 May 2026, a letting agent must ensure: existing Gas Safety, EICR, EPC, Deposit Protection, Right to Rent obligations are met AND the new Written Statement of Terms is provided AND the Information Sheet is served AND rent increases follow the new annual cap process AND the PRS Database registration is completed. The cumulative penalty exposure for a non-compliant property is now potentially over £100,000 combining all regulations.""",
        "metadata": {"source": "Renters' Rights Act 2025 / Multiple Regulations", "topic": "cross_regulation", "type": "cumulative_risk"}
    },
]


# ============================================================
# CHROMA VECTOR STORE
# ============================================================
CHROMA_DIR = os.environ.get("CHROMA_DIR", "./chroma_data")


def get_chroma_client():
    """Get or create the ChromaDB client."""
    return chromadb.PersistentClient(path=CHROMA_DIR)


def get_collection():
    """Get or create the legislation collection."""
    client = get_chroma_client()
    collection = client.get_or_create_collection(
        name="uk_lettings_legislation",
        metadata={"description": "UK lettings compliance legislation and regulations"}
    )
    return collection


def build_knowledge_base():
    """Embed all legislation chunks into ChromaDB.
    Uses ChromaDB's built-in embedding (all-MiniLM-L6-v2 by default).
    """
    collection = get_collection()

    # Check if already populated
    if collection.count() >= len(LEGISLATION_CHUNKS):
        print(f"Knowledge base already populated ({collection.count()} chunks)")
        return collection.count()

    # Add all chunks
    ids = [chunk["id"] for chunk in LEGISLATION_CHUNKS]
    documents = [chunk["text"] for chunk in LEGISLATION_CHUNKS]
    metadatas = [chunk["metadata"] for chunk in LEGISLATION_CHUNKS]

    collection.upsert(
        ids=ids,
        documents=documents,
        metadatas=metadatas,
    )

    print(f"✅ Knowledge base built: {collection.count()} legislation chunks embedded")
    return collection.count()


def query_legislation(question: str, n_results: int = 5, topic_filter: str = None) -> list[dict]:
    """
    Query the knowledge base with a natural language question.
    Returns relevant legislation chunks with sources.

    Args:
        question: Natural language compliance question
        n_results: Number of results to return
        topic_filter: Optional topic filter (gas_safety, eicr, epc, etc.)

    Returns:
        List of dicts with text, source, topic, and relevance score
    """
    collection = get_collection()

    where_filter = None
    if topic_filter:
        where_filter = {"topic": topic_filter}

    results = collection.query(
        query_texts=[question],
        n_results=n_results,
        where=where_filter,
        include=["documents", "metadatas", "distances"],
    )

    if not results["documents"] or not results["documents"][0]:
        return []

    chunks = []
    for doc, meta, dist in zip(
        results["documents"][0],
        results["metadatas"][0],
        results["distances"][0],
    ):
        chunks.append({
            "text": doc,
            "source": meta.get("source", "Unknown"),
            "section": meta.get("section", ""),
            "topic": meta.get("topic", ""),
            "penalty": meta.get("penalty", ""),
            "relevance_score": round(1 - dist, 3),  # Convert distance to similarity
        })

    return chunks


def get_compliance_context(question: str) -> str:
    """
    Build a grounded context string for the AI agent to use when
    answering compliance questions. Prevents hallucination by
    providing exact legislative text.

    Args:
        question: The compliance question

    Returns:
        Formatted context string with legislation references
    """
    chunks = query_legislation(question, n_results=4)

    if not chunks:
        return "No relevant legislation found in the knowledge base for this query."

    context = "=== RELEVANT UK LEGISLATION ===\n\n"
    for i, chunk in enumerate(chunks, 1):
        context += f"[Source {i}: {chunk['source']}"
        if chunk["section"]:
            context += f" — {chunk['section']}"
        context += f"]\n{chunk['text']}\n"
        if chunk["penalty"]:
            context += f"Penalty: {chunk['penalty']}\n"
        context += "\n"

    context += "=== END OF LEGISLATION CONTEXT ===\n"
    context += "IMPORTANT: Base your answer ONLY on the legislation excerpts above. If the answer is not covered, say so."

    return context


if __name__ == "__main__":
    # Build the knowledge base
    count = build_knowledge_base()
    print(f"\nKnowledge base ready with {count} chunks\n")

    # Test queries
    test_queries = [
        "What happens if I don't protect a tenant's deposit within 30 days?",
        "When does the gas safety certificate need to be renewed?",
        "What are the new requirements under the Renters' Rights Act?",
        "Can I evict a tenant without a reason after May 2026?",
        "What EPC rating do I need to let a property?",
    ]

    for q in test_queries:
        print(f"Q: {q}")
        results = query_legislation(q, n_results=2)
        for r in results:
            print(f"  → [{r['topic']}] {r['source']} (relevance: {r['relevance_score']})")
            print(f"    {r['text'][:120]}...")
        print()
