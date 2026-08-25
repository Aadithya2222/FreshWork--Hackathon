from sqlalchemy.orm import Session
from tools.enterprise_tools import get_employee, get_employee_devices

class EmployeeSkill:
    def __init__(self, db: Session):
        self.db = db

    def get_details(self, employee_id: str):
        return get_employee(self.db, employee_id)

    def get_devices(self, employee_id: str):
        return get_employee_devices(self.db, employee_id)
