from typing import List, Dict, Any
from sqlalchemy.orm import Session
from database.models import KnowledgeItem, Ticket

class KnowledgeSourceProvider:
    def fetch_knowledge(self, db: Session, query: str) -> List[Dict[str, Any]]:
        raise NotImplementedError

class WikiProvider(KnowledgeSourceProvider):
    def fetch_knowledge(self, db: Session, query: str) -> List[Dict[str, Any]]:
        from tools.enterprise_tools import search_knowledge
        items = search_knowledge(db, query)
        return [
            {
                "source_name": "Internal Wiki",
                "source_type": "wiki",
                "title": item.title,
                "content": item.content,
                "relevance_reason": "Matched database wiki content"
            }
            for item in items
        ]

class CRMProvider(KnowledgeSourceProvider):
    def fetch_knowledge(self, db: Session, query: str) -> List[Dict[str, Any]]:
        query_lower = query.lower()
        if "crm" in query_lower or "customer" in query_lower:
            return [
                {
                    "source_name": "CRM Accounts Log",
                    "source_type": "crm",
                    "title": "Customer Relationship Logs - EMP001",
                    "content": "Employee Alice Smith holds access permissions to Level 2 customer service dashboards in CRM.",
                    "relevance_reason": "Matched keyword 'crm' or 'customer'"
                }
            ]
        return []

class TicketProvider(KnowledgeSourceProvider):
    def fetch_knowledge(self, db: Session, query: str) -> List[Dict[str, Any]]:
        # Query resolved tickets matching keywords
        words = [w.strip() for w in query.split() if len(w.strip()) > 3]
        if not words:
            return []
        
        from sqlalchemy import or_
        conditions = []
        for word in words:
            term = f"%{word}%"
            conditions.append(Ticket.subject.ilike(term))
            conditions.append(Ticket.description.ilike(term))
        
        tkts = db.query(Ticket).filter(or_(*conditions)).limit(3).all()
        return [
            {
                "source_name": "Resolved Tickets History",
                "source_type": "tickets",
                "title": f"Previous ticket {t.ticket_number}",
                "content": f"Subject: {t.subject} | Status: {t.status} | Assigned: {t.assigned_team}",
                "relevance_reason": f"Matched previous incidents containing query keywords"
            }
            for t in tkts
        ]

class SlackProvider(KnowledgeSourceProvider):
    def fetch_knowledge(self, db: Session, query: str) -> List[Dict[str, Any]]:
        query_lower = query.lower()
        if "vpn" in query_lower or "pulse" in query_lower:
            return [
                {
                    "source_name": "#it-support Slack Channel",
                    "source_type": "slack",
                    "title": "Slack Message - dev_ops_helper (08-12-2025)",
                    "content": "Reminder: All VPN requests must point the Pulse client to profile vpn.actionmesh.com. Make sure to get manager approval.",
                    "relevance_reason": "Matched keyword 'vpn' or 'pulse'"
                }
            ]
        return []

class KnowledgeAgent:
    PROVIDERS = [
        WikiProvider(),
        CRMProvider(),
        TicketProvider(),
        SlackProvider()
    ]

    @classmethod
    def gather_all_knowledge(cls, db: Session, query: str) -> List[Dict[str, Any]]:
        results = []
        for provider in cls.PROVIDERS:
            try:
                results.extend(provider.fetch_knowledge(db, query))
            except Exception as e:
                print(f"Error fetching from provider {provider.__class__.__name__}: {e}")
        return results
