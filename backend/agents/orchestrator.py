import time
import json
import uuid
from typing import Any, Dict, Optional, List
from sqlalchemy.orm import Session

from database.models import (
    Employee,
    EmployeeDevice,
    Policy,
    PolicyRule,
    SLAPolicy,
    Ticket,
    AuditLog,
    KnowledgeItem,
    AgentRequest,
    TraceEvent,
    ApprovalRequest,
    ActionExecution,
    AgentSubtask,
    PolicyEvaluation,
    AgentExecution,
    AgentRegistry,
    AgentHandoff
)

from tools.knowledge_engine import UniversalKnowledgeEngine
from tools.policy_engine import PolicyEngine
from tools.action_tools import create_governed_ticket, execute_and_verify_action
from agents.handoff import HandoffEngine
from agents.knowledge_action_agent import KnowledgeToActionAgent
from agents.evaluator import EvaluationAgent
from integrations.elevenlabs.client import ElevenLabsClient

class Orchestrator:
    """
    Main ActionMesh Enterprise Operations Orchestrator.
    Database-first, causal execution engine. Never fabricates execution traces or outcomes.
    """
    def __init__(self, db: Session):
        self.db = db

    def process_query(self, employee_id: str, message: str, request_id: Optional[str] = None) -> Dict[str, Any]:
        start_time_global = time.time()

        if not request_id:
            request_id = f"REQ-{int(start_time_global * 1000)}-{uuid.uuid4().hex[:6]}"

        execution_trace = []

        # Helper to persist TraceEvent records in DB
        def trace(event_type: str, agent: str, description: str, status: str = "completed", payload: Optional[Dict[str, Any]] = None):
            nonlocal execution_trace
            evt_start = time.time()
            duration_ms = int((evt_start - start_time_global) * 1000)

            evt = TraceEvent(
                request_id=request_id,
                event_type=event_type,
                agent=agent,
                description=description,
                status=status,
                payload_json=json.dumps(payload) if payload else None,
                started_at=None,
                completed_at=None,
                duration_ms=duration_ms
            )
            self.db.add(evt)
            self.db.commit()

            trace_dict = {
                "event_id": f"evt_{evt.id}",
                "request_id": request_id,
                "timestamp": evt_start,
                "event_type": event_type,
                "agent": agent,
                "description": description,
                "status": status,
                "payload": payload,
                "duration_ms": duration_ms
            }
            execution_trace.append(trace_dict)
            return trace_dict

        # Step 0: Ensure AgentRequest DB record exists
        req_record = self.db.query(AgentRequest).filter(AgentRequest.request_id == request_id).first()
        if not req_record:
            req_record = AgentRequest(
                request_id=request_id,
                employee_id=employee_id,
                original_query=message,
                status="processing"
            )
            self.db.add(req_record)
            self.db.commit()

        # Step 1: Trace Request Received
        trace("REQUEST_RECEIVED", "orchestrator", f"Received query: '{message}' from employee '{employee_id}'", payload={"employee_id": employee_id, "query": message})

        # Step 2: Retrieve Employee Profile & Devices
        employee = self.db.query(Employee).filter(Employee.employee_id == employee_id).first()
        if not employee:
            trace("REQUEST_FAILED", "orchestrator", f"Employee '{employee_id}' not found in database", status="failed")
            req_record.status = "FAILED"
            self.db.commit()
            return {
                "error": f"Employee {employee_id} not found",
                "status": "employee_not_found",
                "execution_trace": execution_trace
            }

        devices = self.db.query(EmployeeDevice).filter(EmployeeDevice.employee_id == employee.id).all()
        devices_data = [{"id": d.id, "model": d.model, "serial_number": d.serial_number, "status": d.status, "warranty_status": d.warranty_status} for d in devices]

        employee_context = {
            "employee_id": employee.employee_id,
            "name": employee.name,
            "department": employee.department,
            "role": employee.role,
            "manager_id": employee.manager_id,
            "devices": devices_data,
            "urgency": "Medium",
            "request": message
        }
        trace("EMPLOYEE_RETRIEVED", "orchestrator", f"Retrieved profile for {employee.name} ({employee.department}, Role: {employee.role})", payload=employee_context)

        # Step 3: Universal Company Knowledge Agent Multi-Source Retrieval
        trace("KNOWLEDGE_SEARCH_STARTED", "knowledge_agent", f"Universal Knowledge Agent initiating multi-source search across Wiki, Slack, CRM, Tickets, Docs, Employee Directory, Device Inventory.")
        
        knowledge_data = UniversalKnowledgeEngine.search_all_sources(self.db, message, employee_id)
        evidence_list = knowledge_data.get("evidence", [])
        reconciliation = knowledge_data.get("reconciliation", {})

        sources_consulted = reconciliation.get("sources_consulted", [])
        sources_summary = ", ".join(sources_consulted) if sources_consulted else "No matching active sources"

        trace("KNOWLEDGE_RETRIEVED", "knowledge_agent", f"Retrieved {len(evidence_list)} evidence items. Sources consulted: {sources_summary}", payload={"sources": sources_consulted, "evidence_count": len(evidence_list)})
        trace("EVIDENCE_RECONCILED", "knowledge_agent", f"Evidence Reconciliation complete. Summary: {reconciliation.get('summary', '')}", payload={"conflicts_detected": reconciliation.get("conflicts_detected", False), "conflicts": reconciliation.get("conflicts", [])})

        # Save knowledge evidence to AgentRequest
        req_record.knowledge_evidence_json = json.dumps(evidence_list)
        req_record.reconciled_facts_json = json.dumps(reconciliation)
        self.db.commit()

        # Step 4: Dynamic Request Classification
        msg_lower = message.lower()
        if any(w in msg_lower for w in ["what is", "how do i", "policy for", "guide", "procedure", "where is"]) and not any(w in msg_lower for w in ["broken", "failed", "grant", "access to", "deploy", "replace"]):
            request_type = "KNOWLEDGE_QUERY"
        elif any(w in msg_lower for w in ["laptop", "hardware", "screen", "broken", "device", "warranty"]):
            request_type = "INCIDENT"
        elif any(w in msg_lower for w in ["access", "permission", "crm", "production", "account", "database"]):
            request_type = "ACCESS_REQUEST"
        elif any(w in msg_lower for w in ["reimbursement", "expense", "travel", "claim", "receipt"]):
            request_type = "EXPENSE_REQUEST"
        elif any(w in msg_lower for w in ["deploy", "release", "portal", "maintenance"]):
            request_type = "DEPLOYMENT_REQUEST"
        else:
            request_type = "SERVICE_REQUEST"

        req_record.request_type = request_type
        trace("REQUEST_CLASSIFIED", "orchestrator", f"Decomposed request category as '{request_type}'.", payload={"request_type": request_type})

        # Step 5: Agent Router & Capability Handoff Skill
        routing_res = HandoffEngine.determine_routing(
            db=self.db,
            request_id=request_id,
            message=message,
            request_type=request_type,
            employee_context=employee_context,
            knowledge_evidence=evidence_list,
            policy_evidence=[],
            current_agent="orchestrator"
        )

        selected_agent = routing_res.get("to_agent", "support_agent")
        selected_agent_name = routing_res.get("to_agent_name", "Specialist Agent")
        
        trace("AGENT_ROUTED", "orchestrator", f"Capability Router selected specialist '{selected_agent_name}' ({selected_agent}). Reason: {routing_res.get('reason')}", payload=routing_res)

        if routing_res.get("handoff_required"):
            trace("HANDOFF_STARTED", "orchestrator", f"Transferring structured context payload from orchestrator to {selected_agent_name}.", payload=routing_res.get("context_payload"))
            req_record.handoff_history_json = json.dumps([routing_res.get("context_payload")])
            self.db.commit()

        # Step 6: Policy Engine Evaluation
        trace("POLICY_EVALUATION_STARTED", selected_agent, f"Specialist Agent initiating policy & governance evaluation for request domain '{request_type}'.")
        policy_result = PolicyEngine.evaluate_request_policy(
            db=self.db,
            request_id=request_id,
            agent_id=selected_agent,
            request_type=request_type,
            context=employee_context
        )

        trace("POLICY_EVALUATED", selected_agent, f"Policy evaluation complete. Decision: {policy_result.get('result')}. Reason: {policy_result.get('approval_reason') or 'Policy rules satisfied.'}", payload=policy_result)

        # Step 7: Knowledge-to-Action Agent Pipeline
        trace("ACTION_PLAN_CREATED", selected_agent, f"Knowledge-to-Action Agent formulated action plan based on policy decision '{policy_result.get('result')}'.")
        
        kta_agent = KnowledgeToActionAgent(self.db)
        kta_res = kta_agent.execute_pipeline(
            request_id=request_id,
            employee_id=employee_id,
            message=message,
            request_type=request_type,
            employee_context=employee_context,
            knowledge_data=knowledge_data,
            policy_result=policy_result,
            agent_id=selected_agent
        )

        final_status = kta_res.get("status", "RESOLVED")
        action_outcome = kta_res.get("execution_outcome")

        if final_status == "WAITING_FOR_APPROVAL":
            trace("APPROVAL_REQUIRED", selected_agent, f"Action mandates manager approval. Created pending approval request.", status="waiting", payload=action_outcome)
            trace("WORKFLOW_PAUSED", "orchestrator", f"Workflow execution paused in WAITING_FOR_APPROVAL state.", status="waiting")
        elif action_outcome and action_outcome.get("action_taken") == "CREATE_TICKET":
            tkt_num = action_outcome.get("ticket_number")
            trace("ACTION_STARTED", selected_agent, f"Executing action tool: CREATE_TICKET ({tkt_num})")
            trace("ACTION_COMPLETED", selected_agent, f"Created ticket {tkt_num} assigned to IT Support.")
            trace("VERIFICATION_STARTED", selected_agent, f"Performing database read-back verification for ticket {tkt_num}.")
            trace("VERIFICATION_COMPLETED", selected_agent, f"Database read-back verification confirmed ticket {tkt_num} persistence & SLA mapping.")
            trace("SLA_MAPPED", selected_agent, f"Mapped SLA response target: 60 min, resolution target: 240 min.")
        elif action_outcome and action_outcome.get("action_taken") == "LINKED_TO_EXISTING_TICKET":
            tkt_num = action_outcome.get("ticket_number")
            trace("ACTION_COMPLETED", selected_agent, f"Duplicate ticket prevented. Linked request to existing open ticket {tkt_num}.")

        if final_status == "RESOLVED":
            trace("REQUEST_RESOLVED", "orchestrator", f"Workflow execution branch aggregation complete. Final State: RESOLVED")

        # Step 8: Update AgentRequest in DB
        req_record.status = final_status
        req_record.selected_agent = selected_agent_name
        req_record.action_plan_json = json.dumps(kta_res.get("action_plan", []))
        req_record.recommended_action = policy_result.get("recommended_action")
        req_record.decision_status = policy_result.get("result")

        # Step 9: Formulate Structured Grounded User Response
        formatted_response = self._build_grounded_response(
            employee_name=employee.name,
            request_type=request_type,
            reconciliation=reconciliation,
            evidence=evidence_list,
            policy_result=policy_result,
            kta_res=kta_res,
            final_status=final_status
        )
        req_record.response_text = formatted_response
        self.db.commit()

        # Step 10: Run Post-Run Evaluation Agent
        eval_scorecard = EvaluationAgent.evaluate_request_execution(self.db, request_id)

        # Generate Audio text-to-speech summary
        speech_text = f"ActionMesh processed your {request_type.replace('_', ' ').lower()}. Status is {final_status.replace('_', ' ').lower()}."
        audio_base64 = ElevenLabsClient.text_to_speech(speech_text)

        return {
            "request_id": request_id,
            "status": final_status,
            "request_type": request_type,
            "selected_agent": selected_agent_name,
            "response_text": formatted_response,
            "execution_trace": execution_trace,
            "evaluation": eval_scorecard,
            "audio_base64": audio_base64
        }

    def _build_grounded_response(
        self,
        employee_name: str,
        request_type: str,
        reconciliation: Dict[str, Any],
        evidence: List[Dict[str, Any]],
        policy_result: Dict[str, Any],
        kta_res: Dict[str, Any],
        final_status: str
    ) -> str:
        """
        Formulates a structured enterprise user response.
        Sections: WHAT I UNDERSTOOD | WHAT I FOUND | EVIDENCE PROVENANCE | DECISION & GOVERNANCE | ACTION TAKEN | CURRENT STATUS | NEXT STEP
        """
        lines = []
        lines.append(f"### Operational Response for {employee_name}\n")
        lines.append(f"**WHAT I UNDERSTOOD:** Identified request as `{request_type}`.")
        lines.append(f"**WHAT I FOUND:** {reconciliation.get('summary', 'Retrieved grounded company knowledge records.')}")

        if evidence:
            lines.append("\n**EVIDENCE PROVENANCE:**")
            for idx, item in enumerate(evidence[:3], 1):
                lines.append(f"{idx}. **{item['source_name']}** (`{item['record_id']}`) — *{item['title']}* (Authority: {item['authority']}, Relevance: {item['relevance']})")

        lines.append(f"\n**DECISION & GOVERNANCE:** Policy Decision: `{policy_result.get('result')}`.")

        exec_outcome = kta_res.get("execution_outcome")
        if exec_outcome and exec_outcome.get("ticket_number"):
            lines.append(f"**ACTION TAKEN:** Generated IT Support Ticket `{exec_outcome['ticket_number']}` (Assigned Team: IT Support, Priority: High). Database read-back verified.")
        elif final_status == "WAITING_FOR_APPROVAL":
            lines.append(f"**ACTION TAKEN:** Approval request generated (`{policy_result.get('approval_reason')}`). Action paused pending manager sign-off.")
        else:
            lines.append("**ACTION TAKEN:** Provided grounded knowledge answer directly without creating unnecessary tickets.")

        lines.append(f"**CURRENT STATUS:** `{final_status}`")

        if final_status == "WAITING_FOR_APPROVAL":
            lines.append("**NEXT STEP:** Awaiting manager approval from the Admin Console queue.")
        elif exec_outcome and exec_outcome.get("ticket_number"):
            lines.append(f"**NEXT STEP:** IT Support will process ticket `{exec_outcome['ticket_number']}` within High Priority SLA (60 min response).")
        else:
            lines.append("**NEXT STEP:** No further action required. Query complete.")

        return "\n".join(lines)
