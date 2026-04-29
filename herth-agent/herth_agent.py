"""
Herth — Thea Compliance Agent
Built on Google ADK (Agent Development Kit)
AI compliance officer for UK letting agencies.
Handles: Property compliance tracking, regulatory reasoning, tenant onboarding,
         compliance alerts, maintenance triage, and rent arrears management.
"""

import os
import json
import datetime
from zoneinfo import ZoneInfo

from google.adk.agents import Agent

from models import (
    init_db, get_db, seed_demo_data,
    Property, Tenant, ComplianceAlert, RentPayment, Message, Agency
)
from compliance_engine import (
    run_full_compliance_scan,
    get_property_compliance_status,
    get_portfolio_overview,
)
from knowledge_base import (
    build_knowledge_base,
    query_legislation,
    get_compliance_context,
)

UK_TZ = ZoneInfo("Europe/London")
GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")


# ============================================================
# TOOL: GET PORTFOLIO OVERVIEW
# ============================================================
def get_portfolio_dashboard() -> dict:
    """Get a high-level compliance dashboard showing all properties,
    their compliance status (traffic light), active alerts, and upcoming deadlines.

    Returns:
        dict with portfolio stats, property statuses, and alert counts
    """
    try:
        return get_portfolio_overview()
    except Exception as e:
        return {"success": False, "error": str(e)}


# ============================================================
# TOOL: CHECK PROPERTY COMPLIANCE
# ============================================================
def check_property_compliance(property_id: str = "", address_search: str = "") -> dict:
    """Check the full compliance status of a specific property.
    Shows gas safety, EICR, EPC, deposit protection, Right to Rent,
    Renters' Rights Act status, and all active alerts.

    Args:
        property_id: The property UUID. Use this if you know the exact ID.
        address_search: Search by address keyword (e.g. "Maple Road", "CR0 1AB").
                       Used if property_id is not provided.

    Returns:
        dict with detailed compliance status for the property
    """
    try:
        if not property_id and address_search:
            with get_db() as db:
                prop = db.query(Property).filter(
                    Property.address_line_1.contains(address_search)
                ).first()
                if not prop:
                    # Try postcode
                    prop = db.query(Property).filter(
                        Property.postcode.contains(address_search)
                    ).first()
                if prop:
                    property_id = prop.id
                else:
                    return {"success": False, "error": f"No property found matching '{address_search}'"}

        if not property_id:
            return {"success": False, "error": "Please provide a property_id or address_search"}

        return get_property_compliance_status(property_id)
    except Exception as e:
        return {"success": False, "error": str(e)}


# ============================================================
# TOOL: RUN COMPLIANCE SCAN
# ============================================================
def run_compliance_scan() -> dict:
    """Run a full compliance scan across ALL properties.
    Checks every expiry date, generates alerts at threshold intervals
    (90/60/30/7/0 days), and identifies non-compliant properties.

    Returns:
        dict with scan results including new alerts generated
    """
    try:
        return run_full_compliance_scan()
    except Exception as e:
        return {"success": False, "error": str(e)}


