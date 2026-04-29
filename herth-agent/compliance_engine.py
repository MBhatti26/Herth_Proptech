"""
Herth — Compliance Engine
Scans all properties, generates alerts at threshold intervals,
calculates severity and penalty risks per UK lettings law.
"""

import datetime
from models import (
    get_db, Property, Tenant, ComplianceAlert
)


# ============================================================
# THRESHOLD CONFIGURATION
# ============================================================
# Days before expiry → (severity, alert_prefix)
GAS_THRESHOLDS = [
    (0, "critical", "EXPIRED"),
    (7, "critical", "CRITICAL"),
    (30, "high", "URGENT"),
    (60, "medium", "ACTION NEEDED"),
    (90, "low", "REMINDER"),
]

EICR_THRESHOLDS = [
    (0, "critical", "EXPIRED"),
    (7, "critical", "CRITICAL"),
    (30, "high", "URGENT"),
    (60, "medium", "ACTION NEEDED"),
    (90, "low", "REMINDER"),
]

EPC_THRESHOLDS = [
    (0, "critical", "EXPIRED"),
    (30, "high", "URGENT"),
    (90, "medium", "ACTION NEEDED"),
    (180, "low", "REMINDER"),
]

LICENSE_THRESHOLDS = [
    (0, "critical", "EXPIRED"),
    (7, "critical", "CRITICAL"),
    (30, "high", "URGENT"),
    (60, "medium", "ACTION NEEDED"),
    (90, "low", "REMINDER"),
]


def _days_until(expiry_date, today=None):
    """Calculate days until an expiry date. Negative = overdue."""
    if expiry_date is None:
        return None
    if today is None:
        today = datetime.date.today()
    return (expiry_date - today).days


def _get_threshold_alert(days_remaining, thresholds):
    """Determine which threshold band a days_remaining falls into.
    Returns (severity, prefix) or None if not within any threshold."""
    if days_remaining is None:
        return None
    for threshold_days, severity, prefix in thresholds:
        if days_remaining <= threshold_days:
            return (severity, prefix)
    return None


def _alert_exists(db, property_id, alert_type, severity, tenant_id=None):
    """Check if an active alert of this type/severity already exists."""
    query = db.query(ComplianceAlert).filter(
        ComplianceAlert.property_id == property_id,
        ComplianceAlert.alert_type == alert_type,
        ComplianceAlert.severity == severity,
        ComplianceAlert.status.in_(["pending", "acknowledged", "in_progress"]),
    )
    if tenant_id:
        query = query.filter(ComplianceAlert.tenant_id == tenant_id)
    return query.first() is not None


# ============================================================
# PROPERTY-LEVEL COMPLIANCE CHECKS
# ============================================================
def check_gas_safety(prop: Property, db, today=None):
    """Check gas safety certificate compliance."""
    alerts = []
    if not prop.has_gas_appliances:
        return alerts

    days = _days_until(prop.gas_safety_expiry, today)
    result = _get_threshold_alert(days, GAS_THRESHOLDS)

    if result and not _alert_exists(db, prop.id, "gas_safety", result[0]):
        severity, prefix = result
        if days <= 0:
            title = f"{prefix}: Gas safety certificate for {prop.address_line_1} has EXPIRED"
            desc = (f"Gas safety certificate expired {abs(days)} day(s) ago. "
                    f"Property is non-compliant. Immediate booking required. "
                    f"Notify landlord {prop.landlord_name} urgently.")
        else:
            title = f"{prefix}: Gas safety for {prop.address_line_1} expires in {days} days"
            desc = (f"Gas safety certificate expires on {prop.gas_safety_expiry}. "
                    f"Book Gas Safe registered engineer now.")
            if days <= 60:
                desc += " Renewing now preserves anniversary date."

        alert = ComplianceAlert(
            property_id=prop.id,
            alert_type="gas_safety",
            severity=severity,
            title=title,
            description=desc,
            due_date=prop.gas_safety_expiry,
            penalty_risk="Up to £6,000 per breach. Up to 6 months imprisonment.",
            auto_generated=True,
        )
        db.add(alert)
        alerts.append(alert)
    return alerts


