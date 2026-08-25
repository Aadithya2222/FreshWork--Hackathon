from sqlalchemy.orm import Session
from tools.enterprise_tools import get_policy, get_policy_rules, search_policies

class PolicySkill:
    def __init__(self, db: Session):
        self.db = db

    def get_policy_by_key(self, policy_key: str):
        return get_policy(self.db, policy_key)

    def get_rules(self, policy_id: int):
        return get_policy_rules(self.db, policy_id)

    def search_policies(self, query: str):
        return search_policies(self.db, query)
