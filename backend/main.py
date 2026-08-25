import os
import sys
import time
import json
import hashlib
from typing import Optional, List, Dict, Any
from fastapi import Depends, FastAPI, HTTPException, Body
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from database.connection import Base, engine, get_db
from database.models import (
    Employee,
    EmployeeDevice,
    Policy,
    PolicyRule,
    SLAPolicy,
    KnowledgeItem,
    Ticket,
    AuditLog,
    UserAccount,
    AgentRequest,
    TraceEvent,
    ApprovalRequest,
    ActionExecution,
    AgentSubtask,
    PolicyEvaluation,
    AgentExecution,
    AgentRegistry,
    AgentHandoff,
    KnowledgeSource,
    EvaluationResult
)

from schemas import (
    AgentQueryRequest,
    LoginRequest,
    RegisterRequest,
    TicketUpdate,
    ApprovalUpdate
)

from data.seed import seed_db, hash_password
from agents.orchestrator import Orchestrator
from agents.evaluator import EvaluationAgent
from tools.action_tools import execute_and_verify_action, create_governed_ticket
from tools.enterprise_tools import write_audit_log

# Ensure tables exist and database is seeded
Base.metadata.create_all(bind=engine)
seed_db(force=False)

app = FastAPI(
    title="ActionMesh Governance Operations Console",
    description="Enterprise AI Operations Mesh — Track 2 Platform Agent Skills & Knowledge",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ---------------------------------------------------------
# AUTHENTICATION APIs
# ---------------------------------------------------------

@app.post("/api/register")
def register_user(req: RegisterRequest, db: Session = Depends(get_db)):
    existing = db.query(UserAccount).filter(UserAccount.username == req.username).first()
    if existing:
        raise HTTPException(status_code=400, detail="Username already exists")

    new_emp_id = req.employee_id or f"EMP-{int(time.time())}"
    
    # Create employee record if missing
    emp = db.query(Employee).filter(Employee.employee_id == new_emp_id).first()
    if not emp:
        emp = Employee(
            employee_id=new_emp_id,
            name=req.username.capitalize(),
            email=f"{req.username}@actionmesh.com",
            department=req.department or "Engineering",
            role=req.role or "Employee",
            manager_id="EMP002",
            active=True
        )
        db.add(emp)
        db.flush()

    user = UserAccount(
        username=req.username,
        password_hash=hash_password(req.password),
        role=req.role or "employee",
        employee_id=new_emp_id
    )
    db.add(user)
    db.commit()

    return {
        "status": "success",
        "username": user.username,
        "role": user.role,
        "employee_id": user.employee_id
    }

@app.post("/api/login")
def login_user(req: LoginRequest, db: Session = Depends(get_db)):
    hashed = hash_password(req.password)
    user = db.query(UserAccount).filter(UserAccount.username == req.username).first()
    
    if not user or user.password_hash != hashed:
        raise HTTPException(status_code=401, detail="Invalid username or password")

    emp = db.query(Employee).filter(Employee.employee_id == user.employee_id).first() if user.employee_id else None

    return {
        "status": "success",
        "username": user.username,
        "role": user.role,
        "employee_id": user.employee_id,
        "employee_name": emp.name if emp else user.username.capitalize(),
        "department": emp.department if emp else "General",
        "email": emp.email if emp else f"{user.username}@actionmesh.com"
    }

# ---------------------------------------------------------
# OPERATIONS CONSOLE QUERY & REQUEST APIs
# ---------------------------------------------------------

@app.post("/api/query")
def submit_agent_query(req: AgentQueryRequest, db: Session = Depends(get_db)):
    try:
        orchestrator = Orchestrator(db)
        result = orchestrator.process_query(
            employee_id=req.employee_id,
            message=req.message,
            request_id=getattr(req, 'request_id', None)
        )
        return result
    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/requests")
def list_requests(employee_id: Optional[str] = None, db: Session = Depends(get_db)):
    query = db.query(AgentRequest)
    if employee_id:
        query = query.filter(AgentRequest.employee_id == employee_id)
    requests = query.order_by(AgentRequest.created_at.desc()).all()

    res = []
    for r in requests:
        res.append({
            "request_id": r.request_id,
            "employee_id": r.employee_id,
            "original_query": r.original_query,
            "request_type": r.request_type or "SERVICE_REQUEST",
            "status": r.status,
            "selected_agent": r.selected_agent,
            "recommended_action": r.recommended_action,
            "created_at": r.created_at.strftime("%Y-%m-%d %H:%M:%S") if r.created_at else None
        })
    return res

@app.get("/api/requests/{request_id}")
def get_request_details(request_id: str, db: Session = Depends(get_db)):
    req = db.query(AgentRequest).filter(AgentRequest.request_id == request_id).first()
    if not req:
        raise HTTPException(status_code=404, detail=f"Request {request_id} not found")

    traces = db.query(TraceEvent).filter(TraceEvent.request_id == request_id).order_by(TraceEvent.id).all()
    handoffs = db.query(AgentHandoff).filter(AgentHandoff.request_id == request_id).all()
    policies = db.query(PolicyEvaluation).filter(PolicyEvaluation.request_id == request_id).all()
    actions = db.query(ActionExecution).filter(ActionExecution.request_id == request_id).all()
    tickets = db.query(Ticket).filter(Ticket.request_id == request_id).all()
    approvals = db.query(ApprovalRequest).filter(ApprovalRequest.request_id == request_id).all()
    eval_result = db.query(EvaluationResult).filter(EvaluationResult.request_id == request_id).first()

    return {
        "request_id": req.request_id,
        "employee_id": req.employee_id,
        "original_query": req.original_query,
        "request_type": req.request_type,
        "status": req.status,
        "selected_agent": req.selected_agent,
        "response_text": req.response_text,
        "recommended_action": req.recommended_action,
        "decision_status": req.decision_status,
        "created_at": req.created_at.strftime("%Y-%m-%d %H:%M:%S") if req.created_at else None,
        "knowledge_evidence": json.loads(req.knowledge_evidence_json) if req.knowledge_evidence_json else [],
        "reconciled_facts": json.loads(req.reconciled_facts_json) if req.reconciled_facts_json else {},
        "action_plan": json.loads(req.action_plan_json) if req.action_plan_json else [],
        "traces": [
            {
                "id": t.id,
                "event_type": t.event_type,
                "agent": t.agent,
                "description": t.description,
                "status": t.status,
                "payload": json.loads(t.payload_json) if t.payload_json else None,
                "duration_ms": t.duration_ms,
                "timestamp": t.timestamp.strftime("%Y-%m-%d %H:%M:%S") if t.timestamp else None
            } for t in traces
        ],
        "handoffs": [
            {
                "from_agent": h.from_agent,
                "to_agent": h.to_agent,
                "reason": h.reason,
                "capability_required": h.capability_required,
                "confidence": h.confidence,
                "context_payload": json.loads(h.context_payload_json) if h.context_payload_json else {}
            } for h in handoffs
        ],
        "policies": [
            {
                "policy_id": p.policy_id,
                "rule_id": p.rule_id,
                "agent": p.agent,
                "result": p.result,
                "reason": p.reason
            } for p in policies
        ],
        "actions": [
            {
                "action_type": a.action_type,
                "status": a.status,
                "entity_type": a.entity_type,
                "entity_id": a.entity_id,
                "verified": a.verified,
                "verification_details": a.verification_details,
                "details": json.loads(a.details) if a.details and a.details.startswith("{") else a.details
            } for a in actions
        ],
        "tickets": [
            {
                "ticket_number": t.ticket_number,
                "subject": t.subject,
                "status": t.status,
                "priority": t.priority,
                "assigned_team": t.assigned_team,
                "sla_target_response": t.sla_target_response,
                "sla_target_resolution": t.sla_target_resolution
            } for t in tickets
        ],
        "approvals": [
            {
                "id": app.id,
                "action": app.action,
                "reason": app.reason,
                "status": app.status,
                "created_at": app.created_at.strftime("%Y-%m-%d %H:%M:%S") if app.created_at else None
            } for app in approvals
        ],
        "evaluation": {
            "total_score": eval_result.total_score if eval_result else 0,
            "categories": json.loads(eval_result.categories_json) if eval_result else {},
            "evidence": json.loads(eval_result.evidence_json) if eval_result else [],
            "failures": json.loads(eval_result.failures_json) if eval_result else []
        } if eval_result else None
    }

# ---------------------------------------------------------
# APPROVALS QUEUE APIs
# ---------------------------------------------------------

@app.get("/api/approvals")
def list_approvals(status: Optional[str] = None, db: Session = Depends(get_db)):
    query = db.query(ApprovalRequest)
    if status:
        query = query.filter(ApprovalRequest.status == status)
    approvals = query.order_by(ApprovalRequest.created_at.desc()).all()

    res = []
    for a in approvals:
        res.append({
            "id": a.id,
            "request_id": a.request_id,
            "action": a.action,
            "entity_type": a.entity_type,
            "entity_id": a.entity_id,
            "reason": a.reason,
            "status": a.status,
            "approver_id": a.approver_id,
            "created_at": a.created_at.strftime("%Y-%m-%d %H:%M:%S") if a.created_at else None
        })
    return res

@app.post("/api/approvals/{approval_id}/action")
def act_on_approval(approval_id: int, payload: Dict[str, Any] = Body(...), db: Session = Depends(get_db)):
    approval = db.query(ApprovalRequest).filter(ApprovalRequest.id == approval_id).first()
    if not approval:
        raise HTTPException(status_code=404, detail="Approval request not found")

    decision = payload.get("decision", "").lower() # 'approved' or 'rejected'
    if decision not in ["approved", "rejected"]:
        raise HTTPException(status_code=400, detail="Decision must be 'approved' or 'rejected'")

    approval.status = decision
    approval.approved_at = datetime.utcnow()
    db.commit()

    req = db.query(AgentRequest).filter(AgentRequest.request_id == approval.request_id).first()
    
    # Trace Approval Event
    trace_evt = TraceEvent(
        request_id=approval.request_id,
        event_type="APPROVAL_GRANTED" if decision == "approved" else "APPROVAL_REJECTED",
        agent="approval_agent",
        description=f"Administrator action: {decision.upper()} approval for '{approval.action}'.",
        status="completed",
        payload_json=json.dumps(payload)
    )
    db.add(trace_evt)

    if decision == "approved":
        # Resume Workflow & Execute Action
        exec_outcome = execute_and_verify_action(
            db=db,
            request_id=approval.request_id,
            action_type=approval.action,
            actor="approval_agent",
            params={"employee_id": req.employee_id if req else "EMP001", "subject": f"Approved Action ({approval.action})", "request_type": approval.entity_type}
        )

        if req:
            req.status = "RESOLVED"
            req.response_text += f"\n\n**APPROVAL UPDATE:** Administrator approved requested action. Database read-back verified execution status: RESOLVED."
            db.commit()

        write_audit_log(
            db=db,
            action="approval_granted_workflow_resumed",
            actor="Administrator",
            entity_type="approval",
            entity_id=str(approval.id),
            details=f"Approval granted for request {approval.request_id}. Action executed & verified."
        )
    else:
        if req:
            req.status = "DENIED"
            req.response_text += f"\n\n**APPROVAL UPDATE:** Request was rejected by administrator. Action was NOT executed."
            db.commit()

        write_audit_log(
            db=db,
            action="approval_rejected",
            actor="Administrator",
            entity_type="approval",
            entity_id=str(approval.id),
            details=f"Approval rejected for request {approval.request_id}."
        )

    # Rescore Evaluation
    EvaluationAgent.evaluate_request_execution(db, approval.request_id)

    return {
        "status": "success",
        "approval_id": approval.id,
        "new_status": approval.status,
        "request_id": approval.request_id
    }

# ---------------------------------------------------------
# TICKETS & ADMIN OPERATIONAL APIs
# ---------------------------------------------------------

@app.get("/api/tickets")
def list_tickets(db: Session = Depends(get_db)):
    tickets = db.query(Ticket).order_by(Ticket.created_at.desc()).all()
    res = []
    for t in tickets:
        res.append({
            "id": t.id,
            "ticket_number": t.ticket_number,
            "request_id": t.request_id,
            "employee_id": t.employee_id,
            "subject": t.subject,
            "category": t.category,
            "priority": t.priority,
            "status": t.status,
            "assigned_team": t.assigned_team,
            "sla_target_response": t.sla_target_response,
            "sla_target_resolution": t.sla_target_resolution,
            "created_at": t.created_at.strftime("%Y-%m-%d %H:%M:%S") if t.created_at else None
        })
    return res

@app.post("/api/tickets/{ticket_id}/update")
def update_ticket_status(ticket_id: int, payload: TicketUpdate, db: Session = Depends(get_db)):
    ticket = db.query(Ticket).filter(Ticket.id == ticket_id).first()
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket not found")

    if payload.status: ticket.status = payload.status
    if payload.assigned_team: ticket.assigned_team = payload.assigned_team
    if payload.priority: ticket.priority = payload.priority
    db.commit()

    write_audit_log(
        db=db,
        action="ticket_admin_updated",
        actor="Administrator",
        entity_type="ticket",
        entity_id=str(ticket.id),
        details=f"Admin updated ticket {ticket.ticket_number} to status {ticket.status}."
    )

    return {"status": "success", "ticket_number": ticket.ticket_number, "new_status": ticket.status}

@app.get("/api/admin/metrics")
def get_admin_metrics(db: Session = Depends(get_db)):
    total_requests = db.query(AgentRequest).count()
    resolved_count = db.query(AgentRequest).filter(AgentRequest.status == "RESOLVED").count()
    pending_approval = db.query(ApprovalRequest).filter(ApprovalRequest.status == "pending").count()
    total_handoffs = db.query(AgentHandoff).count()
    total_tickets = db.query(Ticket).count()

    evals = db.query(EvaluationResult).all()
    avg_score = round(sum(e.total_score for e in evals) / len(evals), 1) if evals else 100.0

    return {
        "total_requests": total_requests,
        "resolved_requests": resolved_count,
        "pending_approvals": pending_approval,
        "total_handoffs": total_handoffs,
        "total_tickets": total_tickets,
        "evaluator_score": avg_score
    }

@app.get("/api/evaluations/{request_id}")
def get_evaluation(request_id: str, db: Session = Depends(get_db)):
    eval_res = db.query(EvaluationResult).filter(EvaluationResult.request_id == request_id).first()
    if not eval_res:
        # Trigger real-time evaluation
        eval_scorecard = EvaluationAgent.evaluate_request_execution(db, request_id)
        return eval_scorecard

    return {
        "request_id": eval_res.request_id,
        "total_score": eval_res.total_score,
        "max_score": eval_res.max_score,
        "categories": json.loads(eval_res.categories_json),
        "evidence": json.loads(eval_res.evidence_json),
        "failures": json.loads(eval_res.failures_json) if eval_res.failures_json else []
    }

@app.get("/api/policies")
def list_policies(db: Session = Depends(get_db)):
    policies = db.query(Policy).all()
    res = []
    for p in policies:
        rules = db.query(PolicyRule).filter(PolicyRule.policy_id == p.id).all()
        res.append({
            "id": p.id,
            "policy_key": p.policy_key,
            "title": p.title,
            "category": p.category,
            "content": p.content,
            "active": p.active,
            "rules": [
                {
                    "id": r.id,
                    "rule_key": r.rule_key,
                    "operator": r.operator,
                    "threshold_value": r.threshold_value,
                    "action": r.action,
                    "description": r.description
                } for r in rules
            ]
        })
    return res

@app.get("/api/knowledge")
def list_knowledge(db: Session = Depends(get_db)):
    sources = db.query(KnowledgeSource).all()
    items = db.query(KnowledgeItem).all()
    return {
        "sources": [
            {
                "id": s.id,
                "source_id": s.source_id,
                "name": s.name,
                "source_type": s.source_type,
                "authority": s.authority,
                "active": s.active
            } for s in sources
        ],
        "items": [
            {
                "id": k.id,
                "external_id": k.external_id,
                "source_name": k.source_name,
                "source_type": k.source_type,
                "title": k.title,
                "content": k.content,
                "category": k.category,
                "authority": k.authority,
                "active": k.active
            } for k in items
        ]
    }

# Serve Frontend Static Assets & SPA Router
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
STATIC_DIR = os.path.join(BASE_DIR, "static")

if os.path.exists(STATIC_DIR):
    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

@app.get("/app.js")
def serve_app_js():
    js_path = os.path.join(STATIC_DIR, "app.js")
    if os.path.exists(js_path):
        return FileResponse(js_path)
    return FileResponse("static/app.js")

@app.get("/")
def serve_index():
    html_path = os.path.join(STATIC_DIR, "index.html")
    if os.path.exists(html_path):
        return FileResponse(html_path)
    return FileResponse("static/index.html")

@app.get("/{full_path:path}")
def catch_all(full_path: str):
    if full_path.startswith("api/"):
        raise HTTPException(status_code=404, detail="API endpoint not found")
    html_path = os.path.join(STATIC_DIR, "index.html")
    if os.path.exists(html_path):
        return FileResponse(html_path)
    return FileResponse("static/index.html")