def check_eicr(prop: Property, db, today=None):
    """Check EICR compliance including remedial work deadlines."""
    alerts = []
    if today is None:
        today = datetime.date.today()

    # Check EICR expiry
    days = _days_until(prop.eicr_expiry, today)
    result = _get_threshold_alert(days, EICR_THRESHOLDS)

    if result and not _alert_exists(db, prop.id, "eicr", result[0]):
        severity, prefix = result
        if days <= 0:
            title = f"{prefix}: EICR for {prop.address_line_1} has EXPIRED"
            desc = f"EICR expired {abs(days)} day(s) ago. Book qualified electrician immediately."
        else:
            title = f"{prefix}: EICR for {prop.address_line_1} expires in {days} days"
            desc = f"EICR expires on {prop.eicr_expiry}. Book inspection with NICEIC/ELECSA registered electrician."

        alert = ComplianceAlert(
            property_id=prop.id,
            alert_type="eicr",
            severity=severity,
            title=title,
            description=desc,
            due_date=prop.eicr_expiry,
            penalty_risk="Up to £30,000 local council penalty. Insurance invalidation.",
            auto_generated=True,
        )
        db.add(alert)
        alerts.append(alert)

    # Check EICR remedial work deadline (C1/C2 results)
    if prop.eicr_last_result in ("C1", "C2") and not prop.eicr_remedial_complete:
        rem_days = _days_until(prop.eicr_remedial_deadline, today)
        if rem_days is not None and rem_days <= 7:
            if not _alert_exists(db, prop.id, "eicr_remedial", "critical"):
                sev = "critical" if rem_days <= 0 else "high"
                if rem_days <= 0:
                    title = f"OVERDUE: EICR remedial work for {prop.address_line_1}"
                    desc = f"Remedial work deadline passed {abs(rem_days)} days ago. Result was {prop.eicr_last_result}."
                else:
                    title = f"URGENT: EICR remedial deadline in {rem_days} days at {prop.address_line_1}"
                    desc = f"EICR result {prop.eicr_last_result} requires remedial work by {prop.eicr_remedial_deadline}."

                if prop.eicr_last_result == "C1":
                    desc += " DANGER PRESENT — circuit must be isolated."

                alert = ComplianceAlert(
                    property_id=prop.id,
                    alert_type="eicr_remedial",
                    severity=sev,
                    title=title,
                    description=desc,
                    due_date=prop.eicr_remedial_deadline,
                    penalty_risk="Up to £30,000. Must notify tenant AND council within 28 days of remediation.",
                    auto_generated=True,
                )
                db.add(alert)
                alerts.append(alert)

    return alerts


