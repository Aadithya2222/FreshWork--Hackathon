from datetime import datetime
from typing import Optional

from sqlalchemy.orm import Session

from database.models import (
    Employee,
    EmployeeDevice,
    Policy,
    PolicyRule,
    SLAPolicy,
    Ticket,
    AuditLog,
)

from database.models import (
    Employee,
    EmployeeDevice,
    Policy,
    PolicyRule,
    SLAPolicy,
    KnowledgeItem,
)

# =========================================================
# EMPLOYEE RETRIEVAL
# =========================================================

def get_employee(
    db: Session,
    employee_id: str
):
    """
    Retrieve an employee from the database.
    """

    employee = (
        db.query(Employee)
        .filter(
            Employee.employee_id == employee_id
        )
        .first()
    )

    return employee


# =========================================================
# EMPLOYEE DEVICES
# =========================================================

def get_employee_devices(
    db: Session,
    employee_id: str
):
    """
    Retrieve all devices assigned to an employee.
    """

    employee = get_employee(
        db,
        employee_id
    )

    if not employee:
        return None

    devices = (
        db.query(EmployeeDevice)
        .filter(
            EmployeeDevice.employee_id == employee.id
        )
        .all()
    )

    return devices


# =========================================================
# POLICY SEARCH
# =========================================================

def search_policies(
    db: Session,
    query: str
):
    """
    Search active enterprise policies.
    """
    from sqlalchemy import or_
    words = [w.strip() for w in query.split() if len(w.strip()) > 2]
    if not words:
        words = [query]

    conditions = []
    for word in words:
        term = f"%{word}%"
        conditions.append(Policy.policy_key.ilike(term))
        conditions.append(Policy.title.ilike(term))
        conditions.append(Policy.category.ilike(term))
        conditions.append(Policy.content.ilike(term))

    policies = (
        db.query(Policy)
        .filter(
            Policy.active == True,
            or_(*conditions)
        )
        .all()
    )

    return policies


# =========================================================
# SPECIFIC POLICY
# =========================================================

def get_policy(
    db: Session,
    policy_key: str
):
    """
    Retrieve an active policy by its policy key.
    """

    policy = (
        db.query(Policy)
        .filter(
            Policy.policy_key == policy_key,
            Policy.active == True
        )
        .first()
    )

    return policy


# =========================================================
# POLICY RULES
# =========================================================

def get_policy_rules(
    db: Session,
    policy_id: int
):
    """
    Retrieve rules associated with a policy.
    """

    rules = (
        db.query(PolicyRule)
        .filter(
            PolicyRule.policy_id == policy_id
        )
        .all()
    )

    return rules


# =========================================================
# SLA
# =========================================================

def get_sla_policy(
    db: Session,
    priority: str
):
    """
    Retrieve the active SLA policy for a priority.
    """

    sla = (
        db.query(SLAPolicy)
        .filter(
            SLAPolicy.priority == priority,
            SLAPolicy.active == True
        )
        .first()
    )

    return sla


# =========================================================
# TICKET CREATION
# =========================================================

def create_ticket(
    db: Session,
    ticket_number: str,
    employee_id: Optional[str],
    subject: str,
    description: str,
    category: Optional[str],
    priority: Optional[str],
    assigned_team: Optional[str]
):
    """
    Create a service ticket in the database.

    This is an ACTION tool.
    """

    existing = (
        db.query(Ticket)
        .filter(
            Ticket.ticket_number == ticket_number
        )
        .first()
    )

    if existing:
        return None

    ticket = Ticket(
        ticket_number=ticket_number,
        employee_id=employee_id,
        subject=subject,
        description=description,
        category=category,
        priority=priority,
        status="open",
        assigned_team=assigned_team,
    )

    db.add(ticket)
    db.commit()
    db.refresh(ticket)

    return ticket


# =========================================================
# AUDIT LOG
# =========================================================

def write_audit_log(
    db: Session,
    action: str,
    actor: Optional[str],
    entity_type: Optional[str],
    entity_id: Optional[str],
    details: Optional[str]
):
    """
    Record an action performed by the system or agent.
    """

    audit = AuditLog(
        action=action,
        actor=actor,
        entity_type=entity_type,
        entity_id=entity_id,
        details=details,
        created_at=datetime.utcnow()
    )

    db.add(audit)
    db.commit()
    db.refresh(audit)

    return audit


def search_knowledge(
    db: Session,
    query: str
):
    """
    Search active enterprise knowledge
    across all connected knowledge sources.
    """
    from sqlalchemy import or_
    words = [w.strip() for w in query.split() if len(w.strip()) > 2]
    if not words:
        words = [query]

    conditions = []
    for word in words:
        term = f"%{word}%"
        conditions.append(KnowledgeItem.title.ilike(term))
        conditions.append(KnowledgeItem.content.ilike(term))
        conditions.append(KnowledgeItem.category.ilike(term))
        conditions.append(KnowledgeItem.source_name.ilike(term))

    results = (
        db.query(KnowledgeItem)
        .filter(
            KnowledgeItem.active == True,
            or_(*conditions)
        )
        .all()
    )

    return results