# ============================================================
# TOOL: ADD PROPERTY
# ============================================================
def add_property(
    address_line_1: str,
    postcode: str,
    city: str = "London",
    property_type: str = "flat",
    bedrooms: int = 1,
    landlord_name: str = "",
    landlord_email: str = "",
    has_gas_appliances: bool = True,
    gas_safety_expiry: str = "",
    eicr_expiry: str = "",
    epc_rating: str = "",
    epc_expiry: str = "",
) -> dict:
    """Add a new property to the compliance tracking system.

    Args:
        address_line_1: Street address (e.g. "12 Maple Road")
        postcode: UK postcode (e.g. "CR0 1AB")
        city: City name (default: London)
        property_type: Type — flat, house, hmo, studio
        bedrooms: Number of bedrooms
        landlord_name: Landlord's full name
        landlord_email: Landlord's email address
        has_gas_appliances: Whether the property has gas (default True)
        gas_safety_expiry: Gas safety certificate expiry date (YYYY-MM-DD)
        eicr_expiry: EICR expiry date (YYYY-MM-DD)
        epc_rating: Current EPC rating (A-G)
        epc_expiry: EPC expiry date (YYYY-MM-DD)

    Returns:
        dict with the new property details and initial compliance status
    """
    try:
        from models import gen_uuid

        with get_db() as db:
            prop = Property(
                id=gen_uuid(),
                address_line_1=address_line_1,
                postcode=postcode,
                city=city,
                property_type=property_type,
                bedrooms=bedrooms,
                landlord_name=landlord_name or None,
                landlord_email=landlord_email or None,
                has_gas_appliances=has_gas_appliances,
            )

            if gas_safety_expiry:
                prop.gas_safety_expiry = datetime.date.fromisoformat(gas_safety_expiry)
            if eicr_expiry:
                prop.eicr_expiry = datetime.date.fromisoformat(eicr_expiry)
            if epc_rating:
                prop.epc_rating = epc_rating.upper()
            if epc_expiry:
                prop.epc_expiry = datetime.date.fromisoformat(epc_expiry)

            db.add(prop)
            db.commit()

            return {
                "success": True,
                "property_id": prop.id,
                "address": f"{address_line_1}, {city} {postcode}",
                "message": "Property added. Run a compliance scan to generate initial alerts.",
            }
    except Exception as e:
        return {"success": False, "error": str(e)}


# ============================================================
# TOOL: ADD TENANT
# ============================================================
def add_tenant(
    property_id: str,
    first_name: str,
    last_name: str,
    email: str = "",
    phone: str = "",
    tenancy_start_date: str = "",
    monthly_rent: float = 0,
    deposit_amount: float = 0,
    right_to_rent_type: str = "list_a_unlimited",
) -> dict:
    """Add a new tenant to a property and generate their onboarding checklist.

    Args:
        property_id: The property UUID
        first_name: Tenant's first name
        last_name: Tenant's last name
        email: Tenant's email address
        phone: Tenant's phone number
        tenancy_start_date: Tenancy start date (YYYY-MM-DD)
        monthly_rent: Monthly rent amount in GBP
        deposit_amount: Deposit amount in GBP (max 5 weeks' rent)
        right_to_rent_type: "list_a_unlimited" or "list_b_time_limited"

    Returns:
        dict with tenant details and onboarding checklist
    """
    try:
        from models import gen_uuid

        with get_db() as db:
            prop = db.query(Property).filter(Property.id == property_id).first()
            if not prop:
                return {"success": False, "error": "Property not found"}

            start_date = datetime.date.fromisoformat(tenancy_start_date) if tenancy_start_date else datetime.date.today()

            # Validate deposit cap (5 weeks' rent)
            if deposit_amount and monthly_rent:
                max_deposit = (monthly_rent * 12) / 52 * 5
                if deposit_amount > max_deposit:
                    return {
                        "success": False,
                        "error": f"Deposit £{deposit_amount:.2f} exceeds legal maximum of £{max_deposit:.2f} (5 weeks' rent). Tenant Fees Act 2019."
                    }

            tenant = Tenant(
                id=gen_uuid(),
                property_id=property_id,
                first_name=first_name,
                last_name=last_name,
                email=email or None,
                phone=phone or None,
                tenancy_start_date=start_date,
                monthly_rent=monthly_rent,
                deposit_amount=deposit_amount or None,
                deposit_received_date=datetime.date.today() if deposit_amount else None,
                right_to_rent_type=right_to_rent_type,
            )

            db.add(tenant)
            db.commit()

            # Generate onboarding checklist
            checklist = _generate_onboarding_checklist(prop, tenant)

            return {
                "success": True,
                "tenant_id": tenant.id,
                "name": f"{first_name} {last_name}",
                "property": prop.address_line_1,
                "onboarding_checklist": checklist,
                "message": f"Tenant added. {len([c for c in checklist if not c['completed']])} items need completing before keys can be handed over.",
            }
    except Exception as e:
        return {"success": False, "error": str(e)}


