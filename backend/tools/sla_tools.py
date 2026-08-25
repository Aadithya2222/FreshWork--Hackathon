from typing import Optional, Dict, Any
from sqlalchemy.orm import Session
from tools.enterprise_tools import get_sla_policy

def get_sla_targets(db: Session, priority: str) -> Optional[Dict[str, Any]]:
    """
    Retrieve SLA target configurations from the database.
    """
    sla = get_sla_policy(db, priority)
    if not sla:
        return None
    return {
        "sla_policy_id": sla.id,
        "name": sla.name,
        "priority": sla.priority,
        "first_response_minutes": sla.first_response_minutes,
        "resolution_minutes": sla.resolution_minutes,
        "escalation_enabled": sla.escalation_enabled
    }
