from typing import Any, Dict, List
from tools.policy_engine import PolicyEngine
from database.models import PolicyRule

class PolicyEvaluationSkill:
    @staticmethod
    def evaluate(rules: List[PolicyRule], context: Dict[str, Any]) -> List[Dict[str, Any]]:
        return PolicyEngine.evaluate_policies(rules, context)
