import json
import time
from typing import Any, Dict, List, Optional
from sqlalchemy.orm import Session
from database.models import AgentRegistry, AgentHandoff

class HandoffEngine:
    """
    Track 2 Agent Registry & Dynamic Handoff Skill.
    Queries database agent capabilities, performs scoring, and creates structured handoff contracts.
    """

    @classmethod
    def determine_routing(
        cls,
        db: Session,
        request_id: str,
        message: str,
        request_type: str,
        employee_context: Dict[str, Any],
        knowledge_evidence: List[Dict[str, Any]],
        policy_evidence: List[Dict[str, Any]],
        current_agent: str = "orchestrator"
    ) -> Dict[str, Any]:
        """
        Dynamically evaluates registered agents from DB against request context, intent, and evidence signals.
        """
        registered_agents = db.query(AgentRegistry).filter(AgentRegistry.active == True).all()

        message_lower = message.lower()
        query_words = set(message_lower.split())

        policy_signals = [p.get("category", "").lower() for p in policy_evidence if p.get("category")]
        knowledge_signals = [k.get("category", "").lower() for k in knowledge_evidence if k.get("category")]

        agent_scores = {}

        for agent in registered_agents:
            if agent.agent_id in ["orchestrator", "knowledge_agent"]:
                continue # Skip pure routing/knowledge infrastructure agents

            score = 0
            capabilities = json.loads(agent.capabilities_json) if agent.capabilities_json else []
            supported_types = json.loads(agent.supported_request_types_json) if agent.supported_request_types_json else []

            # 1. Match request type
            if request_type in supported_types or "ALL" in supported_types:
                score += 10

            # 2. Match capability keywords against query text
            for cap in capabilities:
                cap_lower = cap.lower()
                if cap_lower in message_lower:
                    score += 5
                elif any(w in cap_lower for w in query_words):
                    score += 2

            # 3. Match policy and knowledge signals
            for sig in policy_signals:
                if any(cap.lower() in sig for cap in capabilities):
                    score += 3
            for sig in knowledge_signals:
                if any(cap.lower() in sig for cap in capabilities):
                    score += 2

            agent_scores[agent.agent_id] = score

        # Find best candidate agent
        best_agent_id = "support_agent" # Default fallback
        max_score = -1

        for agent_id, score in agent_scores.items():
            if score > max_score:
                max_score = score
                best_agent_id = agent_id

        selected_agent_record = db.query(AgentRegistry).filter(AgentRegistry.agent_id == best_agent_id).first()
        agent_name = selected_agent_record.name if selected_agent_record else best_agent_id

        handoff_required = (best_agent_id != current_agent)
        reason = f"Dynamically matched specialist agent '{agent_name}' based on capability registry score (score={max_score})."

        # Construct Structured Handoff Contract Payload
        context_payload = {
            "request_id": request_id,
            "employee_context": employee_context,
            "original_request": message,
            "normalized_intent": request_type,
            "request_type": request_type,
            "domain": selected_agent_record.domain if selected_agent_record else "General Operations",
            "urgency": employee_context.get("urgency", "Medium"),
            "impact": employee_context.get("impact", "Medium"),
            "knowledge_evidence": knowledge_evidence,
            "policy_evidence": policy_evidence,
            "previous_agent": current_agent,
            "current_state": "HANDOFF_EXECUTED",
            "completed_steps": ["REQUEST_RECEIVED", "KNOWLEDGE_RETRIEVED", "EVIDENCE_RECONCILED", "AGENT_ROUTED"],
            "pending_steps": ["SPECIALIST_ANALYSIS", "POLICY_EVALUATION", "ACTION_PLANNING"],
            "recommended_actions": [],
            "approval_state": "NOT_REQUIRED",
            "confidence": 0.95,
            "unresolved_questions": []
        }

        # Persist Agent Handoff record if handoff occurred
        if handoff_required:
            handoff_record = AgentHandoff(
                request_id=request_id,
                from_agent=current_agent,
                to_agent=best_agent_id,
                reason=reason,
                capability_required=f"Capability match for domain: {selected_agent_record.domain if selected_agent_record else best_agent_id}",
                context_payload_json=json.dumps(context_payload),
                confidence=0.95
            )
            db.add(handoff_record)
            db.commit()

        return {
            "handoff_required": handoff_required,
            "from_agent": current_agent,
            "to_agent": best_agent_id,
            "to_agent_name": agent_name,
            "reason": reason,
            "context_payload": context_payload,
            "scores": agent_scores
        }
