# AI Letting Agent — MVP Specification
## What to Build First

---

## MVP SCOPE: Compliance Tracker + Tenant Communication Agent

Build ONE killer feature first, not everything. The MVP that gets a letting agent to say "I need this" is a **compliance tracker that alerts them before they get fined, combined with an AI agent that handles tenant messages 24/7.**

---

## TECH STACK (Based on Your Skills)

| Layer | Technology | Why |
|-------|-----------|-----|
| Frontend | React + Tailwind + Recharts | You already build this well (IBPAS proves it) |
| Backend | Python Flask or FastAPI | You know Flask; FastAPI adds async support |
| Database | Supabase (PostgreSQL) | Free tier, real-time, auth built in, scales |
| AI/LLM | Claude API (Anthropic) | Best reasoning for regulatory compliance |
| Agents | Google ADK or LangGraph | You already know Google ADK from IBPAS |
| Comms | WhatsApp Business API | Primary tenant communication channel |
| Email | SendGrid or n8n webhook | You already have n8n experience |
| Hosting | Vercel (frontend) + Railway/Render (backend) | You already deploy to Vercel |
| Auth | Supabase Auth or Clerk | Don't build auth from scratch this time |

---

## DATA MODEL

### Properties Table
```
properties:
  id: uuid (primary key)
  agency_id: uuid (foreign key → agencies)
  address_line_1: string
  address_line_2: string (nullable)
  city: string
  postcode: string
  property_type: enum [flat, house, hmo, studio]
  bedrooms: integer
  landlord_id: uuid (foreign key → landlords)
  current_tenant_id: uuid (nullable, foreign key → tenants)
  status: enum [vacant, occupied, under_offer, maintenance]
  
  # Compliance fields
  gas_safety_expiry: date (nullable — null if no gas)
  gas_safety_engineer: string (nullable)
  eicr_expiry: date
  eicr_last_result: enum [satisfactory, C1, C2, C3, FI]
  epc_rating: enum [A, B, C, D, E, F, G]
  epc_expiry: date
  smoke_alarms_tested: date
  co_alarms_tested: date
  has_gas_appliances: boolean
  has_combustion_appliances: boolean
  
  # Licensing
  hmo_license_required: boolean
  hmo_license_expiry: date (nullable)
  selective_license_required: boolean
  selective_license_expiry: date (nullable)
  
  created_at: timestamp
  updated_at: timestamp
```

### Tenants Table
```
tenants:
  id: uuid (primary key)
  property_id: uuid (foreign key → properties)
  first_name: string
  last_name: string
  email: string
  phone: string
  whatsapp_number: string (nullable)
  
  # Tenancy details
  tenancy_start_date: date
  tenancy_type: enum [periodic, legacy_fixed_term]
  monthly_rent: decimal
  
  # Deposit
  deposit_amount: decimal
  deposit_received_date: date
  deposit_protected: boolean
  deposit_scheme: enum [DPS, TDS, MyDeposits] (nullable)
  deposit_protection_date: date (nullable)
  prescribed_info_served: boolean
  prescribed_info_date: date (nullable)
  
  # Right to Rent
  right_to_rent_verified: boolean
  right_to_rent_type: enum [list_a_unlimited, list_b_time_limited]
  right_to_rent_expiry: date (nullable — null for List A)
  right_to_rent_check_date: date
  
  # Renters' Rights Act
  written_statement_provided: boolean
  info_sheet_provided: boolean
  
  # Documents provided
  gas_safety_provided: boolean
  eicr_provided: boolean
  epc_provided: boolean
  
  created_at: timestamp
  updated_at: timestamp
```

### Compliance Alerts Table
```
compliance_alerts:
  id: uuid (primary key)
  property_id: uuid (foreign key → properties)
  tenant_id: uuid (nullable, foreign key → tenants)
  alert_type: enum [gas_safety, eicr, epc, deposit, right_to_rent, 
                     rent_arrears, hmo_license, selective_license,
                     written_statement, info_sheet, smoke_alarms]
  severity: enum [critical, high, medium, low]
  title: string
  description: text
  due_date: date
  status: enum [pending, acknowledged, in_progress, resolved, overdue]
  penalty_risk: string (e.g., "Up to £6,000")
  auto_generated: boolean
  resolved_date: date (nullable)
  created_at: timestamp
```

