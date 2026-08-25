import os
import sys

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from database.connection import SessionLocal
from agents.orchestrator import Orchestrator

def debug():
    db = SessionLocal()
    try:
        print("Running Orchestrator directly to locate the error...")
        orchestrator = Orchestrator(db)
        result = orchestrator.process_query(
            employee_id="EMP001",
            message="My laptop is broken and I also need VPN access.",
            request_id="REQ-DEBUG-123"
        )
        print("Success! Outcome:")
        print(result)
    except Exception as e:
        print(f"Orchestration failed: {e}")
        import traceback
        traceback.print_exc()
    finally:
        db.close()

if __name__ == "__main__":
    debug()
