from typing import Any, Dict, List
from sqlalchemy.orm import Session
from agents.skills.policy_evaluation_skill import PolicyEvaluationSkill

class AccessAgent:
    capabilities = ["vpn", "access", "permissions"]
    name = "access_agent"

    def __init__(self, db: Session):
        self.db = db

    def process_specialist_task(self, context: Dict[str, Any], rules: List[Any]) -> Dict[str, Any]:
        """
        Evaluate access control rules against context.
        """
        evaluation = PolicyEvaluationSkill.evaluate(rules, context)
        
        recommended_action = None
        requires_approval = False
        status = "resolved"

        # Check if any rule evaluates to an action
        for match in evaluation:
            action = match.get("action")
            if action:
                recommended_action = {
                    "action": action,
                    "reason": match.get("reason"),
                    "policy_id": match.get("policy_id"),
                    "rule_id": match.get("rule_id")
                }
                
                # Check for approval triggers (e.g. escalate_to_manager requires approval)
                if action in ("request_approval", "escalate_to_manager", "require_manager_approval"):
                    requires_approval = True
                    status = "awaiting_approval"
                break

        return {
            "evaluation": evaluation,
            "recommended_action": recommended_action,
            "requires_approval": requires_approval,
            "status": status
        }
