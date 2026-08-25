from typing import Optional
from sqlalchemy.orm import Session
from tools.action_tools import create_ticket

class ActionAgent:
    """
    Action Agent responsible for performing operations/workflows like ticket creation.
    """
    def __init__(self, db: Session):
        self.db = db

    def execute_create_ticket(
        self,
        ticket_number: str,
        employee_id: Optional[str],
        subject: str,
        description: str,
        category: Optional[str] = None,
        priority: Optional[str] = None,
        assigned_team: Optional[str] = None
    ):
        """
        Execute the create_ticket action skill and persist.
        """
        return create_ticket(
            db=self.db,
            ticket_number=ticket_number,
            employee_id=employee_id,
            subject=subject,
            description=description,
            category=category,
            priority=priority,
            assigned_team=assigned_team
        )
