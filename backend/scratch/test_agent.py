import os
import sys

# Add backend directory to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from database.connection import SessionLocal
from agents.orchestrator import Orchestrator

def main():
    db = SessionLocal()
    try:
        orchestrator = Orchestrator(db)
        print("Testing agent query processing...")
        result = orchestrator.process_query(
            employee_id="EMP001",
            message="replacement"
        )
        import pprint
        pprint.pprint(result)
        print("Test passed successfully!")
    except Exception as e:
        print(f"Error executing test: {e}")
        import traceback
        traceback.print_exc()
    finally:
        db.close()

if __name__ == "__main__":
    main()