def check_epc(prop: Property, db, today=None):
    """Check EPC compliance — current MEES + 2030 upgrade requirement."""
    alerts = []
    if today is None:
        today = datetime.date.today()

    # EPC below minimum E — cannot legally let
    if prop.epc_rating and prop.epc_rating in ("F", "G"):
        if not _alert_exists(db, prop.id, "epc", "critical"):
            alert = ComplianceAlert(
                property_id=prop.id,
                alert_type="epc",
                severity="critical",
                title=f"ILLEGAL TO LET: {prop.address_line_1} has EPC rating {prop.epc_rating}",
                description=f"Property rated {prop.epc_rating} — below minimum E under MEES. Cannot legally let until upgraded.",
                due_date=today,
                penalty_risk="Up to £30,000 per property.",
                auto_generated=True,
            )
            db.add(alert)
            alerts.append(alert)

    # EPC below C — 2030 deadline warning
    elif prop.epc_rating and prop.epc_rating in ("D", "E"):
        deadline_2030 = datetime.date(2030, 10, 1)
        days_to_2030 = (deadline_2030 - today).days
        if days_to_2030 <= 1825 and not _alert_exists(db, prop.id, "epc", "medium"):  # ~5 years
            alert = ComplianceAlert(
                property_id=prop.id,
                alert_type="epc",
                severity="medium",
                title=f"EPC upgrade needed: {prop.address_line_1} rated {prop.epc_rating}",
                description=f"Must reach EPC C by 1 October 2030 ({days_to_2030} days). Plan energy improvements now.",
                due_date=deadline_2030,
                penalty_risk="Up to £30,000 per property from Oct 2030.",
                auto_generated=True,
            )
            db.add(alert)
            alerts.append(alert)

    # EPC expiry check
    days = _days_until(prop.epc_expiry, today)
    result = _get_threshold_alert(days, EPC_THRESHOLDS)
    if result and not _alert_exists(db, prop.id, "epc_expiry", result[0]):
        severity, prefix = result
        title = f"{prefix}: EPC for {prop.address_line_1} {'expired' if days <= 0 else f'expires in {days} days'}"
        desc = f"EPC expires {prop.epc_expiry}. Commission new assessment before marketing/re-letting."
        alert = ComplianceAlert(
            property_id=prop.id,
            alert_type="epc_expiry",
            severity=severity,
            title=title,
            description=desc,
            due_date=prop.epc_expiry,
            penalty_risk="Cannot market or let without valid EPC. Up to £5,000 fine.",
            auto_generated=True,
        )
        db.add(alert)
        alerts.append(alert)

    return alerts


def check_licensing(prop: Property, db, today=None):
    """Check HMO and selective licensing compliance."""
    alerts = []
    if today is None:
        today = datetime.date.today()

    if prop.hmo_license_required and prop.hmo_license_expiry:
        days = _days_until(prop.hmo_license_expiry, today)
        result = _get_threshold_alert(days, LICENSE_THRESHOLDS)
        if result and not _alert_exists(db, prop.id, "hmo_license", result[0]):
            severity, prefix = result
            title = f"{prefix}: HMO licence for {prop.address_line_1} {'expired' if days <= 0 else f'expires in {days} days'}"
            desc = f"HMO licence expires {prop.hmo_license_expiry}. Apply for renewal immediately."
            alert = ComplianceAlert(
                property_id=prop.id,
                alert_type="hmo_license",
                severity=severity,
                title=title,
                description=desc,
                due_date=prop.hmo_license_expiry,
                penalty_risk="Unlimited fine. Rent Repayment Order (up to 12 months' rent). Criminal offence.",
                auto_generated=True,
            )
            db.add(alert)
            alerts.append(alert)

    if prop.selective_license_required and prop.selective_license_expiry:
        days = _days_until(prop.selective_license_expiry, today)
        result = _get_threshold_alert(days, LICENSE_THRESHOLDS)
        if result and not _alert_exists(db, prop.id, "selective_license", result[0]):
            severity, prefix = result
            title = f"{prefix}: Selective licence for {prop.address_line_1} {'expired' if days <= 0 else f'expires in {days} days'}"
            alert = ComplianceAlert(
                property_id=prop.id,
                alert_type="selective_license",
                severity=severity,
                title=title,
                due_date=prop.selective_license_expiry,
                penalty_risk="Up to £30,000 civil penalty. Rent Repayment Order.",
                auto_generated=True,
            )
            db.add(alert)
            alerts.append(alert)

    return alerts


