import os
import sys
import hashlib
import json
from datetime import datetime

# Add backend directory to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy.orm import Session
from database.connection import SessionLocal, Base, engine
from database.models import (
    Employee,
    EmployeeDevice,
    Policy,
    PolicyRule,
    KnowledgeItem,
    SLAPolicy,
    UserAccount,
    AgentRegistry,
    KnowledgeSource,
    Ticket
)

def hash_password(password: str) -> str:
    return hashlib.sha256(password.encode('utf-8')).hexdigest()

def seed_db(force: bool = False):
    if force:
        Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    db: Session = SessionLocal()
    try:
        print("Checking database seeding state...")
        
        # 1. Seed Knowledge Sources
        if force or db.query(KnowledgeSource).first() is None:
            print("Seeding Knowledge Sources...")
            sources = [
                KnowledgeSource(source_id="wiki", name="Internal Engineering Wiki", source_type="wiki", authority="policy"),
                KnowledgeSource(source_id="slack", name="#it-support Slack Channel", source_type="slack", authority="recent_signal"),
                KnowledgeSource(source_id="crm", name="Enterprise CRM System", source_type="crm", authority="operational"),
                KnowledgeSource(source_id="tickets", name="Resolved Ticket History", source_type="tickets", authority="historical"),
                KnowledgeSource(source_id="docs", name="Corporate Policy Documents", source_type="docs", authority="policy"),
                KnowledgeSource(source_id="employee_dir", name="Workday Employee Directory", source_type="employee_dir", authority="authoritative"),
                KnowledgeSource(source_id="device_inv", name="Jamf/Intune Device Inventory", source_type="device_inventory", authority="authoritative"),
            ]
            for s in sources:
                if not db.query(KnowledgeSource).filter(KnowledgeSource.source_id == s.source_id).first():
                    db.add(s)

        # 2. Seed Agent Registry
        if force or db.query(AgentRegistry).first() is None:
            print("Seeding Agent Registry...")
            agents = [
                AgentRegistry(
                    agent_id="orchestrator",
                    name="Orchestrator Agent",
                    description="Main operational mesh orchestrator for intent understanding and workflow delegation.",
                    domain="Orchestration",
                    capabilities_json=json.dumps(["intent_understanding", "task_decomposition", "workflow_routing", "delegation"]),
                    supported_request_types_json=json.dumps(["ALL"]),
                    priority=100
                ),
                AgentRegistry(
                    agent_id="knowledge_agent",
                    name="Universal Company Knowledge Agent",
                    description="Retrieves, ranks, and reconciles context across wiki, docs, Slack, CRM, and tickets with provenance.",
                    domain="Knowledge",
                    capabilities_json=json.dumps(["multi_source_retrieval", "provenance_tracking", "evidence_reconciliation", "conflict_detection"]),
                    supported_request_types_json=json.dumps(["KNOWLEDGE_QUERY", "ALL"]),
                    priority=90
                ),
                AgentRegistry(
                    agent_id="support_agent",
                    name="IT & Device Support Agent",
                    description="Handles hardware failures, VPN connectivity, device provisioning, and laptop replacements.",
                    domain="IT Operations",
                    capabilities_json=json.dumps(["hardware", "laptop", "vpn", "device", "screen", "wifi", "network", "replacement"]),
                    supported_request_types_json=json.dumps(["INCIDENT", "DEVICE_SUPPORT", "VPN_SUPPORT"]),
                    priority=80
                ),
                AgentRegistry(
                    agent_id="access_agent",
                    name="Identity & Access Management Agent",
                    description="Evaluates role-based permissions, CRM account access, production privileges, and entitlement checks.",
                    domain="Security & Identity",
                    capabilities_json=json.dumps(["access", "permission", "crm_access", "production_access", "entitlement", "role", "authorization"]),
                    supported_request_types_json=json.dumps(["ACCESS_REQUEST", "CRM_REQUEST"]),
                    priority=85
                ),
                AgentRegistry(
                    agent_id="finance_agent",
                    name="Finance & Expense Agent",
                    description="Processes travel reimbursements, expense claims, budget thresholds, and financial inquiries.",
                    domain="Finance",
                    capabilities_json=json.dumps(["reimbursement", "expense", "travel", "budget", "invoice", "receipt", "claim"]),
                    supported_request_types_json=json.dumps(["EXPENSE_REQUEST"]),
                    priority=75
                ),
                AgentRegistry(
                    agent_id="deployment_agent",
                    name="DevOps & Change Management Agent",
                    description="Manages customer portal releases, production deployments, maintenance windows, and change governance.",
                    domain="DevOps",
                    capabilities_json=json.dumps(["deploy", "deployment", "release", "production", "maintenance", "change"]),
                    supported_request_types_json=json.dumps(["DEPLOYMENT_REQUEST"]),
                    priority=75
                ),
                AgentRegistry(
                    agent_id="approval_agent",
                    name="Governance & Approval Agent",
                    description="Manages stateful authorization workflows, manager sign-offs, and approval dependencies.",
                    domain="Governance",
                    capabilities_json=json.dumps(["approval", "authorize", "manager_signoff", "governance"]),
                    supported_request_types_json=json.dumps(["APPROVAL_REQUEST"]),
                    priority=70
                ),
                AgentRegistry(
                    agent_id="ticketing_agent",
                    name="Enterprise Ticketing Agent",
                    description="Manages ticket lifecycles, duplicate ticket searches, SLA mapping, and assignment queues.",
                    domain="Service Operations",
                    capabilities_json=json.dumps(["ticket_creation", "duplicate_detection", "sla_assignment", "queue_routing"]),
                    supported_request_types_json=json.dumps(["SERVICE_REQUEST", "INCIDENT"]),
                    priority=65
                ),
            ]
            for a in agents:
                if not db.query(AgentRegistry).filter(AgentRegistry.agent_id == a.agent_id).first():
                    db.add(a)

        # 3. Seed Employees & User Accounts
        if force or db.query(Employee).first() is None:
            print("Seeding Employees and Accounts...")
            # Bob Jones (Manager)
            bob = Employee(
                employee_id="EMP002",
                name="Bob Jones",
                email="bob.jones@actionmesh.com",
                department="Engineering",
                role="VP of Engineering",
                manager_id=None,
                active=True
            )
            db.add(bob)
            db.flush()

            # Alice Smith (Engineer)
            alice = Employee(
                employee_id="EMP001",
                name="Alice Smith",
                email="alice.smith@actionmesh.com",
                department="Engineering",
                role="Senior Software Engineer",
                manager_id="EMP002",
                active=True
            )
            db.add(alice)

            # Carol Danvers (Sales)
            carol = Employee(
                employee_id="EMP003",
                name="Carol Danvers",
                email="carol.danvers@actionmesh.com",
                department="Sales",
                role="Enterprise Account Executive",
                manager_id="EMP002",
                active=True
            )
            db.add(carol)

            # Dave Miller (Finance)
            dave = Employee(
                employee_id="EMP004",
                name="Dave Miller",
                email="dave.miller@actionmesh.com",
                department="Finance",
                role="Finance Manager",
                manager_id=None,
                active=True
            )
            db.add(dave)

            # Eve Adams (DevOps)
            eve = Employee(
                employee_id="EMP005",
                name="Eve Adams",
                email="eve.adams@actionmesh.com",
                department="Engineering",
                role="DevOps Lead",
                manager_id="EMP002",
                active=True
            )
            db.add(eve)
            db.flush()

            # Create User Accounts
            accounts = [
                UserAccount(username="admin", password_hash=hash_password("admin123"), role="admin", employee_id=None),
                UserAccount(username="employee", password_hash=hash_password("employee123"), role="employee", employee_id="EMP001"),
                UserAccount(username="alice", password_hash=hash_password("alice123"), role="employee", employee_id="EMP001"),
                UserAccount(username="bob", password_hash=hash_password("bob123"), role="admin", employee_id="EMP002"),
                UserAccount(username="carol", password_hash=hash_password("carol123"), role="employee", employee_id="EMP003"),
                UserAccount(username="dave", password_hash=hash_password("dave123"), role="employee", employee_id="EMP004"),
                UserAccount(username="eve", password_hash=hash_password("eve123"), role="employee", employee_id="EMP005"),
            ]
            for acc in accounts:
                if not db.query(UserAccount).filter(UserAccount.username == acc.username).first():
                    db.add(acc)

            # Devices
            alice_device = EmployeeDevice(
                employee_id=alice.id,
                device_type="Laptop",
                model="MacBook Pro M3 Max",
                serial_number="SN-MBP-99201",
                status="Active",
                warranty_status="Expired"
            )
            carol_device = EmployeeDevice(
                employee_id=carol.id,
                device_type="Laptop",
                model="Dell XPS 15",
                serial_number="SN-XPS-44102",
                status="Active",
                warranty_status="Valid"
            )
            db.add(alice_device)
            db.add(carol_device)

        # 4. Seed SLA Policies
        if force or db.query(SLAPolicy).first() is None:
            print("Seeding SLA Policies...")
            slas = [
                SLAPolicy(name="Critical Severity SLA", priority="Critical", first_response_minutes=15, resolution_minutes=120, escalation_enabled=True, active=True),
                SLAPolicy(name="High Priority Support SLA", priority="High", first_response_minutes=60, resolution_minutes=240, escalation_enabled=True, active=True),
                SLAPolicy(name="Medium Priority SLA", priority="Medium", first_response_minutes=120, resolution_minutes=480, escalation_enabled=True, active=True),
                SLAPolicy(name="Low Priority SLA", priority="Low", first_response_minutes=240, resolution_minutes=1440, escalation_enabled=True, active=True),
            ]
            for s in slas:
                if not db.query(SLAPolicy).filter(SLAPolicy.priority == s.priority).first():
                    db.add(s)

        # 5. Seed Policies & Rules
        if force or db.query(Policy).first() is None:
            print("Seeding Governance Policies...")
            # Hardware Replacement Policy
            pol_hw = Policy(
                policy_key="POL-HW-REPLACE",
                title="Hardware & Laptop Replacement Policy",
                category="IT Support",
                content="Employees are eligible for a replacement laptop if their current primary device fails, is out of warranty, or has irreparable hardware defects. IT Support creates a high-priority ticket.",
                active=True
            )
            db.add(pol_hw)
            db.flush()
            db.add(PolicyRule(
                policy_id=pol_hw.id,
                rule_key="warranty_expired_hardware_failure",
                operator="==",
                threshold_value=1.0,
                unit="bool",
                action="create_ticket",
                description="If laptop has failed and warranty is expired, create IT replacement ticket automatically."
            ))

            # CRM Account Access Policy
            pol_crm = Policy(
                policy_key="POL-CRM-ACCESS",
                title="CRM Customer Record Access & Security Policy",
                category="Access Control",
                content="Sales team members are permitted read access to assigned CRM accounts. Access to tier-1 enterprise CRM records or account modification requires Manager Approval before granting privileges.",
                active=True
            )
            db.add(pol_crm)
            db.flush()
            db.add(PolicyRule(
                policy_id=pol_crm.id,
                rule_key="sensitive_crm_account_request",
                operator="==",
                threshold_value=1.0,
                unit="bool",
                action="request_approval",
                description="If requested CRM account is classified sensitive or tier-1, require manager approval before access grant."
            ))

            # Production Release Deployment Safety Policy
            pol_deploy = Policy(
                policy_key="POL-DEV-DEPLOY",
                title="Production Deployment Governance Policy",
                category="DevOps Governance",
                content="Deployments to production environments require lead approval, clean CI test status, and an emergency rollback plan. Unauthorized direct deployments are blocked.",
                active=True
            )
            db.add(pol_deploy)
            db.flush()
            db.add(PolicyRule(
                policy_id=pol_deploy.id,
                rule_key="prod_deployment_approval",
                operator="==",
                threshold_value=1.0,
                unit="bool",
                action="request_approval",
                description="Production customer portal deployments mandate lead approval."
            ))

            # Travel Expense Policy
            pol_expense = Policy(
                policy_key="POL-FIN-EXPENSE",
                title="Corporate Travel & Expense Reimbursement Policy",
                category="Finance",
                content="Reimbursements under $500 with attached receipt are auto-processed within 3 business days. Claims exceeding $500 require Finance Manager approval.",
                active=True
            )
            db.add(pol_expense)
            db.flush()
            db.add(PolicyRule(
                policy_id=pol_expense.id,
                rule_key="high_value_expense_approval",
                operator=">",
                threshold_value=500.0,
                unit="USD",
                action="request_approval",
                description="Expenses over $500 mandate Finance Manager approval."
            ))

        # 6. Seed Knowledge Items across multiple sources
        if force or db.query(KnowledgeItem).first() is None:
            print("Seeding Enterprise Knowledge Base Items...")
            items = [
                KnowledgeItem(
                    source_type="wiki",
                    source_name="Internal Engineering Wiki",
                    external_id="WIKI-VPN-001",
                    title="VPN & Remote Access Troubleshooting Guide",
                    content="Following the security update, Pulse Secure VPN clients may fail to handshake if the device certificate is outdated. Troubleshooting steps: 1) Verify client is v9.2+, 2) Re-authenticate via SSO, 3) If issues persist after reinstalling, an IT certificate refresh ticket must be created.",
                    category="Troubleshooting",
                    authority="policy",
                    provenance_json=json.dumps({"author": "IT Ops", "updated_at": "2026-08-20", "doc_id": "WIKI-VPN-001"}),
                    active=True
                ),
                KnowledgeItem(
                    source_type="slack",
                    source_name="#it-support Slack Channel",
                    external_id="SLACK-MSG-9921",
                    title="Slack Signal: Recent Security Update & VPN Status",
                    content="[Ops Notice 2026-08-24]: Global VPN gateways are healthy. However, employees on MacBook Pro M3 models updated yesterday require an individual certificate refresh via IT ticket.",
                    category="Operational Signal",
                    authority="recent_signal",
                    provenance_json=json.dumps({"channel": "#it-support", "sender": "@devops_bot", "timestamp": "2026-08-24T14:30:00Z"}),
                    active=True
                ),
                KnowledgeItem(
                    source_type="tickets",
                    source_name="Resolved Ticket History",
                    external_id="TKT-10029",
                    title="Resolved Incident: Post-update VPN handshake timeout",
                    content="Ticket TKT-10029: Employee experienced VPN failure after macOS security patch despite reinstalling client. Resolution: IT Helpdesk performed remote certificate renewal.",
                    category="Resolved Incidents",
                    authority="historical",
                    provenance_json=json.dumps({"ticket_number": "TKT-10029", "resolved_by": "Support Tier 2", "date": "2026-08-22"}),
                    active=True
                ),
                KnowledgeItem(
                    source_type="crm",
                    source_name="Enterprise CRM Records",
                    external_id="CRM-ACC-ACME",
                    title="Acme Corp Customer Account Security Profile",
                    content="Acme Corp is a Tier-1 Enterprise Strategic Account. Access to Acme customer records is restricted to assigned AE (Carol Danvers) and requires Manager Approval for non-assigned team members or contract updates.",
                    category="CRM Permissions",
                    authority="operational",
                    provenance_json=json.dumps({"account": "Acme Corp", "sensitivity": "High", "owner": "Carol Danvers"}),
                    active=True
                ),
                KnowledgeItem(
                    source_type="docs",
                    source_name="Corporate Policy Documents",
                    external_id="DOC-VPN-POLICY",
                    title="ActionMesh Global Remote Access & VPN Policy",
                    content="All employees working remotely must connect via ActionMesh Enterprise VPN. Hardware issues preventing VPN access carry a High Priority SLA (60-minute response target).",
                    category="Policy",
                    authority="policy",
                    provenance_json=json.dumps({"document": "POL-VPN-GLOBAL", "approved_by": "CISO"}),
                    active=True
                ),
                KnowledgeItem(
                    source_type="docs",
                    source_name="Corporate Policy Documents",
                    external_id="DOC-EXPENSE-02",
                    title="Expense Reimbursement Processing Schedule",
                    content="Approved expense reimbursements are paid out every Friday. Standard processing takes 3-5 business days from approval date.",
                    category="Finance",
                    authority="policy",
                    provenance_json=json.dumps({"doc": "FIN-PAYOUT-SCHED"}),
                    active=True
                ),
                KnowledgeItem(
                    source_type="wiki",
                    source_name="Internal Engineering Wiki",
                    external_id="WIKI-DEV-ONBOARD",
                    title="Engineering Onboarding System Access Matrix",
                    content="New software engineers automatically receive access to GitHub, JIRA, Slack, and Staging AWS accounts. Production database access and CRM write permissions require explicit approval.",
                    category="Onboarding",
                    authority="policy",
                    provenance_json=json.dumps({"matrix_version": "2026.2"}),
                    active=True
                )
            ]
            for item in items:
                if not db.query(KnowledgeItem).filter(KnowledgeItem.external_id == item.external_id).first():
                    db.add(item)

        # 7. Seed one resolved ticket in DB for ticket history
        if force or db.query(Ticket).first() is None:
            tkt = Ticket(
                ticket_number="TKT-10029",
                employee_id="EMP001",
                request_id="REQ-PREV-10029",
                request_type="INCIDENT",
                subject="VPN client connection failed post update",
                description="User reported Pulse VPN failed to handshake after latest macOS patch.",
                category="VPN_SUPPORT",
                priority="High",
                urgency="High",
                impact="Medium",
                affected_resource="Pulse VPN Client",
                status="RESOLVED",
                assigned_team="IT Support",
                assigned_to="Support Tier 2",
                sla_target_response="60 min",
                sla_target_resolution="240 min",
                resolution_notes="Renewed device certificate remotely."
            )
            db.add(tkt)

        db.commit()
        print("Database seeded successfully with enterprise records!")
    except Exception as e:
        db.rollback()
        print(f"Error seeding database: {e}")
    finally:
        db.close()

if __name__ == "__main__":
    seed_db()
