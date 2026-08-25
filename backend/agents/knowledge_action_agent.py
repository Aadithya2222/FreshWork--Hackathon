import json
import time
from typing import Dict, Any, List, Optional
from sqlalchemy.orm import Session

from database.models import AgentRequest, ApprovalRequest, Ticket
from tools.knowledge_engine import UniversalKnowledgeEngine
from tools.policy_engine import PolicyEngine
from tools.action_tools import execute_and_verify_action

class KnowledgeToActionAgent:
    """
    Track 2 Knowledge-to-Action Agent.
    Transforms company knowledge into concrete governed enterprise actions.
    Pipeline: RETRIEVE -> RECONCILE -> REASON -> POLICY CHECK -> PLAN -> APPROVAL IF REQUIRED -> EXECUTE -> VERIFY
    """

    def __init__(self, db: Session):
        self.db = db

    def execute_pipeline(
        self,
        request_id: str,
        employee_id: str,
        message: str,
        request_type: str,
        employee_context: Dict[str, Any],
        knowledge_data: Dict[str, Any],
        policy_result: Dict[str, Any],
        agent_id: str = "knowledge_action_agent"
    ) -> Dict[str, Any]:
        """
        Executes the Knowledge-to-Action pipeline and returns the actionable workflow result.
        """
        reconciliation = knowledge_data.get("reconciliation", {})
        evidence_list = knowledge_data.get("evidence", [])

        # 1. Action Planning Step
        action_plan = []
        requires_approval = policy_result.get("requires_approval", False)
        approval_reason = policy_result.get("approval_reason")

        if request_type == "KNOWLEDGE_QUERY" or not evidence_list:
            # Pure knowledge question -> No ticket required
            action_plan.append({
                "step": 1,
                "action": "RESPOND_GROUNDED_KNOWLEDGE",
                "description": "Provide factual response grounded in retrieved enterprise knowledge without ticket creation.",
                "requires_approval": False
            })
            final_status = "RESOLVED"
            execution_outcome = None

        elif requires_approval:
            # Action requires manager/admin approval -> Pause workflow in WAITING_FOR_APPROVAL
            action_plan.append({
                "step": 1,
                "action": "REQUEST_APPROVAL",
                "description": f"Create approval request for {request_type}. Reason: {approval_reason}",
                "requires_approval": True
            })
            action_plan.append({
                "step": 2,
                "action": "PAUSE_WORKFLOW",
                "description": "Workflow execution paused in WAITING_FOR_APPROVAL state pending administrator authorization.",
                "requires_approval": False
            })
            
            # Persist ApprovalRequest in DB
            approval_req = ApprovalRequest(
                request_id=request_id,
                action=policy_result.get("recommended_action", "GRANT_ACCESS"),
                entity_type=request_type,
                entity_id=employee_id,
                reason=approval_reason,
                approver_id="EMP002", # Bob Jones (Manager)
                status="pending"
            )
            self.db.add(approval_req)
            self.db.commit()

            final_status = "WAITING_FOR_APPROVAL"
            execution_outcome = {
                "action_type": "REQUEST_APPROVAL",
                "approval_id": approval_req.id,
                "status": "WAITING_FOR_APPROVAL",
                "reason": approval_reason
            }

        else:
            # Actionable request permitted by policy -> Execute action and verify
            action_plan.append({
                "step": 1,
                "action": "CREATE_TICKET",
                "description": f"Log IT incident ticket for {employee_id} and attach retrieved evidence.",
                "requires_approval": False
            })
            action_plan.append({
                "step": 2,
                "action": "VERIFY_ACTION",
                "description": "Perform database read-back verification to confirm ticket persistence and SLA mapping.",
                "requires_approval": False
            })

            # Execute Action
            exec_params = {
                "employee_id": employee_id,
                "subject": f"System Generated ({request_type}): {message[:60]}",
                "description": f"ActionMesh automated ticket based on reconciled knowledge. Grounded evidence summary: {reconciliation.get('summary', '')}",
                "category": request_type,
                "request_type": request_type,
                "priority": "High" if "vpn" in message.lower() or "broken" in message.lower() else "Medium",
                "assigned_team": "IT Support"
            }

            execution_outcome = execute_and_verify_action(
                db=self.db,
                request_id=request_id,
                action_type="CREATE_TICKET",
                actor=agent_id,
                params=exec_params
            )

            if execution_outcome.get("success"):
                final_status = "RESOLVED"
            else:
                final_status = "ACTION_FAILED"

        return {
            "status": final_status,
            "action_plan": action_plan,
            "execution_outcome": execution_outcome,
            "requires_approval": requires_approval,
            "approval_reason": approval_reason
        }