# ============================================================
# TENANT-LEVEL COMPLIANCE CHECKS
# ============================================================
def check_deposit_protection(tenant: Tenant, prop: Property, db, today=None):
    """Check deposit protection and prescribed information compliance."""
    alerts = []
    if today is None:
        today = datetime.date.today()

    if tenant.deposit_amount and tenant.deposit_received_date and not tenant.deposit_protected:
        deadline = tenant.deposit_received_date + datetime.timedelta(days=30)
        days = _days_until(deadline, today)

        if days is not None and days <= 7:
            if not _alert_exists(db, prop.id, "deposit", "critical", tenant.id):
                if days <= 0:
                    sev = "critical"
                    title = f"BREACH: Deposit for {tenant.first_name} {tenant.last_name} NOT PROTECTED"
                    desc = (f"Deposit of £{tenant.deposit_amount:.2f} received on {tenant.deposit_received_date}. "
                            f"30-day deadline was {deadline} — {abs(days)} days overdue. "
                            f"Court MUST order 1-3x deposit penalty (£{tenant.deposit_amount:.2f}-£{tenant.deposit_amount*3:.2f}). "
                            f"Blocks ability to serve possession notices.")
                else:
                    sev = "high"
                    title = f"URGENT: Protect deposit for {tenant.first_name} {tenant.last_name} — {days} days left"
                    desc = f"Deposit of £{tenant.deposit_amount:.2f} must be protected by {deadline}."

                alert = ComplianceAlert(
                    property_id=prop.id,
                    tenant_id=tenant.id,
                    alert_type="deposit",
                    severity=sev,
                    title=title,
                    description=desc,
                    due_date=deadline,
                    penalty_risk=f"1-3x deposit (£{tenant.deposit_amount:.2f}-£{tenant.deposit_amount*3:.2f}). Blocks possession.",
                    auto_generated=True,
                )
                db.add(alert)
                alerts.append(alert)

    # Prescribed information
    if tenant.deposit_protected and not tenant.prescribed_info_served:
        if not _alert_exists(db, prop.id, "deposit", "high", tenant.id):
            alert = ComplianceAlert(
                property_id=prop.id,
                tenant_id=tenant.id,
                alert_type="deposit",
                severity="high",
                title=f"Prescribed Information not served to {tenant.first_name} {tenant.last_name}",
                description="Deposit is protected but Prescribed Information has not been served. Blocks possession rights.",
                penalty_risk="1-3x deposit penalty. Cannot serve valid possession notice.",
                auto_generated=True,
            )
            db.add(alert)
            alerts.append(alert)

    return alerts


def check_right_to_rent(tenant: Tenant, prop: Property, db, today=None):
    """Check Right to Rent compliance for time-limited permissions."""
    alerts = []
    if today is None:
        today = datetime.date.today()

    if not tenant.right_to_rent_verified:
        if not _alert_exists(db, prop.id, "right_to_rent", "critical", tenant.id):
            alert = ComplianceAlert(
                property_id=prop.id,
                tenant_id=tenant.id,
                alert_type="right_to_rent",
                severity="critical",
                title=f"Right to Rent NOT VERIFIED for {tenant.first_name} {tenant.last_name}",
                description="Right to Rent check has not been completed. Required for all adult occupants.",
                penalty_risk="Up to £20,000 per illegal occupier. Up to 5 years imprisonment.",
                auto_generated=True,
            )
            db.add(alert)
            alerts.append(alert)

    if tenant.right_to_rent_type == "list_b_time_limited" and tenant.right_to_rent_expiry:
        days = _days_until(tenant.right_to_rent_expiry, today)
        if days is not None and days <= 30:
            if not _alert_exists(db, prop.id, "right_to_rent", "critical" if days <= 0 else "high", tenant.id):
                if days <= 0:
                    sev = "critical"
                    title = f"EXPIRED: Right to Rent for {tenant.first_name} {tenant.last_name}"
                    desc = f"Permission expired {abs(days)} days ago. Re-check required immediately."
                else:
                    sev = "high"
                    title = f"URGENT: Right to Rent re-check due for {tenant.first_name} {tenant.last_name} in {days} days"
                    desc = f"Permission expires {tenant.right_to_rent_expiry}. Request updated documents now."

                alert = ComplianceAlert(
                    property_id=prop.id,
                    tenant_id=tenant.id,
                    alert_type="right_to_rent",
                    severity=sev,
                    title=title,
                    description=desc,
                    due_date=tenant.right_to_rent_expiry,
                    penalty_risk="Up to £20,000 per illegal occupier. Up to 5 years imprisonment.",
                    auto_generated=True,
                )
                db.add(alert)
                alerts.append(alert)

    return alerts


