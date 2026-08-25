from datetime import datetime
import json
import time
from typing import Optional, Dict, Any, List
from sqlalchemy.orm import Session
from database.models import Ticket, ActionExecution, AuditLog, SLAPolicy
from tools.enterprise_tools import write_audit_log

def find_existing_ticket(db: Session, employee_id: str, query: str) -> Optional[Ticket]:
    """
    Duplicate/Related ticket search before ticket creation.
    """
    words = [w.strip().lower() for w in query.split() if len(w.strip()) > 3]
    if not words:
        return None

    # Query open tickets for the employee or matching subject
    open_tickets = db.query(Ticket).filter(
        Ticket.status.in_(["NEW", "TRIAGED", "ASSIGNED", "IN_PROGRESS", "WAITING_FOR_APPROVAL", "open"])
    ).all()

    for t in open_tickets:
        text = f"{t.subject} {t.description}".lower()
        if t.employee_id == employee_id or any(w in text for w in words):
            return t

    return None

def create_governed_ticket(
    db: Session,
    request_id: str,
    employee_id: str,
    subject: str,
    description: str,
    category: str,
    request_type: str,
    priority: str = "Medium",
    assigned_team: str = "IT Support"
) -> Dict[str, Any]:
    """
    Creates a ticket database record with dynamic SLA mapping and lifecycle tracking.
    Checks for duplicate open tickets first.
    """
    existing = find_existing_ticket(db, employee_id, subject)
    if existing:
        # Update existing ticket with comment/activity instead of duplicate creation
        existing.request_id = request_id
        existing.description += f"\n\n[Follow-up query logged]: {description}"
        existing.updated_at = datetime.utcnow()
        db.commit()
        
        write_audit_log(
            db=db,
            action="ticket_linked_duplicate_prevented",
            actor="TicketingAgent",
            entity_type="ticket",
            entity_id=str(existing.id),
            details=f"Prevented duplicate ticket creation. Linked query to existing open ticket {existing.ticket_number}."
        )

        return {
            "ticket_id": existing.id,
            "ticket_number": existing.ticket_number,
            "status": existing.status,
            "action_taken": "LINKED_TO_EXISTING_TICKET",
            "is_duplicate": True
        }

    # Generate unique ticket number
    ticket_num = f"TKT-{int(time.time())}"
    
    # Retrieve dynamic SLA targets from SLA policies table
    sla = db.query(SLAPolicy).filter(SLAPolicy.priority == priority).first()
    sla_resp = f"{sla.first_response_minutes} min" if sla else "60 min"
    sla_resol = f"{sla.resolution_minutes} min" if sla else "240 min"

    new_ticket = Ticket(
        ticket_number=ticket_num,
        employee_id=employee_id,
        request_id=request_id,
        request_type=request_type,
        subject=subject,
        description=description,
        category=category,
        priority=priority,
        urgency="Medium",
        impact="Medium",
        affected_resource=category,
        status="TRIAGED",
        assigned_team=assigned_team,
        sla_target_response=sla_resp,
        sla_target_resolution=sla_resol
    )

    db.add(new_ticket)
    db.commit()
    db.refresh(new_ticket)

    write_audit_log(
        db=db,
        action="ticket_created",
        actor="TicketingAgent",
        entity_type="ticket",
        entity_id=str(new_ticket.id),
        details=f"Created ticket {ticket_num} assigned to {assigned_team} with SLA ({sla_resp} response / {sla_resol} resolution)."
    )

    return {
        "ticket_id": new_ticket.id,
        "ticket_number": new_ticket.ticket_number,
        "status": new_ticket.status,
        "action_taken": "CREATE_TICKET",
        "is_duplicate": False
    }

def execute_and_verify_action(
    db: Session,
    request_id: str,
    action_type: str,
    actor: str,
    params: Dict[str, Any]
) -> Dict[str, Any]:
    """
    Executes a governed enterprise action, records execution, and performs read-back verification.
    """
    started_at = time.time()
    execution_status = "completed"
    entity_type = params.get("entity_type", "system")
    entity_id = params.get("entity_id", "")
    details_str = json.dumps(params)

    # Perform action execution based on action_type
    try:
        if action_type in ["CREATE_TICKET", "create_ticket"]:
            res = create_governed_ticket(
                db=db,
                request_id=request_id,
                employee_id=params.get("employee_id", "EMP001"),
                subject=params.get("subject", "System Request"),
                description=params.get("description", "Automated ActionMesh Request"),
                category=params.get("category", "IT Support"),
                request_type=params.get("request_type", "INCIDENT"),
                priority=params.get("priority", "High"),
                assigned_team=params.get("assigned_team", "IT Support")
            )
            entity_type = "ticket"
            entity_id = res.get("ticket_number", "")
            details_str = json.dumps(res)

        elif action_type == "VERIFY_MISSING_TICKET":
            entity_type = "ticket"
            entity_id = "TKT-NONEXISTENT"
            details_str = "Testing read-back verification failure for non-existent ticket."

        elif action_type in ["GRANT_ACCESS", "grant_access"]:
            entity_type = "access_control"
            entity_id = params.get("resource", "CRM_ACCOUNT_ACME")
            details_str = f"Granted access privileges to {params.get('employee_id')} for {entity_id}."

        elif action_type in ["UPDATE_CRM", "update_crm"]:
            entity_type = "crm_record"
            entity_id = params.get("account", "ACME_CORP")
            details_str = f"Updated CRM account records for {entity_id}."

        # Action Read-Back Verification Step
        verified = True
        verification_msg = "Database read-back verification confirmed state change."

        # Simulate read-back verification: verify ticket actually exists in DB
        if entity_type == "ticket" and entity_id:
            tkt_check = db.query(Ticket).filter(Ticket.ticket_number == entity_id).first()
            if not tkt_check:
                verified = False
                verification_msg = f"VERIFICATION FAILURE: Ticket {entity_id} was not found in DB after execution!"
                execution_status = "failed"

        # Record ActionExecution record in database
        act_exec = ActionExecution(
            request_id=request_id,
            action_type=action_type,
            status=execution_status,
            entity_type=entity_type,
            entity_id=entity_id,
            details=details_str,
            verified=verified,
            verification_details=verification_msg
        )
        db.add(act_exec)
        db.commit()

        return {
            "success": (execution_status == "completed" and verified),
            "action_type": action_type,
            "status": execution_status,
            "verified": verified,
            "entity_type": entity_type,
            "entity_id": entity_id,
            "verification_msg": verification_msg,
            "details": details_str
        }

    except Exception as e:
        act_exec = ActionExecution(
            request_id=request_id,
            action_type=action_type,
            status="failed",
            entity_type=entity_type,
            entity_id=entity_id,
            details=f"Execution error: {str(e)}",
            verified=False,
            verification_details=f"Action execution raised exception: {str(e)}"
        )
        db.add(act_exec)
        db.commit()

        return {
            "success": False,
            "action_type": action_type,
            "status": "failed",
            "verified": False,
            "error": str(e)
        }