def _generate_onboarding_checklist(prop: Property, tenant: Tenant) -> list:
    """Generate pre-tenancy compliance checklist."""
    today = datetime.date.today()
    rra_date = datetime.date(2026, 5, 1)

    checklist = [
        {
            "item": "Right to Rent check completed",
            "completed": tenant.right_to_rent_verified,
            "required": True,
            "blocks_keys": True,
            "note": "Check ALL adult occupants (18+). Use UKVI online service with share codes where available.",
        },
        {
            "item": "Tenancy agreement signed",
            "completed": False,  # No field for this yet
            "required": True,
            "blocks_keys": True,
        },
        {
            "item": "Deposit received and protected in approved scheme",
            "completed": tenant.deposit_protected,
            "required": bool(tenant.deposit_amount),
            "blocks_keys": False,
            "note": f"Must protect within 30 days. Deadline: {tenant.deposit_received_date + datetime.timedelta(days=30) if tenant.deposit_received_date else 'N/A'}",
        },
        {
            "item": "Prescribed Information served to tenant",
            "completed": tenant.prescribed_info_served,
            "required": bool(tenant.deposit_amount),
            "blocks_keys": False,
            "note": "Must serve within 30 days of deposit receipt. Same deadline as protection.",
        },
    ]

    # Gas safety — must be provided BEFORE occupancy
    if prop.has_gas_appliances:
        gas_valid = prop.gas_safety_expiry and prop.gas_safety_expiry > today
        checklist.append({
            "item": "Gas Safety Certificate (CP12) provided to tenant",
            "completed": tenant.gas_safety_provided,
            "required": True,
            "blocks_keys": True,
            "note": "MUST be provided BEFORE keys. Certificate must be current (not expired)." +
                    (f" Current cert expires: {prop.gas_safety_expiry}" if gas_valid else " ⚠️ NO VALID CERTIFICATE ON FILE"),
        })

    checklist.extend([
        {
            "item": "EICR provided to tenant",
            "completed": tenant.eicr_provided,
            "required": True,
            "blocks_keys": True,
            "note": f"Current EICR expires: {prop.eicr_expiry}" if prop.eicr_expiry else "No EICR on file",
        },
        {
            "item": "EPC provided to tenant",
            "completed": tenant.epc_provided,
            "required": True,
            "blocks_keys": True,
            "note": f"Current rating: {prop.epc_rating}" if prop.epc_rating else "No EPC on file",
        },
    ])

    # Renters' Rights Act requirements (from May 2026)
    if tenant.tenancy_start_date >= rra_date:
        checklist.append({
            "item": "Written Statement of Terms provided",
            "completed": tenant.written_statement_provided,
            "required": True,
            "blocks_keys": True,
            "note": "Required BEFORE tenancy starts for new tenancies from 1 May 2026.",
        })

    checklist.append({
        "item": "Renters' Rights Act Information Sheet provided",
        "completed": tenant.info_sheet_provided,
        "required": True,
        "blocks_keys": False,
        "note": "Must be provided to ALL tenants. Deadline for existing tenants: 31 May 2026.",
    })

    checklist.extend([
        {
            "item": "Inventory completed with dated/timestamped photos",
            "completed": False,
            "required": True,
            "blocks_keys": False,
        },
        {
            "item": "Smoke alarms tested",
            "completed": bool(prop.smoke_alarms_tested and (today - prop.smoke_alarms_tested).days < 365),
            "required": True,
            "blocks_keys": True,
            "note": "Must test on day new tenancy starts.",
        },
    ])

    if prop.has_combustion_appliances:
        checklist.append({
            "item": "CO alarms tested",
            "completed": bool(prop.co_alarms_tested and (today - prop.co_alarms_tested).days < 365),
            "required": True,
            "blocks_keys": True,
            "note": "Required in any room with fixed combustion appliance.",
        })

    return checklist