### Rent Payments Table
```
rent_payments:
  id: uuid (primary key)
  tenant_id: uuid (foreign key → tenants)
  property_id: uuid (foreign key → properties)
  amount_due: decimal
  amount_paid: decimal
  due_date: date
  paid_date: date (nullable)
  status: enum [paid, partial, overdue, pending]
  days_overdue: integer (computed)
  arrears_stage: enum [none, friendly_reminder, formal_notice, 
                        payment_plan, letter_before_claim, legal]
  created_at: timestamp
```

### Messages Table
```
messages:
  id: uuid (primary key)
  tenant_id: uuid (foreign key → tenants)
  property_id: uuid (foreign key → properties)
  channel: enum [whatsapp, email, sms, portal]
  direction: enum [inbound, outbound]
  content: text
  ai_handled: boolean
  ai_classification: enum [maintenance_p1, maintenance_p2, maintenance_p3,
                            rent_query, lease_query, complaint, 
                            general_inquiry, emergency]
  escalated_to_human: boolean
  created_at: timestamp
```

---

## MVP FEATURES (Build in This Order)

### Feature 1: Compliance Dashboard (Week 1-2)

**What it does**: Shows all properties with traffic-light compliance status. Red = overdue/expired. Amber = due within 60 days. Green = compliant.

**Frontend**: React dashboard with property cards showing compliance indicators.

**Backend**: 
- CRON job runs daily, checks all expiry dates against today
- Generates compliance_alerts automatically
- API endpoints: GET /properties, GET /properties/:id/compliance, GET /alerts

**This alone is valuable.** A letting agent managing 100 properties currently tracks this in spreadsheets or their head. One missed gas safety = £6,000 fine.

### Feature 2: Automated Compliance Alerts (Week 2-3)

**What it does**: Sends email/SMS alerts to the letting agent when compliance deadlines approach.

**Alert schedule**:
- 90 days before: "Reminder: Gas safety for [property] due in 3 months"
- 60 days before: "Action needed: Gas safety renewal window opens. Book now to keep anniversary date."
- 30 days before: "URGENT: Gas safety expires in 30 days. Book immediately."
- 7 days before: "CRITICAL: Gas safety expires in 7 days. Non-compliance penalty: £6,000."
- On expiry: "EXPIRED: [Property] is now non-compliant. Immediate action required."

**Tech**: n8n webhook or SendGrid for emails. Twilio for SMS. Same pattern you used in IBPAS.

### Feature 3: Tenant Onboarding Checklist (Week 3-4)

**What it does**: When a new tenant is added, auto-generates a checklist of everything that must be done before keys are handed over. Tracks completion. Blocks handover if critical items are missing.

**Checklist items** (auto-generated per property):
- [ ] Right to Rent check completed
- [ ] Tenancy agreement signed
- [ ] Deposit received and protected in scheme
- [ ] Prescribed Information served
- [ ] Gas Safety Certificate provided to tenant (if gas appliances)
- [ ] EICR provided to tenant
- [ ] EPC provided to tenant
- [ ] Written Statement of Terms provided
- [ ] Renters' Rights Act Information Sheet provided
- [ ] Inventory completed with photos
- [ ] Smoke alarms tested
- [ ] CO alarms tested (if combustion appliances)

### Feature 4: AI Tenant Communication Agent (Week 4-6)

**What it does**: Receives WhatsApp/email messages from tenants. AI reads message, classifies it, and either responds automatically or escalates to human.

**AI classification logic** (using Claude API):

System prompt for the agent:
```
You are an AI assistant for a UK letting agency. You handle tenant 
communications. For each message, classify it and respond appropriately.

Classification categories:
- MAINTENANCE_P1: Emergency (no heating in winter, burst pipe, gas leak, 
  no electricity, security breach) → Respond with emergency procedure, 
  immediately escalate to agent
- MAINTENANCE_P2: Urgent (heating issues, persistent leak, appliance failure) 
  → Acknowledge, promise 48-hour response, log for agent
- MAINTENANCE_P3: Routine (minor repairs, cosmetic) → Acknowledge, add to 
  maintenance queue
- RENT_QUERY: Questions about rent, payment dates, amounts → Check records, 
  provide factual answer
- LEASE_QUERY: Questions about tenancy agreement, notice periods, rights 
  → Provide accurate information based on Renters' Rights Act 2025
- COMPLAINT: Neighbour issues, noise, building issues → Log and escalate
- GENERAL: Other queries → Respond helpfully, escalate if unsure

Rules:
- Always be professional and empathetic
- Never make promises about timelines without checking availability
- For P1 emergencies, always confirm you've escalated to the emergency line
- Never provide legal advice — direct to Citizens Advice or Shelter
- Log every interaction for audit purposes
```