def check_renters_rights_act(tenant: Tenant, prop: Property, db, today=None):
    """Check Renters' Rights Act 2025 compliance — written statement + info sheet."""
    alerts = []
    if today is None:
        today = datetime.date.today()

    rra_date = datetime.date(2026, 5, 1)
    info_sheet_deadline = datetime.date(2026, 5, 31)

    # Written Statement — required for tenancies starting from 1 May 2026
    if tenant.tenancy_start_date >= rra_date and not tenant.written_statement_provided:
        if not _alert_exists(db, prop.id, "written_statement", "critical", tenant.id):
            alert = ComplianceAlert(
                property_id=prop.id,
                tenant_id=tenant.id,
                alert_type="written_statement",
                severity="critical",
                title=f"Written Statement required for {tenant.first_name} {tenant.last_name}",
                description="Renters' Rights Act requires Written Statement of Terms before tenancy starts (new tenancies from 1 May 2026).",
                due_date=tenant.tenancy_start_date,
                penalty_risk="Up to £7,000 first offence. Up to £40,000 continuing breach.",
                auto_generated=True,
            )
            db.add(alert)
            alerts.append(alert)

    # Info Sheet — must be provided to ALL tenants by 31 May 2026
    if today >= rra_date and not tenant.info_sheet_provided:
        if not _alert_exists(db, prop.id, "info_sheet", "high" if today <= info_sheet_deadline else "critical", tenant.id):
            if today > info_sheet_deadline:
                sev = "critical"
                title = f"OVERDUE: Information Sheet not provided to {tenant.first_name} {tenant.last_name}"
                desc = f"Deadline was 31 May 2026 — {(today - info_sheet_deadline).days} days overdue."
            else:
                sev = "high"
                days_left = (info_sheet_deadline - today).days
                title = f"Info Sheet due for {tenant.first_name} {tenant.last_name} — {days_left} days left"
                desc = f"Renters' Rights Act Information Sheet must be provided by 31 May 2026."

            alert = ComplianceAlert(
                property_id=prop.id,
                tenant_id=tenant.id,
                alert_type="info_sheet",
                severity=sev,
                title=title,
                description=desc,
                due_date=info_sheet_deadline,
                penalty_risk="Up to £7,000 first offence. Up to £40,000 continuing breach.",
                auto_generated=True,
            )
            db.add(alert)
            alerts.append(alert)

    return alerts


# ============================================================
# MAIN SCAN — RUN DAILY
# ============================================================
def run_full_compliance_scan():
    """
    Run a complete compliance scan across all properties and tenants.
    Call this from a CRON job / Cloud Scheduler daily.
    Returns summary of all new alerts generated.
    """
    today = datetime.date.today()
    all_alerts = []

    with get_db() as db:
        properties = db.query(Property).all()

        for prop in properties:
            # Property-level checks
            all_alerts.extend(check_gas_safety(prop, db, today))
            all_alerts.extend(check_eicr(prop, db, today))
            all_alerts.extend(check_epc(prop, db, today))
            all_alerts.extend(check_licensing(prop, db, today))

            # Tenant-level checks
            tenants = db.query(Tenant).filter(
                Tenant.property_id == prop.id,
                Tenant.is_active == True
            ).all()

            for tenant in tenants:
                all_alerts.extend(check_deposit_protection(tenant, prop, db, today))
                all_alerts.extend(check_right_to_rent(tenant, prop, db, today))
                all_alerts.extend(check_renters_rights_act(tenant, prop, db, today))

        db.commit()

        # Build result inside session scope to avoid detached instance errors
        result = {
            "scan_date": str(today),
            "properties_scanned": len(properties),
            "new_alerts": len(all_alerts),
            "alerts": [
                {
                    "type": a.alert_type,
                    "severity": a.severity,
                    "title": a.title,
                    "property": a.property_id,
                    "penalty_risk": a.penalty_risk,
                }
                for a in all_alerts
            ],
        }

    return result