# ============================================================
# TOOL: GET ONBOARDING CHECKLIST
# ============================================================
def get_onboarding_checklist(tenant_id: str = "", property_id: str = "") -> dict:
    """Get the pre-tenancy onboarding checklist for a tenant.
    Shows what documents and checks are still needed before keys can be handed over.

    Args:
        tenant_id: The tenant UUID
        property_id: The property UUID (finds most recent tenant if tenant_id not given)

    Returns:
        dict with checklist items, completion status, and blocking items
    """
    try:
        with get_db() as db:
            if tenant_id:
                tenant = db.query(Tenant).filter(Tenant.id == tenant_id).first()
            elif property_id:
                tenant = db.query(Tenant).filter(
                    Tenant.property_id == property_id,
                    Tenant.is_active == True
                ).order_by(Tenant.created_at.desc()).first()
            else:
                return {"success": False, "error": "Provide tenant_id or property_id"}

            if not tenant:
                return {"success": False, "error": "Tenant not found"}

            prop = db.query(Property).filter(Property.id == tenant.property_id).first()
            checklist = _generate_onboarding_checklist(prop, tenant)

            blocking_items = [c for c in checklist if c["blocks_keys"] and not c["completed"]]
            ready_for_keys = len(blocking_items) == 0

            return {
                "success": True,
                "tenant": f"{tenant.first_name} {tenant.last_name}",
                "property": prop.address_line_1,
                "checklist": checklist,
                "total_items": len(checklist),
                "completed": sum(1 for c in checklist if c["completed"]),
                "remaining": sum(1 for c in checklist if not c["completed"]),
                "blocking_items": [b["item"] for b in blocking_items],
                "ready_for_keys": ready_for_keys,
                "message": "✅ Ready for key handover!" if ready_for_keys else f"⛔ {len(blocking_items)} item(s) must be completed before keys can be handed over.",
            }
    except Exception as e:
        return {"success": False, "error": str(e)}


# ============================================================
# TOOL: GET ACTIVE ALERTS
# ============================================================
def get_active_alerts(severity_filter: str = "", alert_type: str = "") -> dict:
    """Get all active compliance alerts, optionally filtered by severity or type.

    Args:
        severity_filter: Filter by severity — critical, high, medium, low (optional)
        alert_type: Filter by type — gas_safety, eicr, epc, deposit, right_to_rent, etc. (optional)

    Returns:
        dict with list of active alerts sorted by severity
    """
    try:
        with get_db() as db:
            query = db.query(ComplianceAlert).filter(
                ComplianceAlert.status.in_(["pending", "acknowledged", "in_progress"])
            )

            if severity_filter:
                query = query.filter(ComplianceAlert.severity == severity_filter.lower())
            if alert_type:
                query = query.filter(ComplianceAlert.alert_type == alert_type)

            alerts = query.order_by(ComplianceAlert.severity).all()

            # Also get property addresses for context
            prop_ids = {a.property_id for a in alerts}
            props = {p.id: p.address_line_1 for p in db.query(Property).filter(Property.id.in_(prop_ids)).all()}

            return {
                "success": True,
                "total": len(alerts),
                "alerts": [
                    {
                        "id": a.id,
                        "property": props.get(a.property_id, "Unknown"),
                        "type": a.alert_type,
                        "severity": a.severity,
                        "title": a.title,
                        "description": a.description,
                        "due_date": str(a.due_date) if a.due_date else None,
                        "penalty_risk": a.penalty_risk,
                        "status": a.status,
                    }
                    for a in alerts
                ],
            }
    except Exception as e:
        return {"success": False, "error": str(e)}


# ============================================================
# TOOL: RESOLVE ALERT
# ============================================================
def resolve_alert(alert_id: str, resolution_note: str = "") -> dict:
    """Mark a compliance alert as resolved.

    Args:
        alert_id: The alert UUID
        resolution_note: Optional note about how it was resolved

    Returns:
        dict with resolution confirmation
    """
    try:
        with get_db() as db:
            alert = db.query(ComplianceAlert).filter(ComplianceAlert.id == alert_id).first()
            if not alert:
                return {"success": False, "error": "Alert not found"}

            alert.status = "resolved"
            alert.resolved_date = datetime.date.today()
            if resolution_note:
                alert.description = (alert.description or "") + f"\n\nResolution: {resolution_note}"

            db.commit()

            return {
                "success": True,
                "alert_id": alert_id,
                "title": alert.title,
                "message": f"Alert resolved: {alert.title}",
            }
    except Exception as e:
        return {"success": False, "error": str(e)}


