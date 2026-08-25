from datetime import datetime

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text
)

from sqlalchemy.orm import relationship

from .connection import Base

class Employee(Base):
    __tablename__ = "employees"

    id = Column(Integer, primary_key=True, index=True)

    employee_id = Column(String(100), unique=True, nullable=False, index=True)

    name = Column(String(200), nullable=False)

    email = Column(String(255), unique=True, nullable=True)

    department = Column(String(200), nullable=True)

    role = Column(String(200), nullable=True)

    manager_id = Column(String(100), nullable=True)

    active = Column(Boolean, default=True)

    created_at = Column(
        DateTime,
        default=datetime.utcnow
    )

    devices = relationship(
        "EmployeeDevice",
        back_populates="employee"
    )


class EmployeeDevice(Base):
    __tablename__ = "employee_devices"

    id = Column(Integer, primary_key=True)

    employee_id = Column(
        Integer,
        ForeignKey("employees.id"),
        nullable=False
    )

    device_type = Column(String(100), nullable=True)

    model = Column(String(200), nullable=True)

    serial_number = Column(String(200), nullable=True)

    status = Column(String(100), nullable=True)

    warranty_status = Column(String(100), nullable=True)

    employee = relationship(
        "Employee",
        back_populates="devices"
    )


class Policy(Base):
    __tablename__ = "policies"

    id = Column(Integer, primary_key=True)

    policy_key = Column(
        String(150),
        unique=True,
        nullable=False,
        index=True
    )

    title = Column(String(300), nullable=False)

    category = Column(String(150), nullable=True)

    content = Column(Text, nullable=False)

    source = Column(String(500), nullable=True)

    version = Column(String(100), nullable=True)

    effective_from = Column(DateTime, nullable=True)

    effective_until = Column(DateTime, nullable=True)

    active = Column(Boolean, default=True)

    created_at = Column(
        DateTime,
        default=datetime.utcnow
    )


class PolicyRule(Base):
    __tablename__ = "policy_rules"

    id = Column(Integer, primary_key=True)

    policy_id = Column(
        Integer,
        ForeignKey("policies.id"),
        nullable=False
    )

    rule_key = Column(String(150), nullable=False)

    operator = Column(String(50), nullable=False)

    threshold_value = Column(Float, nullable=True)

    unit = Column(String(100), nullable=True)

    action = Column(String(200), nullable=True)

    description = Column(Text, nullable=True)


class SLAPolicy(Base):
    __tablename__ = "sla_policies"

    id = Column(Integer, primary_key=True)

    name = Column(String(200), nullable=False)

    priority = Column(String(100), nullable=False)

    first_response_minutes = Column(
        Integer,
        nullable=True
    )

    resolution_minutes = Column(
        Integer,
        nullable=True
    )

    escalation_enabled = Column(
        Boolean,
        default=True
    )

    active = Column(Boolean, default=True)


class Ticket(Base):
    __tablename__ = "tickets"

    id = Column(Integer, primary_key=True)

    ticket_number = Column(
        String(100),
        unique=True,
        nullable=False
    )

    employee_id = Column(
        String(100),
        nullable=True
    )

    request_id = Column(
        String(100),
        nullable=True
    )

    request_type = Column(String(100), nullable=True) # INCIDENT, SERVICE_REQUEST, ACCESS_REQUEST, CRM_REQUEST, etc.
    subject = Column(String(500), nullable=False)
    description = Column(Text, nullable=False)
    category = Column(String(150), nullable=True)
    priority = Column(String(100), nullable=True)
    urgency = Column(String(100), nullable=True)
    impact = Column(String(100), nullable=True)
    affected_resource = Column(String(200), nullable=True)
    status = Column(String(100), nullable=False)
    assigned_team = Column(String(200), nullable=True)
    assigned_to = Column(String(200), nullable=True)
    sla_target_response = Column(String(100), nullable=True)
    sla_target_resolution = Column(String(100), nullable=True)
    resolution_notes = Column(Text, nullable=True)

    created_at = Column(
        DateTime,
        default=datetime.utcnow
    )
    updated_at = Column(
        DateTime,
        default=datetime.utcnow,
        onupdate=datetime.utcnow
    )


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True)

    action = Column(String(200), nullable=False)

    actor = Column(String(200), nullable=True)

    entity_type = Column(String(100), nullable=True)

    entity_id = Column(String(100), nullable=True)

    details = Column(Text, nullable=True)

    created_at = Column(
        DateTime,
        default=datetime.utcnow
    )
