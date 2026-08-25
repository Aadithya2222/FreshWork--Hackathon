import os
import urllib.request
import json
from typing import Optional, Dict, Any
from sqlalchemy.orm import Session
from tools.action_tools import create_ticket as local_create_ticket

class FreshworksAdapter:
    def create_ticket(
        self,
        db: Session,
        ticket_number: str,
        employee_id: str,
        subject: str,
        description: str,
        category: Optional[str] = None,
        priority: Optional[str] = None,
        assigned_team: Optional[str] = None
    ) -> Dict[str, Any]:
        raise NotImplementedError

class RealFreshworksAdapter(FreshworksAdapter):
    """
    Real Freshworks API Adapter.
    Requires FRESHSERVICE_DOMAIN and FRESHSERVICE_API_KEY.
    """
    def __init__(self, domain: str, api_key: str):
        self.domain = domain
        self.api_key = api_key

    def create_ticket(
        self,
        db: Session,
        ticket_number: str,
        employee_id: str,
        subject: str,
        description: str,
        category: Optional[str] = None,
        priority: Optional[str] = None,
        assigned_team: Optional[str] = None
    ) -> Dict[str, Any]:
        # Freshservice V2 API Create Ticket endpoint
        url = f"https://{self.domain}/api/v2/tickets"
        
        # Freshworks standard priority mapping: Low (1), Medium (2), High (3), Urgent (4)
        priority_map = {"low": 1, "medium": 2, "high": 3, "urgent": 4}
        fw_priority = priority_map.get((priority or "").lower(), 2)

        payload = {
            "subject": subject,
            "description": description,
            "email": f"{employee_id}@actionmesh.com",  # Dummy mapping
            "priority": fw_priority,
            "status": 2,  # 2 represents Open
            "custom_fields": {
                "ticket_number": ticket_number,
                "category": category,
                "assigned_team": assigned_team
            }
        }

        req = urllib.request.Request(url, method="POST")
        req.add_header("Content-Type", "application/json")
        # Base64 encode credentials for Basic Auth
        import base64
        auth_str = f"{self.api_key}:X"
        encoded_auth = base64.b64encode(auth_str.encode('utf-8')).decode('utf-8')
        req.add_header("Authorization", f"Basic {encoded_auth}")

        try:
            with urllib.request.urlopen(req, data=json.dumps(payload).encode('utf-8')) as response:
                res_body = response.read().decode('utf-8')
                res_json = json.loads(res_body)
                ticket_data = res_json.get("ticket", {})
                return {
                    "success": True,
                    "mode": "Freshworks integration action",
                    "entity_type": "ticket",
                    "entity_id": str(ticket_data.get("id")),
                    "ticket_number": ticket_number,
                    "fw_status": ticket_data.get("status")
                }
        except Exception as e:
            # Fallback to local on connection failures or log errors
            return {
                "success": False,
                "mode": "Freshworks API Error",
                "error": str(e)
            }

class LocalActionAdapter(FreshworksAdapter):
    """
    Fallback local DB ticket adapter.
    """
    def create_ticket(
        self,
        db: Session,
        ticket_number: str,
        employee_id: str,
        subject: str,
        description: str,
        category: Optional[str] = None,
        priority: Optional[str] = None,
        assigned_team: Optional[str] = None
    ) -> Dict[str, Any]:
        ticket = local_create_ticket(
            db, ticket_number, employee_id, subject, description, category, priority, assigned_team
        )
        if not ticket:
            return {"success": False, "error": "Ticket already exists locally."}
        return {
            "success": True,
            "mode": "Local database action",
            "entity_type": "ticket",
            "entity_id": str(ticket.id),
            "ticket_number": ticket.ticket_number
        }

class FreshworksService:
    @staticmethod
    def get_adapter() -> FreshworksAdapter:
        domain = os.getenv("FRESHSERVICE_DOMAIN")
        api_key = os.getenv("FRESHSERVICE_API_KEY")
        if domain and api_key:
            return RealFreshworksAdapter(domain, api_key)
        return LocalActionAdapter()
