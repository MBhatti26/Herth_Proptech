"""
Herth — Database Models
SQLite + SQLAlchemy for MVP, migrate to Supabase PostgreSQL later.
Covers: Properties, Tenants, Compliance Alerts, Rent Payments, Messages
"""

import os
import uuid
import datetime
from sqlalchemy import (
    create_engine, Column, String, Integer, Float, Boolean,
    Date, DateTime, Enum, Text, ForeignKey, event
)
from sqlalchemy.orm import declarative_base, relationship, sessionmaker
from contextlib import contextmanager

# Database setup
DB_URL = os.environ.get("DATABASE_URL", "sqlite:///herth.db")
engine = create_engine(DB_URL, echo=False)
SessionLocal = sessionmaker(bind=engine)
Base = declarative_base()


def gen_uuid():
    return str(uuid.uuid4())


# ============================================================
# AGENCIES
# ============================================================
class Agency(Base):
    __tablename__ = "agencies"

    id = Column(String, primary_key=True, default=gen_uuid)
    name = Column(String, nullable=False)
    contact_email = Column(String)
    contact_phone = Column(String)
    address = Column(String)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)

    properties = relationship("Property", back_populates="agency")


# ============================================================
# PROPERTIES
# ============================================================
class Property(Base):
    __tablename__ = "properties"

    id = Column(String, primary_key=True, default=gen_uuid)
    agency_id = Column(String, ForeignKey("agencies.id"), nullable=True)
    address_line_1 = Column(String, nullable=False)
    address_line_2 = Column(String, nullable=True)
    city = Column(String, default="London")
    postcode = Column(String, nullable=False)
    property_type = Column(String, default="flat")  # flat, house, hmo, studio
    bedrooms = Column(Integer, default=1)
    landlord_name = Column(String, nullable=True)
    landlord_email = Column(String, nullable=True)
    landlord_phone = Column(String, nullable=True)
    status = Column(String, default="occupied")  # vacant, occupied, under_offer, maintenance

    # Gas Safety
    has_gas_appliances = Column(Boolean, default=True)
    gas_safety_expiry = Column(Date, nullable=True)
    gas_safety_engineer = Column(String, nullable=True)
    gas_safety_cert_number = Column(String, nullable=True)

    # EICR
    eicr_expiry = Column(Date, nullable=True)
    eicr_last_result = Column(String, nullable=True)  # satisfactory, C1, C2, C3, FI
    eicr_remedial_deadline = Column(Date, nullable=True)
    eicr_remedial_complete = Column(Boolean, default=False)

    # EPC
    epc_rating = Column(String, nullable=True)  # A-G
    epc_expiry = Column(Date, nullable=True)

    # Alarms
    smoke_alarms_tested = Column(Date, nullable=True)
    has_combustion_appliances = Column(Boolean, default=False)
    co_alarms_tested = Column(Date, nullable=True)

    # Licensing
    hmo_license_required = Column(Boolean, default=False)
    hmo_license_expiry = Column(Date, nullable=True)
    selective_license_required = Column(Boolean, default=False)
    selective_license_expiry = Column(Date, nullable=True)

    created_at = Column(DateTime, default=datetime.datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.datetime.utcnow, onupdate=datetime.datetime.utcnow)

    # Relationships
    agency = relationship("Agency", back_populates="properties")
    tenants = relationship("Tenant", back_populates="property")
    alerts = relationship("ComplianceAlert", back_populates="property")
    rent_payments = relationship("RentPayment", back_populates="property")
    messages = relationship("Message", back_populates="property")


