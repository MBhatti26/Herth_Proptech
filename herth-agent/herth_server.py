"""
Herth — FastAPI Server
API endpoints for the Thea compliance agent.
Deploy on Google Cloud Run at api.getherth.co.uk
"""

import os
import json
import datetime
from zoneinfo import ZoneInfo
from fastapi import FastAPI, Request, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types
import httpx

from herth_agent import thea_agent
from models import (
    init_db, seed_demo_data, get_db,
    Property, Tenant, ComplianceAlert, RentPayment
)
from compliance_engine import (
    run_full_compliance_scan,
    get_property_compliance_status,
    get_portfolio_overview,
)

UK_TZ = ZoneInfo("Europe/London")

app = FastAPI(
    title="Herth API",
    description="AI Compliance Agent for UK Letting Agencies",
    version="1.0.0",
)

# CORS — allow frontend at app.getherth.co.uk
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "https://app.getherth.co.uk",
        "https://getherth.co.uk",
        "http://localhost:3000",
        "http://localhost:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# WhatsApp config for proactive compliance alerts
WHATSAPP_TOKEN = os.environ.get("WHATSAPP_TOKEN", "")
WHATSAPP_PHONE_ID = os.environ.get("WHATSAPP_PHONE_ID", "")

# Session management
session_service = InMemorySessionService()

# Agent runner
runner = Runner(
    agent=thea_agent,
    app_name="herth",
    session_service=session_service,
)

# Initialise DB with demo data on startup
@app.on_event("startup")
async def startup():
    init_db()
    seed_demo_data()


# ============================================================
# CHAT — MAIN AGENT ENDPOINT
# ============================================================
@app.post("/chat")
async def chat(request: Request):
    """
    Main conversational endpoint for the Thea agent.
    Send a natural language message, get a compliance-grounded response.

    Expects JSON: { "message": "...", "session_id": "..." }
    Returns JSON: { "response": "...", "session_id": "..." }
    """
    body = await request.json()
    message_text = body.get("message", body.get("messageText", ""))
    session_id = body.get("session_id", "default")
    user_id = body.get("user_id", "api_user")

    if not message_text:
        return {"response": "Please send a message.", "session_id": session_id}

    # Get or create session
    session = await session_service.get_session(
        app_name="herth",
        user_id=user_id,
        session_id=session_id,
    )
    if session is None:
        session = await session_service.create_session(
            app_name="herth",
            user_id=user_id,
            session_id=session_id,
        )

    user_message = types.Content(
        role="user",
        parts=[types.Part(text=message_text)]
    )

    final_response = ""
    async for event in runner.run_async(
        user_id=user_id,
        session_id=session_id,
        new_message=user_message,
    ):
        if event.is_final_response():
            for part in event.content.parts:
                if part.text:
                    final_response += part.text

    if not final_response:
        final_response = "I couldn't process that request. Could you try rephrasing?"

    return {"response": final_response, "session_id": session_id}


# ============================================================
# REST API — PROPERTIES
# ============================================================
@app.get("/api/properties")
async def api_list_properties():
    """List all properties with basic compliance info."""
    with get_db() as db:
        properties = db.query(Property).all()
        return {
            "properties": [
                {
                    "id": p.id,
                    "address": f"{p.address_line_1}, {p.city} {p.postcode}",
                    "type": p.property_type,
                    "bedrooms": p.bedrooms,
                    "status": p.status,
                    "landlord": p.landlord_name,
                    "gas_safety_expiry": str(p.gas_safety_expiry) if p.gas_safety_expiry else None,
                    "eicr_expiry": str(p.eicr_expiry) if p.eicr_expiry else None,
                    "epc_rating": p.epc_rating,
                    "epc_expiry": str(p.epc_expiry) if p.epc_expiry else None,
                }
                for p in properties
            ],
            "total": len(properties),
        }


@app.get("/api/properties/{property_id}")
async def api_get_property(property_id: str):
    """Get detailed property info with compliance status."""
    result = get_property_compliance_status(property_id)
    if "error" in result:
        raise HTTPException(status_code=404, detail=result["error"])
    return result


@app.get("/api/properties/{property_id}/compliance")
async def api_property_compliance(property_id: str):
    """Get compliance-only view for a property."""
    return get_property_compliance_status(property_id)


# ============================================================
# REST API — ALERTS
# ============================================================
@app.get("/api/alerts")
async def api_list_alerts(severity: str = None, alert_type: str = None):
    """List all active compliance alerts."""
    with get_db() as db:
        query = db.query(ComplianceAlert).filter(
            ComplianceAlert.status.in_(["pending", "acknowledged", "in_progress"])
        )
        if severity:
            query = query.filter(ComplianceAlert.severity == severity)
        if alert_type:
            query = query.filter(ComplianceAlert.alert_type == alert_type)

        alerts = query.order_by(ComplianceAlert.severity).all()

        prop_ids = {a.property_id for a in alerts}
        props = {
            p.id: p.address_line_1
            for p in db.query(Property).filter(Property.id.in_(prop_ids)).all()
        }

        return {
            "alerts": [
                {
                    "id": a.id,
                    "property_id": a.property_id,
                    "property_address": props.get(a.property_id, ""),
                    "type": a.alert_type,
                    "severity": a.severity,
                    "title": a.title,
                    "description": a.description,
                    "due_date": str(a.due_date) if a.due_date else None,
                    "penalty_risk": a.penalty_risk,
                    "status": a.status,
                    "created_at": str(a.created_at),
                }
                for a in alerts
            ],
            "total": len(alerts),
        }


