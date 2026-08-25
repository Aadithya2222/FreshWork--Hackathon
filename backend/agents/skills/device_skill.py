from sqlalchemy.orm import Session
from tools.enterprise_tools import get_employee_devices

class DeviceSkill:
    def __init__(self, db: Session):
        self.db = db

    def get_employee_devices(self, employee_id: str):
        return get_employee_devices(self.db, employee_id)