# ============================================================
# TENANTS
# ============================================================
class Tenant(Base):
    __tablename__ = "tenants"

    id = Column(String, primary_key=True, default=gen_uuid)
    property_id = Column(String, ForeignKey("properties.id"), nullable=False)
    first_name = Column(String, nullable=False)
    last_name = Column(String, nullable=False)
    email = Column(String, nullable=True)
    phone = Column(String, nullable=True)
    whatsapp_number = Column(String, nullable=True)

    # Tenancy details
    tenancy_start_date = Column(Date, nullable=False)
    tenancy_type = Column(String, default="periodic")  # periodic, legacy_fixed_term
    monthly_rent = Column(Float, nullable=False)

    # Deposit
    deposit_amount = Column(Float, nullable=True)
    deposit_received_date = Column(Date, nullable=True)
    deposit_protected = Column(Boolean, default=False)
    deposit_scheme = Column(String, nullable=True)  # DPS, TDS, MyDeposits
    deposit_protection_date = Column(Date, nullable=True)
    prescribed_info_served = Column(Boolean, default=False)
    prescribed_info_date = Column(Date, nullable=True)

    # Right to Rent
    right_to_rent_verified = Column(Boolean, default=False)
    right_to_rent_type = Column(String, nullable=True)  # list_a_unlimited, list_b_time_limited
    right_to_rent_expiry = Column(Date, nullable=True)
    right_to_rent_check_date = Column(Date, nullable=True)

    # Renters' Rights Act
    written_statement_provided = Column(Boolean, default=False)
    info_sheet_provided = Column(Boolean, default=False)

    # Documents provided to tenant
    gas_safety_provided = Column(Boolean, default=False)
    eicr_provided = Column(Boolean, default=False)
    epc_provided = Column(Boolean, default=False)

    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.datetime.utcnow, onupdate=datetime.datetime.utcnow)

    # Relationships
    property = relationship("Property", back_populates="tenants")
    alerts = relationship("ComplianceAlert", back_populates="tenant")
    rent_payments = relationship("RentPayment", back_populates="tenant")
    messages = relationship("Message", back_populates="tenant")


# ============================================================
# COMPLIANCE ALERTS
# ============================================================
class ComplianceAlert(Base):
    __tablename__ = "compliance_alerts"

    id = Column(String, primary_key=True, default=gen_uuid)
    property_id = Column(String, ForeignKey("properties.id"), nullable=False)
    tenant_id = Column(String, ForeignKey("tenants.id"), nullable=True)
    alert_type = Column(String, nullable=False)
    # gas_safety, eicr, epc, deposit, right_to_rent, rent_arrears,
    # hmo_license, selective_license, written_statement, info_sheet,
    # smoke_alarms, co_alarms, eicr_remedial
    severity = Column(String, nullable=False)  # critical, high, medium, low
    title = Column(String, nullable=False)
    description = Column(Text, nullable=True)
    due_date = Column(Date, nullable=True)
    status = Column(String, default="pending")  # pending, acknowledged, in_progress, resolved, overdue
    penalty_risk = Column(String, nullable=True)
    auto_generated = Column(Boolean, default=True)
    resolved_date = Column(Date, nullable=True)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)

    # Relationships
    property = relationship("Property", back_populates="alerts")
    tenant = relationship("Tenant", back_populates="alerts")


# ============================================================
# RENT PAYMENTS
# ============================================================
class RentPayment(Base):
    __tablename__ = "rent_payments"

    id = Column(String, primary_key=True, default=gen_uuid)
    tenant_id = Column(String, ForeignKey("tenants.id"), nullable=False)
    property_id = Column(String, ForeignKey("properties.id"), nullable=False)
    amount_due = Column(Float, nullable=False)
    amount_paid = Column(Float, default=0.0)
    due_date = Column(Date, nullable=False)
    paid_date = Column(Date, nullable=True)
    status = Column(String, default="pending")  # paid, partial, overdue, pending
    days_overdue = Column(Integer, default=0)
    arrears_stage = Column(String, default="none")
    # none, friendly_reminder, formal_notice, payment_plan, letter_before_claim, legal
    created_at = Column(DateTime, default=datetime.datetime.utcnow)

    # Relationships
    tenant = relationship("Tenant", back_populates="rent_payments")
    property = relationship("Property", back_populates="rent_payments")


# ============================================================
# MESSAGES
# ============================================================
class Message(Base):
    __tablename__ = "messages"

    id = Column(String, primary_key=True, default=gen_uuid)
    tenant_id = Column(String, ForeignKey("tenants.id"), nullable=True)
    property_id = Column(String, ForeignKey("properties.id"), nullable=True)
    channel = Column(String, default="whatsapp")  # whatsapp, email, sms, portal
    direction = Column(String, nullable=False)  # inbound, outbound
    content = Column(Text, nullable=False)
    ai_handled = Column(Boolean, default=False)
    ai_classification = Column(String, nullable=True)
    # maintenance_p1, maintenance_p2, maintenance_p3, rent_query,
    # lease_query, complaint, general_inquiry, emergency
    escalated_to_human = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)

    # Relationships
    tenant = relationship("Tenant", back_populates="messages")
    property = relationship("Property", back_populates="messages")