def get_property_compliance_status(property_id: str) -> dict:
    """Get full compliance status for a single property."""
    today = datetime.date.today()

    with get_db() as db:
        prop = db.query(Property).filter(Property.id == property_id).first()
        if not prop:
            return {"error": "Property not found"}

        # Calculate status for each compliance area
        status = {
            "property_id": prop.id,
            "address": f"{prop.address_line_1}, {prop.city} {prop.postcode}",
            "compliance": {},
            "overall": "compliant",
        }

        # Gas Safety
        if prop.has_gas_appliances:
            days = _days_until(prop.gas_safety_expiry, today)
            if days is None:
                status["compliance"]["gas_safety"] = {"status": "missing", "color": "red"}
            elif days <= 0:
                status["compliance"]["gas_safety"] = {"status": "expired", "color": "red", "days": days}
            elif days <= 30:
                status["compliance"]["gas_safety"] = {"status": "expiring_soon", "color": "amber", "days": days}
            else:
                status["compliance"]["gas_safety"] = {"status": "compliant", "color": "green", "days": days}
        else:
            status["compliance"]["gas_safety"] = {"status": "not_applicable", "color": "grey"}

        # EICR
        days = _days_until(prop.eicr_expiry, today)
        if days is None:
            status["compliance"]["eicr"] = {"status": "missing", "color": "red"}
        elif days <= 0:
            status["compliance"]["eicr"] = {"status": "expired", "color": "red", "days": days}
        elif days <= 60:
            status["compliance"]["eicr"] = {"status": "expiring_soon", "color": "amber", "days": days}
        else:
            status["compliance"]["eicr"] = {"status": "compliant", "color": "green", "days": days}

        if prop.eicr_last_result in ("C1", "C2") and not prop.eicr_remedial_complete:
            status["compliance"]["eicr"]["remedial_required"] = True
            status["compliance"]["eicr"]["result"] = prop.eicr_last_result
            status["compliance"]["eicr"]["color"] = "red"

        # EPC
        if prop.epc_rating in ("F", "G"):
            status["compliance"]["epc"] = {"status": "below_minimum", "color": "red", "rating": prop.epc_rating}
        elif prop.epc_rating in ("D", "E"):
            status["compliance"]["epc"] = {"status": "upgrade_needed_2030", "color": "amber", "rating": prop.epc_rating}
        else:
            status["compliance"]["epc"] = {"status": "compliant", "color": "green", "rating": prop.epc_rating}

        # HMO License
        if prop.hmo_license_required:
            days = _days_until(prop.hmo_license_expiry, today)
            if days is None:
                status["compliance"]["hmo_license"] = {"status": "missing", "color": "red"}
            elif days <= 0:
                status["compliance"]["hmo_license"] = {"status": "expired", "color": "red", "days": days}
            elif days <= 30:
                status["compliance"]["hmo_license"] = {"status": "expiring_soon", "color": "amber", "days": days}
            else:
                status["compliance"]["hmo_license"] = {"status": "compliant", "color": "green", "days": days}

        # Tenants
        tenants = db.query(Tenant).filter(
            Tenant.property_id == prop.id, Tenant.is_active == True
        ).all()

        status["tenants"] = []
        for t in tenants:
            t_status = {
                "name": f"{t.first_name} {t.last_name}",
                "deposit_protected": t.deposit_protected,
                "prescribed_info": t.prescribed_info_served,
                "right_to_rent": t.right_to_rent_verified,
                "written_statement": t.written_statement_provided,
                "info_sheet": t.info_sheet_provided,
                "documents_provided": {
                    "gas_safety": t.gas_safety_provided,
                    "eicr": t.eicr_provided,
                    "epc": t.epc_provided,
                },
            }
            if t.right_to_rent_type == "list_b_time_limited" and t.right_to_rent_expiry:
                t_status["right_to_rent_expiry"] = str(t.right_to_rent_expiry)
                t_status["right_to_rent_days"] = _days_until(t.right_to_rent_expiry, today)

            status["tenants"].append(t_status)

        # Active alerts
        active_alerts = db.query(ComplianceAlert).filter(
            ComplianceAlert.property_id == prop.id,
            ComplianceAlert.status.in_(["pending", "acknowledged", "in_progress"]),
        ).order_by(ComplianceAlert.severity).all()

        status["active_alerts"] = [
            {
                "id": a.id,
                "type": a.alert_type,
                "severity": a.severity,
                "title": a.title,
                "due_date": str(a.due_date) if a.due_date else None,
                "penalty_risk": a.penalty_risk,
            }
            for a in active_alerts
        ]

        # Overall status
        has_critical = any(a.severity == "critical" for a in active_alerts)
        has_high = any(a.severity == "high" for a in active_alerts)
        any_red = any(
            v.get("color") == "red"
            for v in status["compliance"].values()
            if isinstance(v, dict)
        )

        if has_critical or any_red:
            status["overall"] = "non_compliant"
        elif has_high:
            status["overall"] = "at_risk"
        else:
            status["overall"] = "compliant"

    return status