**WhatsApp integration**: Use WhatsApp Business API (Meta Business Platform). You need a business phone number and Meta Business verification. Monthly cost: approximately $0.05-0.08 per conversation.

### Feature 5: Rent Arrears Automation (Week 6-7)

**What it does**: Monitors rent payments. When rent is late, triggers automated escalation:

- Day 1: Friendly SMS: "Hi [name], just a reminder that your rent of £[amount] was due yesterday. If already paid, please disregard."
- Day 3: Follow-up SMS + email: "We notice your rent for [property] is now 3 days overdue. Please arrange payment at your earliest convenience."
- Day 5: Formal email: "This is a formal notice that your rent of £[amount] is 5 days overdue. Please contact us to discuss."
- Day 10: Payment plan offer email: "Your rent is now 10 days overdue. We'd like to work with you to find a solution. Would a payment plan help?"
- Day 14: Letter Before Claim (generated as PDF, flagged for agent review before sending)
- Day 21+: Escalate to agent for legal proceedings decision

**Key**: Each message gets progressively more formal but stays empathetic. The AI agent should understand that most arrears are caused by genuine hardship, not bad faith.

---

## WHAT THE MVP LOOKS LIKE (Screens)

### Screen 1: Portfolio Overview Dashboard
- Grid/list of all properties
- Each property shows: address, tenant name, rent status, compliance traffic lights
- Filter by: compliance status, rent status, property type
- Quick stats: X properties compliant, Y alerts pending, Z rent overdue

### Screen 2: Property Detail
- Property information
- Current tenant details
- Compliance status for each requirement (gas, EICR, EPC, deposit, etc.)
- Upcoming deadlines
- Recent maintenance requests
- Rent payment history

### Screen 3: Alerts Centre
- All active alerts sorted by severity
- Critical (red), High (orange), Medium (yellow), Low (blue)
- One-click actions: "Book engineer", "Send reminder", "Mark resolved"
- Filter by type, severity, property

### Screen 4: Tenant Messages (AI Agent Hub)
- Inbox of all tenant messages across channels
- AI classification badge on each message
- AI-suggested response (agent can approve/edit/reject)
- Message history per tenant
- Escalation log

### Screen 5: Onboarding Workflow
- Step-by-step new tenant onboarding
- Checklist with completion tracking
- Document upload for each requirement
- "Ready for keys" indicator

---

## ENVIRONMENT VARIABLES (Don't Hardcode This Time)

```env
# Database
SUPABASE_URL=
SUPABASE_ANON_KEY=
SUPABASE_SERVICE_KEY=

# AI
ANTHROPIC_API_KEY=
GOOGLE_AI_API_KEY=

# Communications
WHATSAPP_BUSINESS_API_TOKEN=
WHATSAPP_PHONE_NUMBER_ID=
SENDGRID_API_KEY=
TWILIO_ACCOUNT_SID=
TWILIO_AUTH_TOKEN=
TWILIO_PHONE_NUMBER=

# N8N (if using for webhooks)
N8N_WEBHOOK_URL=

# App
APP_SECRET_KEY=
FLASK_ENV=development
```

---

## DEVELOPMENT TIMELINE

| Week | What to Build | Deliverable |
|------|--------------|-------------|
| 1 | Database setup + Property CRUD + basic dashboard | Properties display with compliance fields |
| 2 | Compliance engine (daily check + alert generation) | Traffic light compliance dashboard |
| 3 | Email/SMS alert system + tenant onboarding checklist | Automated alerts firing |
| 4 | AI tenant message classification (Claude API) | Messages classified and auto-responded |
| 5 | WhatsApp Business API integration | Tenant messages flowing in from WhatsApp |
| 6 | Rent tracking + arrears automation | Automated arrears escalation |
| 7 | Polish, testing, demo preparation | Working demo for letting agents |
| 8 | Fix bugs, add landlord view, prepare pitch | MVP ready for pilot |

---

## DEMO SCRIPT (For Letting Agents)

"Let me show you something. I've added your 50 properties to the system. See these red alerts? That's 3 gas safety certificates expiring in the next 30 days. This one expired 2 days ago — that's a £6,000 fine waiting to happen. The system would have caught it 90 days ago and auto-emailed you.

Now watch this — a tenant just WhatsApp'd about a broken boiler. The AI reads it, classifies it as P1 emergency because it's winter and heating is down, and it's already messaged your emergency gas engineer with the property details. You didn't have to do anything.

And here — rent's 3 days late from this tenant. The system already sent a friendly reminder. If she doesn't pay by day 5, it sends a formal notice. You only get involved if it hits day 14.

How much time would this save you per week?"
