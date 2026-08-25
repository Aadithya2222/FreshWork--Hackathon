from sqlalchemy.orm import Session
from tools.enterprise_tools import search_knowledge

class KnowledgeSkill:
    def __init__(self, db: Session):
        self.db = db

    def search(self, query: str):
        return search_knowledge(self.db, query)