class KnowledgeItem(Base):
    __tablename__ = "knowledge_items"

    id = Column(Integer, primary_key=True)

    source_type = Column(
        String(100),
        nullable=False
    )

    source_name = Column(
        String(200),
        nullable=False
    )

    external_id = Column(
        String(200),
        nullable=True
    )

    title = Column(
        String(500),
        nullable=False
    )

    content = Column(
        Text,
        nullable=False
    )

    category = Column(
        String(150),
        nullable=True
    )

    authority = Column(
        String(100),
        default="policy"
    )

    provenance_json = Column(
        Text,
        nullable=True
    )

    metadata_json = Column(
        Text,
        nullable=True
    )

    active = Column(
        Boolean,
        default=True
    )

    created_at = Column(
        DateTime,
        default=datetime.utcnow
    )


class UserAccount(Base):
    __tablename__ = "user_accounts"

    id = Column(Integer, primary_key=True)
    username = Column(String(150), unique=True, nullable=False, index=True)
    password_hash = Column(String(255), nullable=False)
    role = Column(String(50), nullable=False) # 'employee' or 'admin'
    employee_id = Column(String(100), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class AgentRequest(Base):
    __tablename__ = "agent_requests"

    id = Column(Integer, primary_key=True)
    request_id = Column(String(100), unique=True, nullable=False, index=True)
    employee_id = Column(String(100), nullable=False, index=True)
    original_query = Column(Text, nullable=False)
    status = Column(String(100), nullable=False, default="processing")
    priority = Column(String(50), nullable=True)
    request_type = Column(String(100), nullable=True)
    selected_agent = Column(String(100), nullable=True)
    response_text = Column(Text, nullable=True)
    recommended_action = Column(String(150), nullable=True)
    decision_status = Column(String(100), nullable=True)
    knowledge_evidence_json = Column(Text, nullable=True)
    reconciled_facts_json = Column(Text, nullable=True)
    handoff_history_json = Column(Text, nullable=True)
    action_plan_json = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class TraceEvent(Base):
    __tablename__ = "trace_events"

    id = Column(Integer, primary_key=True)
    request_id = Column(String(100), nullable=False, index=True)
    event_type = Column(String(100), nullable=False)
    agent = Column(String(100), nullable=False)
    description = Column(Text, nullable=False)
    status = Column(String(100), nullable=False, default="completed")
    payload_json = Column(Text, nullable=True)
    started_at = Column(DateTime, default=datetime.utcnow)
    completed_at = Column(DateTime, default=datetime.utcnow)
    duration_ms = Column(Integer, default=0)
    timestamp = Column(DateTime, default=datetime.utcnow)


class ApprovalRequest(Base):
    __tablename__ = "approval_requests"

    id = Column(Integer, primary_key=True)
    request_id = Column(String(100), nullable=False, index=True)
    action = Column(String(100), nullable=False)
    entity_type = Column(String(100), nullable=False)
    entity_id = Column(String(100), nullable=True)
    reason = Column(Text, nullable=True)
    approver_id = Column(String(100), nullable=True)
    status = Column(String(100), nullable=False, default="pending") # 'pending', 'approved', 'rejected'
    rejection_reason = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    approved_at = Column(DateTime, nullable=True)


class ActionExecution(Base):
    __tablename__ = "action_executions"

    id = Column(Integer, primary_key=True)
    request_id = Column(String(100), nullable=False, index=True)
    action_type = Column(String(100), nullable=False)
    status = Column(String(100), nullable=False) # 'completed', 'failed', 'verified'
    entity_type = Column(String(100), nullable=True)
    entity_id = Column(String(100), nullable=True)
    details = Column(Text, nullable=True)
    verified = Column(Boolean, default=False)
    verification_details = Column(Text, nullable=True)
    timestamp = Column(DateTime, default=datetime.utcnow)


class AgentSubtask(Base):
    __tablename__ = "agent_subtasks"

    id = Column(Integer, primary_key=True)
    request_id = Column(String(100), nullable=False, index=True)
    intent = Column(String(100), nullable=False)
    agent_name = Column(String(100), nullable=False)
    status = Column(String(100), nullable=False, default="RECEIVED")
    recommended_action = Column(String(150), nullable=True)
    decision_status = Column(String(100), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class PolicyEvaluation(Base):
    __tablename__ = "policy_evaluations"

    id = Column(Integer, primary_key=True)
    request_id = Column(String(100), nullable=False, index=True)
    subtask_id = Column(Integer, nullable=True)
    policy_id = Column(Integer, nullable=True)
    rule_id = Column(Integer, nullable=True)
    agent = Column(String(100), nullable=False)
    result = Column(String(100), nullable=True) # ALLOWED, DENIED, APPROVAL_REQUIRED, INSUFFICIENT_INFORMATION
    matched_rules = Column(Text, nullable=True)
    reason = Column(Text, nullable=True)
    timestamp = Column(DateTime, default=datetime.utcnow)


class AgentExecution(Base):
    __tablename__ = "agent_executions"

    id = Column(Integer, primary_key=True)
    request_id = Column(String(100), nullable=False, index=True)
    subtask_id = Column(Integer, nullable=True)
    agent_name = Column(String(100), nullable=False)
    status = Column(String(100), nullable=False)
    started_at = Column(DateTime, default=datetime.utcnow)
    completed_at = Column(DateTime, default=datetime.utcnow)
    input_summary = Column(Text, nullable=True)
    output_summary = Column(Text, nullable=True)


class AgentRegistry(Base):
    __tablename__ = "agent_registry"

    id = Column(Integer, primary_key=True)
    agent_id = Column(String(100), unique=True, nullable=False, index=True)
    name = Column(String(200), nullable=False)
    description = Column(Text, nullable=False)
    domain = Column(String(100), nullable=False)
    capabilities_json = Column(Text, nullable=False) # List of keywords/capabilities
    supported_request_types_json = Column(Text, nullable=False)
    active = Column(Boolean, default=True)
    priority = Column(Integer, default=10)
    created_at = Column(DateTime, default=datetime.utcnow)


class AgentHandoff(Base):
    __tablename__ = "agent_handoffs"

    id = Column(Integer, primary_key=True)
    request_id = Column(String(100), nullable=False, index=True)
    from_agent = Column(String(100), nullable=False)
    to_agent = Column(String(100), nullable=False)
    reason = Column(Text, nullable=False)
    capability_required = Column(String(200), nullable=True)
    context_payload_json = Column(Text, nullable=False)
    confidence = Column(Float, default=1.0)
    created_at = Column(DateTime, default=datetime.utcnow)


class KnowledgeSource(Base):
    __tablename__ = "knowledge_sources"

    id = Column(Integer, primary_key=True)
    source_id = Column(String(100), unique=True, nullable=False, index=True)
    name = Column(String(200), nullable=False)
    source_type = Column(String(100), nullable=False) # wiki, slack, crm, tickets, docs, employee_dir, device_inventory, policy
    authority = Column(String(100), default="policy")
    active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class EvaluationResult(Base):
    __tablename__ = "evaluation_results"

    id = Column(Integer, primary_key=True)
    request_id = Column(String(100), unique=True, nullable=False, index=True)
    total_score = Column(Float, nullable=False)
    max_score = Column(Float, default=100.0)
    categories_json = Column(Text, nullable=False) # Scores breakdown per category
    evidence_json = Column(Text, nullable=False)   # DB records and trace IDs verifying score
    failures_json = Column(Text, nullable=True)   # Failed criteria & reasons
    recommendations_json = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
