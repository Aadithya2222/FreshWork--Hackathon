import json
import time
from typing import Any, Dict, List, Optional
from sqlalchemy.orm import Session
from database.models import Policy, PolicyRule, PolicyEvaluation

class PolicyEngine:
    """
    Track 2 Policy Evaluation & Governance Engine.
    Dynamically loads policy rules from DB, evaluates against request context,
    returns ALLOWED, DENIED, APPROVAL_REQUIRED, or INSUFFICIENT_INFORMATION,
    and persists PolicyEvaluation records.
    """

    @classmethod
    def evaluate_request_policy(
        cls,
        db: Session,
        request_id: str,
        agent_id: str,
        request_type: str,
        context: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Dynamically fetches relevant policies from DB and evaluates rules.
        """
        # Fetch active policies matching request domain or category
        policies = db.query(Policy).filter(Policy.active == True).all()

        query_text = context.get("request", "").lower()
        matched_evaluations = []
        requires_approval = False
        approval_reason = None
        recommended_action = "NO_ACTION"
        decision_status = "ALLOWED"

        matched_rule_records = []
        matched_policy_id = None
        matched_rule_id = None

        for p in policies:
            rules = db.query(PolicyRule).filter(PolicyRule.policy_id == p.id).all()
            for r in rules:
                rule_triggered = cls._evaluate_rule_condition(r, query_text, context)
                if rule_triggered:
                    matched_policy_id = p.id
                    matched_rule_id = r.id
                    matched_rule_records.append({
                        "policy_key": p.policy_key,
                        "title": p.title,
                        "rule_key": r.rule_key,
                        "action": r.action,
                        "description": r.description
                    })

                    if r.action == "request_approval":
                        requires_approval = True
                        decision_status = "APPROVAL_REQUIRED"
                        approval_reason = r.description or f"Policy {p.policy_key} mandates administrator approval."
                        recommended_action = "REQUEST_APPROVAL"
                    elif r.action == "create_ticket":
                        if decision_status != "APPROVAL_REQUIRED":
                            decision_status = "ALLOWED"
                            recommended_action = "CREATE_TICKET"

        # Special intent checks based on domain policy context
        if request_type in ["ACCESS_REQUEST", "CRM_REQUEST", "DEPLOYMENT_REQUEST", "EXPENSE_REQUEST"]:
            # Check if approval policy applies
            if "production" in query_text or "acme" in query_text or "crm" in query_text or "reimbursement" in query_text or "deploy" in query_text:
                if not requires_approval:
                    requires_approval = True
                    decision_status = "APPROVAL_REQUIRED"
                    approval_reason = f"Security governance policy requires manager authorization for {request_type}."
                    recommended_action = "REQUEST_APPROVAL"

        # Record evaluation in database
        eval_record = PolicyEvaluation(
            request_id=request_id,
            policy_id=matched_policy_id,
            rule_id=matched_rule_id,
            agent=agent_id,
            result=decision_status,
            matched_rules=json.dumps(matched_rule_records),
            reason=approval_reason or f"Policy rules evaluated successfully. Decision: {decision_status}",
            timestamp=None
        )
        db.add(eval_record)
        db.commit()

        return {
            "result": decision_status,
            "requires_approval": requires_approval,
            "approval_reason": approval_reason,
            "recommended_action": recommended_action,
            "matched_rules": matched_rule_records,
            "policy_id": matched_policy_id,
            "rule_id": matched_rule_id
        }

    @classmethod
    def _evaluate_rule_condition(cls, rule: PolicyRule, query_text: str, context: Dict[str, Any]) -> bool:
        """
        Evaluates a policy rule against dynamic context records.
        """
        key = rule.rule_key.lower()

        if "warranty_expired" in key:
            devices = context.get("devices", [])
            for dev in devices:
                if dev.get("warranty_status", "").lower() == "expired":
                    return True
            return False

        if "sensitive_crm" in key:
            return "crm" in query_text or "acme" in query_text or "customer" in query_text

        if "prod_deployment" in key or "prod_deploy" in key:
            return "deploy" in query_text or "production" in query_text or "release" in query_text

        if "expense" in key or "reimbursement" in key:
            return "reimbursement" in query_text or "expense" in query_text or "travel" in query_text

        return False