@app.post("/api/alerts/{alert_id}/resolve")
async def api_resolve_alert(alert_id: str, request: Request):
    """Resolve a compliance alert."""
    body = await request.json()
    note = body.get("note", "")

    with get_db() as db:
        alert = db.query(ComplianceAlert).filter(ComplianceAlert.id == alert_id).first()
        if not alert:
            raise HTTPException(status_code=404, detail="Alert not found")

        alert.status = "resolved"
        alert.resolved_date = datetime.date.today()
        if note:
            alert.description = (alert.description or "") + f"\n\nResolution: {note}"
        db.commit()

        return {"success": True, "message": f"Alert resolved: {alert.title}"}


# ============================================================
# REST API — DASHBOARD
# ============================================================
@app.get("/api/dashboard")
async def api_dashboard():
    """Get portfolio-wide compliance dashboard data."""
    return get_portfolio_overview()


# ============================================================
# CRON — DAILY COMPLIANCE SCAN
# ============================================================
@app.post("/daily-scan")
async def daily_scan():
    """
    Triggered by Cloud Scheduler once per day.
    Scans all properties, generates new compliance alerts,
    and optionally sends WhatsApp notifications for critical issues.
    """
    try:
        result = run_full_compliance_scan()

        # Send WhatsApp alert for critical issues
        critical_alerts = [a for a in result["alerts"] if a["severity"] == "critical"]
        if critical_alerts and WHATSAPP_TOKEN and WHATSAPP_PHONE_ID:
            msg = f"🚨 *Herth Compliance Alert*\n\n"
            msg += f"Daily scan found {len(critical_alerts)} CRITICAL issue(s):\n\n"
            for alert in critical_alerts[:5]:
                msg += f"🔴 {alert['title']}\n"
                msg += f"   Penalty risk: {alert['penalty_risk']}\n\n"
            msg += "Log in to app.getherth.co.uk to take action."

            # Send to configured agency contacts
            # (In production, loop through agency contacts)

        return {
            "success": True,
            "scan": result,
            "critical_count": len(critical_alerts),
        }
    except Exception as e:
        return {"success": False, "error": str(e)}


# ============================================================
# WHATSAPP WEBHOOK — TENANT MESSAGES
# ============================================================
@app.post("/webhook/whatsapp")
async def whatsapp_webhook(request: Request):
    """
    Receive WhatsApp messages from tenants via Meta Business API.
    Classify the message, auto-respond or escalate.
    """
    body = await request.json()

    # Meta sends verification challenges
    if body.get("object") == "whatsapp_business_account":
        changes = body.get("entry", [{}])[0].get("changes", [{}])
        for change in changes:
            messages = change.get("value", {}).get("messages", [])
            for msg in messages:
                phone = msg.get("from", "")
                text = msg.get("text", {}).get("body", "")

                if not text:
                    continue

                # Route through Thea agent
                session_id = f"whatsapp_tenant_{phone}"
                user_id = f"tenant_{phone}"

                session = await session_service.get_session(
                    app_name="herth", user_id=user_id, session_id=session_id,
                )
                if session is None:
                    session = await session_service.create_session(
                        app_name="herth", user_id=user_id, session_id=session_id,
                    )

                user_message = types.Content(
                    role="user",
                    parts=[types.Part(text=f"[Tenant message from {phone}]: {text}")]
                )

                response_text = ""
                async for event in runner.run_async(
                    user_id=user_id,
                    session_id=session_id,
                    new_message=user_message,
                ):
                    if event.is_final_response():
                        for part in event.content.parts:
                            if part.text:
                                response_text += part.text

                # Send reply via WhatsApp
                if response_text and WHATSAPP_TOKEN:
                    await _send_whatsapp(phone, response_text)

    return {"status": "ok"}


@app.get("/webhook/whatsapp")
async def whatsapp_verify(request: Request):
    """WhatsApp webhook verification."""
    mode = request.query_params.get("hub.mode")
    token = request.query_params.get("hub.verify_token")
    challenge = request.query_params.get("hub.challenge")

    verify_token = os.environ.get("WHATSAPP_VERIFY_TOKEN", "herth_verify_2026")

    if mode == "subscribe" and token == verify_token:
        return int(challenge)

    raise HTTPException(status_code=403, detail="Verification failed")


async def _send_whatsapp(phone: str, message: str):
    """Send a WhatsApp message."""
    if not WHATSAPP_TOKEN or not WHATSAPP_PHONE_ID:
        return

    url = f"https://graph.facebook.com/v21.0/{WHATSAPP_PHONE_ID}/messages"
    async with httpx.AsyncClient() as client:
        await client.post(
            url,
            headers={
                "Authorization": f"Bearer {WHATSAPP_TOKEN}",
                "Content-Type": "application/json",
            },
            json={
                "messaging_product": "whatsapp",
                "to": phone,
                "type": "text",
                "text": {"body": message[:4096]},
            },
            timeout=30,
        )


# ============================================================
# HEALTH CHECK
# ============================================================
@app.get("/health")
async def health():
    """Health check endpoint."""
    with get_db() as db:
        prop_count = db.query(Property).count()
        alert_count = db.query(ComplianceAlert).filter(
            ComplianceAlert.status.in_(["pending", "acknowledged", "in_progress"])
        ).count()

    return {
        "status": "ok",
        "service": "herth-api",
        "agent": "thea",
        "version": "1.0.0",
        "properties": prop_count,
        "active_alerts": alert_count,
        "timestamp": datetime.datetime.now(UK_TZ).isoformat(),
    }


if __name__ == "__main__":
    import uvicorn
    port = int(os.environ.get("PORT", 8080))
    uvicorn.run(app, host="0.0.0.0", port=port)
