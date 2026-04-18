# UK Lettings Compliance Knowledge Base
## For AI Letting Agent MVP Development

*Last updated: April 2026*

---

## THE TENANT LIFECYCLE (What You're Automating)

A letting agent's entire job follows this cycle, and each stage has compliance requirements your AI agent needs to track:

### Stage 1: Marketing & Viewings
- Advertise property on portals (Rightmove, Zoopla, OnTheMarket)
- Arrange and conduct viewings
- **Compliance**: EPC must exist before marketing begins

### Stage 2: Tenant Referencing & Checks (2-5 days)
- Credit checks (CCJs, bankruptcies, insolvency)
- Income verification (typically 2.5x annual rent)
- Previous landlord and employer references
- Right to Rent checks (mandatory for all occupants aged 18+)
- Identity verification
- **Documents collected**: Right to Rent docs, credit report, reference confirmations

### Stage 3: Pre-Tenancy Setup (Before keys)
- Finalise tenancy agreement
- Collect deposit (max 5 weeks' rent)
- Collect first month's rent
- Protect deposit in approved scheme (within 30 CALENDAR days)
- Serve Prescribed Information (within 30 CALENDAR days)
- Provide Gas Safety Certificate (BEFORE occupancy — not after)
- Provide EICR
- Provide EPC
- Provide Renters' Rights Act Information Sheet
- Provide Written Statement of Terms (new requirement from 1 May 2026)
- Create inventory with dated/timestamped photos
- **Documents required**: Signed tenancy agreement, deposit protection confirmation, prescribed information, CP12, EICR, EPC, information sheet, written statement, inventory

### Stage 4: During Tenancy (Ongoing management)
- Monthly rent collection and arrears tracking
- Maintenance request handling and contractor coordination
- Periodic inspections (every 6-12 months, quarterly for new tenancies)
- Tenant communication across multiple channels
- Compliance monitoring (gas safety annual renewal, EICR 5-year renewal)
- Right to Rent re-checks (before visa/permit expiry for time-limited right holders)
- **Ongoing documents**: Rent records, inspection reports, maintenance logs, correspondence

### Stage 5: End of Tenancy
- Serve proper notice (landlord must use Section 8 grounds only — Section 21 abolished)
- Final inspection / check-out
- Compare condition against inventory
- Process deposit return (or negotiate deductions)
- **Documents**: Check-out report, photographic evidence, deposit return confirmation

---

## COMPLIANCE RULES (Exact Specifications for Coding)

### 1. GAS SAFETY CERTIFICATE (CP12)

**When required**: Every property with any gas appliance (boiler, hob, fire, cooker, heater)

**Renewal**: Every 12 months. No grace period — even 1 day late is a breach.

**Early renewal rule**: Can renew from 2 months before expiry without losing the anniversary date. Example: Certificate expires 15 June 2026 → can renew from 15 April 2026, and next expiry remains 15 June 2027.

**Who issues**: Gas Safe registered engineer only.

**Provision to tenants**:
- New tenants: MUST be provided BEFORE occupancy (not after move-in)
- Existing tenants: Within 28 days of the check
- Provide to ALL named tenants

**Record retention**: Minimum 2 years

**Penalties**: Up to £6,000 per breach. Up to 6 months imprisonment. Unlimited fines in Magistrates' Court. Crown Court prosecution for serious cases.

**AI Agent logic**:
```
IF gas_safety_expiry - TODAY <= 60 days:
    ALERT: "Gas safety certificate for [property] expires on [date]. 
    Book renewal now to maintain anniversary date."
    ACTION: Contact registered Gas Safe engineer
    
IF gas_safety_expiry < TODAY:
    CRITICAL ALERT: "Gas safety certificate for [property] has EXPIRED. 
    Property is non-compliant. Penalty risk: up to £6,000."
    ACTION: Immediate booking required. Notify landlord urgently.
    
IF new_tenant AND NOT gas_safety_provided_before_movein:
    BLOCK: "Cannot hand over keys until CP12 provided to tenant."
```

---

### 2. EICR (Electrical Installation Condition Report)

**When required**: All private rental properties in England, Wales, Scotland, and Northern Ireland.

**Renewal**: Every 5 years from date of last inspection.

**Classification codes**:
- C1 (Danger present): IMMEDIATE action required. Electrician must isolate circuit before leaving.
- C2 (Potentially dangerous): Must be remediated within timeframe specified.
- C3 (Improvement recommended): Not legally mandatory but recommended.
- FI (Further investigation): Must be investigated without delay.

**Remedial work deadline**: 28 days maximum for C1/C2 issues (or shorter if specified in report).

**Notification**: Must provide written confirmation of remedial work to tenant AND local council within 28 days.

**Who issues**: Qualified electrician registered with NICEIC, ELECSA, BSI, or other recognised body. Must be competent to BS 7671:2018+A2:2022.

**Penalties**: Up to £30,000-£40,000 (local council financial penalty). Insurance invalidation. Property re-letting restrictions.

**AI Agent logic**:
```
IF eicr_expiry - TODAY <= 90 days:
    ALERT: "EICR for [property] expires on [date]. Book inspection."
    
IF eicr_result == "C1":
    CRITICAL: "DANGER PRESENT at [property]. Circuit must be isolated immediately."
    ACTION: Emergency electrician required. 28-day remedial deadline starts.
    TRACK: remedial_deadline = eicr_date + 28 days
    
IF eicr_result == "C2":
    HIGH: "Potentially dangerous issue at [property]."
    ACTION: Remedial work required within [specified timeframe].
    
IF remedial_deadline - TODAY <= 7 days AND NOT remedial_complete:
    ESCALATE: "Remedial work deadline in [X] days. Non-compliance penalty: £30,000+"
```

---

### 3. EPC (Energy Performance Certificate)

**Current minimum rating**: E (under MEES regulations)

**Future minimum rating**: C (from 1 October 2030)

**Validity**: 10 years from date of issue.

**Must be available**: Before marketing begins and provided at tenancy start.

**Non-compliance stats**: 52% of private rental properties currently below EPC C.

**Penalties**: Up to £30,000 per property for non-compliance with 2030 deadline.

**AI Agent logic**:
```
IF epc_rating < "E":
    BLOCK: "Property [address] has EPC rating [rating]. 
    Cannot legally let until minimum E achieved."
    
IF epc_rating < "C" AND epc_expiry > "2030-10-01":
    WARNING: "Property [address] rated [rating]. Must reach C by 1 Oct 2030.
    Estimated upgrade cost: [estimate]. Penalty risk: £30,000."
    
IF epc_expiry - TODAY <= 180 days:
    ALERT: "EPC for [property] expires on [date]. Commission new assessment."
```

---

### 4. DEPOSIT PROTECTION

**Maximum deposit**: 5 weeks' rent (under Tenant Fees Act 2019)

**Approved schemes**:
1. Deposit Protection Service (DPS) — Custodial only (free)
2. Tenancy Deposit Scheme (TDS) — Custodial (free) or Insured (£20-30/year)
3. MyDeposits — Custodial (free) or Insured (£20-30/year)

**Protection deadline**: Within 30 CALENDAR days of receiving deposit.

**Prescribed Information deadline**: Within 30 CALENDAR days of receiving deposit (same window).

**Prescribed Information must include**:
- Name, address, contact of scheme administrator
- Landlord's name, address, contact
- Tenant names and contacts
- Third parties who contributed
- How dispute resolution works
- Circumstances for retention
- Contact details for scheme

**Penalties for non-compliance**: Court MUST order 1-3x deposit amount. Even 1 day late triggers full penalties. Tenant can claim within 6 years of tenancy end. Blocks ability to serve possession notices.

**AI Agent logic**:
```
IF deposit_received AND NOT deposit_protected:
    deadline = deposit_received_date + 30 days
    IF TODAY > deadline:
        CRITICAL: "Deposit for [tenant] at [property] NOT PROTECTED. 
        Deadline was [date]. Landlord faces 1-3x deposit penalty (£[amount])."
    ELIF deadline - TODAY <= 7 days:
        URGENT: "Deposit protection deadline in [X] days. Protect NOW."
        
IF deposit_protected AND NOT prescribed_info_served:
    URGENT: "Deposit protected but Prescribed Information not served. 
    Must serve within 30 days of receipt. Blocks possession rights."
```

---

### 5. RIGHT TO RENT

**Who must be checked**: All adult occupants (18+) named on tenancy agreement.

**Document categories**:
- List A (unlimited right): British/Irish passport, UK birth certificate + driving licence → No repeat checks needed
- List B (time-limited): Visas, biometric residence permits, work permits → Repeat checks required before expiry

**Online checking**: Official UK Visas and Immigration online checker with share codes.

**Record retention**: Keep copies until 12 months after tenant moves out.

**Penalties**: Up to £10,000-£20,000 per illegal occupier. Up to 5 years imprisonment. Blocks possession notices.

**AI Agent logic**:
```
IF tenant.right_to_rent_type == "List_B":
    IF tenant.permission_expiry - TODAY <= 30 days:
        ALERT: "Right to Rent re-check due for [tenant]. 
        Permission expires [date]. Failure penalty: £10,000-£20,000."
        ACTION: Request updated documents from tenant.
        
IF new_tenant AND NOT right_to_rent_verified:
    BLOCK: "Cannot proceed with tenancy. Right to Rent not verified."
```

---

### 6. RENTERS' RIGHTS ACT 2025

**Key date**: 1 May 2026 — major provisions in force

**Section 21 abolished**: Cannot serve no-fault eviction notices after 30 April 2026. Must use Section 8 grounds.

**Written Statement of Terms**: Must be provided BEFORE tenancy starts (new tenancies from 1 May 2026).

**Information Sheet**: Must be provided to ALL tenants by 31 May 2026.

**Rent increases**: Maximum once per year. 2 months notice. Must use Form 4A. Tenant can challenge via First-Tier Tribunal.

**All tenancies become periodic**: Fixed terms abolished. Tenants can leave with 2 months notice at any time.

**Penalties**: Up to £7,000 per breach (first offence). Up to £40,000 for continuing breach (28+ days after penalty).

**AI Agent logic**:
```
IF tenancy_start >= "2026-05-01" AND NOT written_statement_provided:
    BLOCK: "Written Statement of Terms required before tenancy starts."
    
IF NOT info_sheet_provided AND TODAY > "2026-05-31":
    CRITICAL: "Renters' Rights Act Information Sheet not provided to [tenant]. 
    Penalty risk: £7,000."
    
IF rent_increase_proposed:
    IF last_rent_increase < 12 months ago:
        BLOCK: "Cannot increase rent. Last increase was [date]. 
        Minimum 12 months between increases."
    IF notice_period < 2 months:
        BLOCK: "Insufficient notice. Must give 2 months minimum."
```

---

### 7. SMOKE AND CARBON MONOXIDE ALARMS

**Smoke alarms**: At least one on every storey with living accommodation.

**CO alarms**: In any room with a fixed combustion appliance (boiler, oil burner, wood stove, gas fire — NOT gas cookers).

**Testing**: Landlord must test on day new tenancy starts.

**Penalties**: Up to £5,000 for non-compliance with remedial notice.

---

### 8. MAKING TAX DIGITAL (MTD)

**Start date**: 6 April 2026

**Applies to**: Landlords with gross rental income over £50,000/year (dropping to £30,000 from April 2027)

**Quarterly reporting**: Submit updates to HMRC every 3 months. Due 7th of month following quarter end.

**Grace period**: 12-month grace period for 2026/27 — no penalty points for late submissions in first year.

---

## RENT ARREARS ESCALATION (Standard Workflow)

```
Day 1-3:   Friendly SMS reminder
Day 5:     Phone call + formal late rent notice email
Day 7-10:  Written payment plan offer + formal notice
Day 14:    Letter Before Claim (pre-legal)
Day 21+:   County Court involvement (CCJ or possession)
```

The AI agent should handle Days 1-14 autonomously with appropriate escalation, only involving the human agent for legal proceedings.

---

## MAINTENANCE TRIAGE (Priority Classification)

```
P1 EMERGENCY (same day):
- No heating in winter
- Burst pipe / flooding
- No electricity
- Gas leak
- Security breach (broken door/window)
→ AI Action: Immediately contact emergency contractor. Notify landlord. Log as P1.

P2 URGENT (48-72 hours):
- Heating issues (partial)
- Persistent leak
- Appliance failure (oven, fridge)
- Hot water failure
→ AI Action: Schedule contractor within 48hrs. Notify tenant of timeline.

P3 ROUTINE (7-14 days):
- Minor plumbing
- Cosmetic issues
- Non-urgent repairs
→ AI Action: Add to maintenance queue. Schedule at next available slot.
```

---

## MVP FEATURE PRIORITY

Based on the compliance rules above, the MVP should focus on these features in order:

1. **Compliance Calendar** — Track all certificate expiry dates, serve automatic alerts at 90/60/30/7 days before expiry
2. **Tenant Onboarding Checklist** — Ensure all documents (CP12, EICR, EPC, deposit protection, prescribed info, written statement, info sheet) are provided before/at move-in
3. **Rent Arrears Automation** — Automated SMS/email at Day 1, 3, 5, 10, 14 with escalating tone
4. **Maintenance Triage** — AI classification of incoming maintenance requests into P1/P2/P3
5. **WhatsApp Integration** — Handle tenant communications 24/7
6. **Landlord Dashboard** — Property portfolio overview with compliance status at a glance