# ============================================================
# DATABASE HELPERS
# ============================================================
def init_db():
    """Create all tables."""
    Base.metadata.create_all(engine)


@contextmanager
def get_db():
    """Get a database session."""
    db = SessionLocal()
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def seed_demo_data():
    """Seed the database with demo properties for testing."""
    with get_db() as db:
        # Check if data exists
        if db.query(Property).count() > 0:
            return

        # Create demo agency
        agency = Agency(
            id=gen_uuid(),
            name="Croydon Lettings Ltd",
            contact_email="info@croydonlettings.co.uk",
            contact_phone="020 8686 1234",
            address="45 High Street, Croydon CR0 1QD"
        )
        db.add(agency)

        today = datetime.date.today()

        # Demo properties with varying compliance states
        demo_properties = [
            {
                "address_line_1": "12 Maple Road",
                "city": "Croydon", "postcode": "CR0 1AB",
                "property_type": "flat", "bedrooms": 2,
                "landlord_name": "James Wilson", "landlord_email": "j.wilson@email.com",
                "has_gas_appliances": True,
                "gas_safety_expiry": today + datetime.timedelta(days=15),  # Expiring soon!
                "eicr_expiry": today + datetime.timedelta(days=400),
                "eicr_last_result": "satisfactory",
                "epc_rating": "D", "epc_expiry": today + datetime.timedelta(days=1200),
                "smoke_alarms_tested": today - datetime.timedelta(days=60),
            },
            {
                "address_line_1": "45 Oak Avenue",
                "city": "Croydon", "postcode": "CR0 2CD",
                "property_type": "house", "bedrooms": 3,
                "landlord_name": "Sarah Chen", "landlord_email": "s.chen@email.com",
                "has_gas_appliances": True,
                "gas_safety_expiry": today - datetime.timedelta(days=5),  # EXPIRED!
                "eicr_expiry": today + datetime.timedelta(days=45),  # Expiring soon
                "eicr_last_result": "C2",
                "eicr_remedial_deadline": today + datetime.timedelta(days=10),
                "epc_rating": "E", "epc_expiry": today + datetime.timedelta(days=800),
                "smoke_alarms_tested": today - datetime.timedelta(days=200),
                "has_combustion_appliances": True,
                "co_alarms_tested": today - datetime.timedelta(days=200),
            },
            {
                "address_line_1": "8 Birch Lane, Flat 3",
                "city": "Croydon", "postcode": "CR0 3EF",
                "property_type": "flat", "bedrooms": 1,
                "landlord_name": "David Patel", "landlord_email": "d.patel@email.com",
                "has_gas_appliances": False,  # Electric only
                "eicr_expiry": today + datetime.timedelta(days=900),
                "eicr_last_result": "satisfactory",
                "epc_rating": "C", "epc_expiry": today + datetime.timedelta(days=2000),
                "smoke_alarms_tested": today - datetime.timedelta(days=30),
            },
            {
                "address_line_1": "22 Cedar Close",
                "city": "Croydon", "postcode": "CR0 4GH",
                "property_type": "house", "bedrooms": 4,
                "landlord_name": "Emily Rogers", "landlord_email": "e.rogers@email.com",
                "has_gas_appliances": True,
                "gas_safety_expiry": today + datetime.timedelta(days=200),
                "eicr_expiry": today + datetime.timedelta(days=1500),
                "eicr_last_result": "satisfactory",
                "epc_rating": "F", "epc_expiry": today + datetime.timedelta(days=600),  # Below E!
                "smoke_alarms_tested": today - datetime.timedelta(days=90),
                "hmo_license_required": True,
                "hmo_license_expiry": today + datetime.timedelta(days=25),  # Expiring soon
            },
            {
                "address_line_1": "101 London Road",
                "city": "Croydon", "postcode": "CR0 5IJ",
                "property_type": "flat", "bedrooms": 2,
                "landlord_name": "Mark Thompson", "landlord_email": "m.thompson@email.com",
                "has_gas_appliances": True,
                "gas_safety_expiry": today + datetime.timedelta(days=300),
                "eicr_expiry": today + datetime.timedelta(days=1800),
                "eicr_last_result": "satisfactory",
                "epc_rating": "B", "epc_expiry": today + datetime.timedelta(days=3000),
                "smoke_alarms_tested": today - datetime.timedelta(days=10),
            },
        ]

        properties = []
        for p_data in demo_properties:
            prop = Property(id=gen_uuid(), agency_id=agency.id, **p_data)
            db.add(prop)
            properties.append(prop)

        # Demo tenants
        demo_tenants = [
            {
                "property": properties[0],
                "first_name": "Ahmed", "last_name": "Hassan",
                "email": "a.hassan@email.com", "phone": "07700900001",
                "tenancy_start_date": today - datetime.timedelta(days=180),
                "monthly_rent": 1200.0,
                "deposit_amount": 1384.0, "deposit_received_date": today - datetime.timedelta(days=180),
                "deposit_protected": True, "deposit_scheme": "DPS",
                "deposit_protection_date": today - datetime.timedelta(days=175),
                "prescribed_info_served": True,
                "right_to_rent_verified": True, "right_to_rent_type": "list_a_unlimited",
                "right_to_rent_check_date": today - datetime.timedelta(days=180),
                "written_statement_provided": False,  # Not yet — needs serving
                "info_sheet_provided": False,
                "gas_safety_provided": True, "eicr_provided": True, "epc_provided": True,
            },
            {
                "property": properties[1],
                "first_name": "Lisa", "last_name": "Nguyen",
                "email": "l.nguyen@email.com", "phone": "07700900002",
                "tenancy_start_date": today - datetime.timedelta(days=365),
                "monthly_rent": 1500.0,
                "deposit_amount": 1730.0, "deposit_received_date": today - datetime.timedelta(days=365),
                "deposit_protected": True, "deposit_scheme": "TDS",
                "deposit_protection_date": today - datetime.timedelta(days=360),
                "prescribed_info_served": True,
                "right_to_rent_verified": True, "right_to_rent_type": "list_b_time_limited",
                "right_to_rent_expiry": today + datetime.timedelta(days=40),  # Visa expiring!
                "right_to_rent_check_date": today - datetime.timedelta(days=365),
                "written_statement_provided": False,
                "info_sheet_provided": False,
                "gas_safety_provided": True, "eicr_provided": True, "epc_provided": True,
            },
            {
                "property": properties[2],
                "first_name": "Tom", "last_name": "Bradley",
                "email": "t.bradley@email.com", "phone": "07700900003",
                "tenancy_start_date": today - datetime.timedelta(days=90),
                "monthly_rent": 950.0,
                "deposit_amount": 1096.0, "deposit_received_date": today - datetime.timedelta(days=90),
                "deposit_protected": True, "deposit_scheme": "MyDeposits",
                "deposit_protection_date": today - datetime.timedelta(days=85),
                "prescribed_info_served": True,
                "right_to_rent_verified": True, "right_to_rent_type": "list_a_unlimited",
                "right_to_rent_check_date": today - datetime.timedelta(days=90),
                "written_statement_provided": True,
                "info_sheet_provided": True,
                "gas_safety_provided": True, "eicr_provided": True, "epc_provided": True,
            },
            {
                "property": properties[3],
                "first_name": "Priya", "last_name": "Sharma",
                "email": "p.sharma@email.com", "phone": "07700900004",
                "tenancy_start_date": today - datetime.timedelta(days=500),
                "monthly_rent": 1800.0,
                "deposit_amount": 2076.0, "deposit_received_date": today - datetime.timedelta(days=500),
                "deposit_protected": False,  # NOT PROTECTED!
                "right_to_rent_verified": True, "right_to_rent_type": "list_a_unlimited",
                "right_to_rent_check_date": today - datetime.timedelta(days=500),
                "written_statement_provided": False,
                "info_sheet_provided": False,
                "gas_safety_provided": True, "eicr_provided": True, "epc_provided": True,
            },
        ]

        for t_data in demo_tenants:
            prop = t_data.pop("property")
            tenant = Tenant(id=gen_uuid(), property_id=prop.id, **t_data)
            db.add(tenant)

        db.commit()
        print(f"✅ Seeded {len(demo_properties)} properties and {len(demo_tenants)} tenants")


if __name__ == "__main__":
    init_db()
    seed_demo_data()
    print("Database initialized.")