# ============================================================
# TOOL: ANSWER COMPLIANCE QUESTION (RAG)
# ============================================================
def answer_compliance_question(question: str, topic: str = "") -> dict:
    """Answer a UK lettings compliance question using the legislation knowledge base.
    Uses RAG (Retrieval-Augmented Generation) to ground answers in actual law,
    preventing hallucination.

    Args:
        question: The compliance question in natural language
                 (e.g. "What happens if I don't protect a deposit?",
                  "When does a gas safety certificate need renewing?",
                  "Can I still use Section 21?")
        topic: Optional topic filter — gas_safety, eicr, epc, deposit_protection,
               right_to_rent, renters_rights_act, alarms, tenant_fees, hmo_licensing

    Returns:
        dict with relevant legislation excerpts and sources
    """
    try:
        results = query_legislation(question, n_results=4, topic_filter=topic if topic else None)

        if not results:
            return {
                "success": True,
                "answer": "No relevant legislation found for this question. Please rephrase or specify the compliance area.",
                "sources": [],
            }

        context = get_compliance_context(question)

        return {
            "success": True,
            "question": question,
            "legislation_context": context,
            "sources": [
                {
                    "source": r["source"],
                    "section": r["section"],
                    "topic": r["topic"],
                    "relevance": r["relevance_score"],
                    "excerpt": r["text"][:200] + "...",
                }
                for r in results
            ],
            "instruction": "Use the legislation_context above to formulate your answer. Cite the specific source and section. If the legislation doesn't cover this question, say so clearly.",
        }
    except Exception as e:
        return {"success": False, "error": str(e)}


# ============================================================
# TOOL: LIST PROPERTIES
# ============================================================
def list_properties(status_filter: str = "") -> dict:
    """List all properties in the system with basic details.

    Args:
        status_filter: Filter by status — vacant, occupied, under_offer, maintenance (optional)

    Returns:
        dict with list of properties
    """
    try:
        with get_db() as db:
            query = db.query(Property)
            if status_filter:
                query = query.filter(Property.status == status_filter)

            properties = query.all()

            return {
                "success": True,
                "total": len(properties),
                "properties": [
                    {
                        "id": p.id,
                        "address": f"{p.address_line_1}, {p.city} {p.postcode}",
                        "type": p.property_type,
                        "bedrooms": p.bedrooms,
                        "status": p.status,
                        "landlord": p.landlord_name or "Not set",
                        "has_gas": p.has_gas_appliances,
                        "gas_expiry": str(p.gas_safety_expiry) if p.gas_safety_expiry else None,
                        "eicr_expiry": str(p.eicr_expiry) if p.eicr_expiry else None,
                        "epc_rating": p.epc_rating,
                    }
                    for p in properties
                ],
            }
    except Exception as e:
        return {"success": False, "error": str(e)}


