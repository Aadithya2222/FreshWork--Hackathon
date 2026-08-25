import os
import sys

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.append(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'venv'))

from fastapi.testclient import TestClient
from main import app

def test():
    client = TestClient(app)
    print("Logging in...")
    resp = client.post("/auth/login", json={"username": "employee", "password": "employee123"})
    print("Login response:", resp.json())
    token = resp.json()["token"]
    
    print("\nSending query to agent...")
    try:
        resp_query = client.post(f"/agent/query?token={token}", json={
            "employee_id": "EMP001",
            "message": "My laptop is broken and I also need VPN access."
        })
        print(f"Query status: {resp_query.status_code}")
        print(f"Query response: {resp_query.text}")
    except Exception as e:
        print(f"Failed with exception: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    test()
