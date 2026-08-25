from sqlalchemy.orm import Session
from tools.enterprise_tools import search_knowledge, get_policy, get_policy_rules

class KnowledgeAgent:
    """
    Knowledge Agent responsible for retrieving company policies, rules, and general knowledge.
    """
    def __init__(self, db: Session):
        self.db = db

    def search_knowledge_base(self, query: str):
        """
        Search active company knowledge.
        """
        return search_knowledge(self.db, query)

    def retrieve_policy(self, policy_key: str):
        """
        Retrieve a specific policy by key.
        """
        return get_policy(self.db, policy_key)

    def retrieve_policy_rules(self, policy_id: int):
        """
        Retrieve all rules associated with a specific policy.
        """
        return get_policy_rules(self.db, policy_id)