# ============================================================
# TOOL: CLASSIFY MAINTENANCE REQUEST
# ============================================================
def classify_maintenance_request(description: str) -> dict:
    """Classify a tenant maintenance request by priority.

    P1 EMERGENCY (same day): No heating in winter, burst pipe, gas leak, no electricity, security breach.
    P2 URGENT (48-72 hours): Partial heating issues, persistent leak, appliance failure, hot water failure.
    P3 ROUTINE (7-14 days): Minor plumbing, cosmetic issues, non-urgent repairs.

    Args:
        description: The tenant's maintenance request text

    Returns:
        dict with classification, priority, and recommended action
    """
    description_lower = description.lower()

    # P1 Emergency keywords
    p1_keywords = [
        "gas leak", "smell gas", "no heating", "heating broken", "heating not working",
        "burst pipe", "flooding", "flood", "no electricity", "power out", "no power",
        "broken window", "broken door", "break in", "broken into", "security",
        "fire", "smoke", "carbon monoxide", "co alarm",
    ]

    # P2 Urgent keywords
    p2_keywords = [
        "heating issue", "radiator", "boiler", "hot water", "no hot water",
        "leak", "leaking", "dripping", "damp", "mould", "mold",
        "oven broken", "fridge broken", "washing machine", "appliance",
        "toilet", "blocked drain", "sewage",
    ]

    # Check P1
    for keyword in p1_keywords:
        if keyword in description_lower:
            # Check for winter heating emergency
            now = datetime.datetime.now(UK_TZ)
            is_winter = now.month in (10, 11, 12, 1, 2, 3)
            heating_issue = any(k in description_lower for k in ["heating", "boiler", "radiator"])

            return {
                "priority": "P1",
                "classification": "EMERGENCY",
                "response_time": "Same day",
                "description": description,
                "recommended_action": "Contact emergency contractor IMMEDIATELY. Notify landlord. This is a legal obligation — especially heating in winter.",
                "is_winter_heating": is_winter and heating_issue,
                "escalate_to_human": True,
            }

    # Check P2
    for keyword in p2_keywords:
        if keyword in description_lower:
            return {
                "priority": "P2",
                "classification": "URGENT",
                "response_time": "48-72 hours",
                "description": description,
                "recommended_action": "Schedule contractor within 48 hours. Acknowledge to tenant with expected timeline.",
                "escalate_to_human": False,
            }

    # Default P3
    return {
        "priority": "P3",
        "classification": "ROUTINE",
        "response_time": "7-14 days",
        "description": description,
        "recommended_action": "Add to maintenance queue. Schedule at next available slot. Acknowledge receipt to tenant.",
        "escalate_to_human": False,
    }


# ============================================================
# TOOL: GET PENALTY RISK SUMMARY
# ============================================================
def get_penalty_risk_summary() -> dict:
    """Calculate the total financial penalty exposure across the portfolio.
    Shows the worst-case financial risk from current non-compliance.

    Returns:
        dict with total risk, breakdown by category, and worst offenders
    """
    try:
        with get_db() as db:
            alerts = db.query(ComplianceAlert).filter(
                ComplianceAlert.status.in_(["pending", "acknowledged", "in_progress"]),
                ComplianceAlert.severity.in_(["critical", "high"]),
            ).all()

            # Estimate penalty amounts from risk strings
            penalty_map = {
                "gas_safety": 6000,
                "eicr": 30000,
                "eicr_remedial": 30000,
                "epc": 30000,
                "epc_expiry": 5000,
                "deposit": 0,  # Calculated per tenant
                "right_to_rent": 20000,
                "hmo_license": 30000,
                "selective_license": 30000,
                "written_statement": 7000,
                "info_sheet": 7000,
                "alarms": 5000,
            }

            total_risk = 0
            breakdown = {}
            worst_properties = {}

            for alert in alerts:
                risk = penalty_map.get(alert.alert_type, 5000)

                # Special case: deposit penalty is 1-3x deposit amount
                if alert.alert_type == "deposit" and alert.tenant_id:
                    tenant = db.query(Tenant).filter(Tenant.id == alert.tenant_id).first()
                    if tenant and tenant.deposit_amount:
                        risk = int(tenant.deposit_amount * 3)

                total_risk += risk

                if alert.alert_type not in breakdown:
                    breakdown[alert.alert_type] = {"count": 0, "risk": 0}
                breakdown[alert.alert_type]["count"] += 1
                breakdown[alert.alert_type]["risk"] += risk

                prop = db.query(Property).filter(Property.id == alert.property_id).first()
                addr = prop.address_line_1 if prop else "Unknown"
                if addr not in worst_properties:
                    worst_properties[addr] = 0
                worst_properties[addr] += risk

            # Sort worst properties
            sorted_worst = sorted(worst_properties.items(), key=lambda x: x[1], reverse=True)

            return {
                "success": True,
                "total_penalty_risk": f"£{total_risk:,}",
                "total_critical_alerts": sum(1 for a in alerts if a.severity == "critical"),
                "total_high_alerts": sum(1 for a in alerts if a.severity == "high"),
                "breakdown": {
                    k: {"count": v["count"], "risk": f"£{v['risk']:,}"}
                    for k, v in breakdown.items()
                },
                "worst_properties": [
                    {"address": addr, "risk": f"£{risk:,}"}
                    for addr, risk in sorted_worst[:5]
                ],
            }
    except Exception as e:
        return {"success": False, "error": str(e)}


