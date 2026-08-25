from typing import Optional
from sqlalchemy.orm import Session
from tools.action_tools import create_ticket, update_ticket, escalate_ticket, request_approval

class TicketSkill:
    def __init__(self, db: Session):
        self.db = db

    def create(
        self,
        ticket_number: str,
        employee_id: Optional[str],
        subject: str,
        description: str,
        category: Optional[str] = None,
        priority: Optional[str] = None,
        assigned_team: Optional[str] = None
    ):
        return create_ticket(
            self.db, ticket_number, employee_id, subject, description, category, priority, assigned_team
        )

    def update(
        self,
        ticket_id: int,
        status: Optional[str] = None,
        assigned_team: Optional[str] = None,
        priority: Optional[str] = None
    ):
        return update_ticket(self.db, ticket_id, status, assigned_team, priority)

    def escalate(self, ticket_id: int, new_priority: str, new_assigned_team: str):
        return escalate_ticket(self.db, ticket_id, new_priority, new_assigned_team)

    def request_approval(self, action: str, entity_type: str, entity_id: Optional[str], reason: str):
        return request_approval(self.db, action, entity_type, entity_id, reason)