def get_portfolio_overview() -> dict:
    """Get compliance overview across all properties."""
    today = datetime.date.today()

    with get_db() as db:
        properties = db.query(Property).all()
        total = len(properties)

        # Count active alerts by severity
        alerts = db.query(ComplianceAlert).filter(
            ComplianceAlert.status.in_(["pending", "acknowledged", "in_progress"])
        ).all()

        critical_count = sum(1 for a in alerts if a.severity == "critical")
        high_count = sum(1 for a in alerts if a.severity == "high")
        medium_count = sum(1 for a in alerts if a.severity == "medium")
        low_count = sum(1 for a in alerts if a.severity == "low")

        # Count property compliance
        compliant = 0
        at_risk = 0
        non_compliant = 0

        for prop in properties:
            prop_alerts = [a for a in alerts if a.property_id == prop.id]
            if any(a.severity == "critical" for a in prop_alerts):
                non_compliant += 1
            elif any(a.severity == "high" for a in prop_alerts):
                at_risk += 1
            else:
                compliant += 1

        # Upcoming deadlines (next 30 days)
        thirty_days = today + datetime.timedelta(days=30)
        upcoming = []
        for prop in properties:
            for field, label in [
                ("gas_safety_expiry", "Gas Safety"),
                ("eicr_expiry", "EICR"),
                ("epc_expiry", "EPC"),
                ("hmo_license_expiry", "HMO Licence"),
                ("selective_license_expiry", "Selective Licence"),
            ]:
                expiry = getattr(prop, field, None)
                if expiry and expiry <= thirty_days:
                    upcoming.append({
                        "property": prop.address_line_1,
                        "type": label,
                        "expiry": str(expiry),
                        "days": (expiry - today).days,
                    })

        upcoming.sort(key=lambda x: x["days"])

    return {
        "total_properties": total,
        "compliant": compliant,
        "at_risk": at_risk,
        "non_compliant": non_compliant,
        "alerts": {
            "critical": critical_count,
            "high": high_count,
            "medium": medium_count,
            "low": low_count,
            "total": len(alerts),
        },
        "upcoming_deadlines": upcoming[:10],
        "scan_date": str(today),
    }


if __name__ == "__main__":
    result = run_full_compliance_scan()
    print(f"Scan complete: {result['new_alerts']} new alerts from {result['properties_scanned']} properties")
    for alert in result["alerts"]:
        print(f"  [{alert['severity'].upper()}] {alert['title']}")
