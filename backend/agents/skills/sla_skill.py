from sqlalchemy.orm import Session
from tools.sla_tools import get_sla_targets

class SLASkill:
    def __init__(self, db: Session):
        self.db = db

    def resolve_sla(self, priority: str):
        return get_sla_targets(self.db, priority)
