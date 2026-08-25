from typing import Optional
from sqlalchemy.orm import Session
from tools.enterprise_tools import write_audit_log

class AuditSkill:
    def __init__(self, db: Session):
        self.db = db

    def log(
        self,
        action: str,
        actor: Optional[str],
        entity_type: Optional[str],
        entity_id: Optional[str],
        details: Optional[str]
    ):
        return write_audit_log(self.db, action, actor, entity_type, entity_id, details)
