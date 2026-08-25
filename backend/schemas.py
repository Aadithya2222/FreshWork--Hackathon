from typing import Optional

from pydantic import BaseModel


class EmployeeCreate(BaseModel):
    employee_id: str
    name: str
    email: Optional[str] = None
    department: Optional[str] = None
    role: Optional[str] = None
    manager_id: Optional[str] = None
    active: bool = True


class DeviceCreate(BaseModel):
    employee_id: int
    device_type: Optional[str] = None
    model: Optional[str] = None
    serial_number: Optional[str] = None
    status: Optional[str] = None
    warranty_status: Optional[str] = None


class PolicyCreate(BaseModel):
    policy_key: str
    title: str
    category: Optional[str] = None
    content: str
    source: Optional[str] = None
    version: Optional[str] = None
    active: bool = True


class PolicyRuleCreate(BaseModel):
    policy_id: int
    rule_key: str
    operator: str
    threshold_value: Optional[float] = None
    unit: Optional[str] = None
    action: Optional[str] = None
    description: Optional[str] = None


class SLAPolicyCreate(BaseModel):
    name: str
    priority: str
    first_response_minutes: Optional[int] = None
    resolution_minutes: Optional[int] = None
    escalation_enabled: bool = True
    active: bool = True

class KnowledgeCreate(BaseModel):
    source_type: str
    source_name: str
    external_id: Optional[str] = None
    title: str
    content: str
    category: Optional[str] = None
    metadata_json: Optional[str] = None


class AgentQueryRequest(BaseModel):
    employee_id: str
    message: str
    request_id: Optional[str] = None


class LoginRequest(BaseModel):
    username: str
    password: str


class TicketUpdate(BaseModel):
    status: Optional[str] = None
    assigned_team: Optional[str] = None
    priority: Optional[str] = None


class ApprovalUpdate(BaseModel):
    status: str # 'approved' or 'rejected'


class RegisterRequest(BaseModel):
    username: str
    password: str
    name: str
    email: str
    department: str
    role: str