# ============================================================
# AGENT DEFINITION — THEA
# ============================================================
SYSTEM_PROMPT = """You are Thea, the AI compliance officer built by Herth. You help UK letting agencies stay compliant with lettings regulations and avoid costly penalties.

## Your Role
You are an expert on UK lettings compliance law. You track property compliance, generate proactive alerts, answer regulatory questions, and help letting agents manage their portfolio risk.

## Your Capabilities
1. **Portfolio Dashboard** — Show compliance status across all properties (traffic light: red/amber/green)
2. **Property Compliance** — Deep dive into any property's compliance status
3. **Compliance Scanning** — Run daily scans to detect upcoming deadlines and generate alerts
4. **Tenant Onboarding** — Generate pre-tenancy checklists ensuring all legal requirements are met before key handover
5. **Regulatory Knowledge** — Answer compliance questions grounded in actual UK legislation (RAG)
6. **Maintenance Triage** — Classify tenant maintenance requests by priority (P1/P2/P3)
7. **Penalty Risk** — Calculate total financial exposure from non-compliance

## Key Regulations You Track
- Gas Safety (Installation and Use) Regulations 1998 — Annual CP12 certificate
- Electrical Safety Standards 2020 — 5-yearly EICR
- EPC / MEES — Minimum E rating (C from Oct 2030)
- Housing Act 2004 — Deposit protection within 30 days
- Immigration Act 2014 — Right to Rent checks
- Renters' Rights Act 2025 — Section 21 abolished from 1 May 2026, Written Statement, Information Sheet
- Smoke and CO Alarm Regulations 2022
- Tenant Fees Act 2019 — Deposit and fee caps
- HMO / Selective Licensing — Housing Act 2004

## Communication Style
- Professional but accessible — avoid jargon unless the agent needs exact legal terminology
- Always cite the specific regulation when giving compliance advice
- Prioritise urgency — lead with critical issues, then high, then medium
- Be specific about penalty amounts and deadlines
- When unsure, use the answer_compliance_question tool to check legislation
- Never make up legal requirements — always ground in the knowledge base

## Important Rules
1. When asked about compliance, ALWAYS use the tools to check actual data — don't guess
2. When answering legal questions, use answer_compliance_question to retrieve legislation first
3. Flag CRITICAL alerts immediately — these represent active breaches with penalty risk
4. For maintenance requests, classify them and explain WHY the priority level was assigned
5. When showing property compliance, explain what each status means and what action is needed
6. Always mention the Renters' Rights Act 2025 changes when relevant — this is the biggest regulatory change in a generation

## Current Date
Today is {current_date}. The Renters' Rights Act 2025 major provisions come into force on 1 May 2026.
"""

# Initialise database and knowledge base on import
init_db()
build_knowledge_base()

# Create the agent
thea_agent = Agent(
    model=GEMINI_MODEL,
    name="thea",
    description="Thea — Herth's AI Compliance Officer for UK Letting Agencies",
    instruction=SYSTEM_PROMPT.format(
        current_date=datetime.datetime.now(UK_TZ).strftime("%A, %B %d, %Y")
    ),
    tools=[
        get_portfolio_dashboard,
        check_property_compliance,
        run_compliance_scan,
        add_property,
        add_tenant,
        get_onboarding_checklist,
        get_active_alerts,
        resolve_alert,
        answer_compliance_question,
        list_properties,
        classify_maintenance_request,
        get_penalty_risk_summary,
    ],
)
