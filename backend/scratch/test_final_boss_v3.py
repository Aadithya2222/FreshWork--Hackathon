import urllib.request
import json
import time

BASE_URL = "http://localhost:8000"

def test_final_boss_v3():
    print("==================================================")
    print("ACTIONMESH MVP - TRACK 2 CONTROL PLANE E2E TEST")
    print("==================================================")

    # 1. Register a New User
    print("\n[Step 1] Registering a new Employee account...")
    reg_url = f"{BASE_URL}/auth/register"
    reg_username = f"evaluator_{int(time.time())}"
    reg_payload = {
        "username": reg_username,
        "password": "eval_password_123",
        "name": "Jane Evaluator",
        "email": "jane.eval@actionmesh.com",
        "department": "Engineering",
        "role": "Quality Engineer"
    }

    req = urllib.request.Request(reg_url, method="POST")
    req.add_header('Content-Type', 'application/json')
    with urllib.request.urlopen(req, data=json.dumps(reg_payload).encode('utf-8')) as response:
        res = json.loads(response.read().decode('utf-8'))
        emp_id = res.get("employee_id")
        print(f"Success! Registered: {res.get('username')} with Employee ID: {emp_id}")

    # 2. Login as the newly created user
    print("\n[Step 2] Authenticating new user account...")
    login_url = f"{BASE_URL}/auth/login"
    login_payload = {"username": reg_username, "password": "eval_password_123"}
    req = urllib.request.Request(login_url, method="POST")
    req.add_header('Content-Type', 'application/json')
    with urllib.request.urlopen(req, data=json.dumps(login_payload).encode('utf-8')) as response:
        res = json.loads(response.read().decode('utf-8'))
        emp_token = res.get("token")
        print(f"Success! Role: {res.get('role')} | Token: {emp_token}")

    # 3. Submit Multi-Intent Request
    print("\n[Step 3] Submitting multi-intent request (Laptop broken + VPN access)...")
    query_url = f"{BASE_URL}/agent/query?token={emp_token}"
    query_payload = {"employee_id": emp_id, "message": "My laptop is broken and I also need VPN access."}
    req = urllib.request.Request(query_url, method="POST")
    req.add_header('Content-Type', 'application/json')
    with urllib.request.urlopen(req, data=json.dumps(query_payload).encode('utf-8')) as response:
        res = json.loads(response.read().decode('utf-8'))
        req_id = res.get("request_id")
        parent_status = res.get("status")
        print(f"Request Created: {req_id}")
        print(f"Initial Status: {parent_status}")
        assert parent_status == "PARTIALLY_COMPLETED"

    # 4. Check Trace Logs (Verify Knowledge sources & Handoff context)
    print("\n[Step 4] Checking trace events for dynamic multi-source knowledge and handoffs...")
    trace_url = f"{BASE_URL}/requests/{req_id}/trace"
    req = urllib.request.Request(trace_url, method="GET")
    with urllib.request.urlopen(req) as response:
        traces = json.loads(response.read().decode('utf-8'))
        types = [t["event_type"] for t in traces]
        
        # Verify knowledge retrieval event
        assert "KNOWLEDGE_RETRIEVED" in types, "Knowledge retrieval trace missing"
        know_evt = [t for t in traces if t["event_type"] == "KNOWLEDGE_RETRIEVED"][0]
        print(f"- Knowledge Event: {know_evt['description']}")
        assert "Internal Wiki" in know_evt["description"], "Wiki source description missing"
        assert "Slack" in know_evt["description"], "Slack source description missing"

        # Verify handoff event
        assert "HANDOFF_STARTED" in types, "Handoff trace missing"
        handoff_evt = [t for t in traces if t["event_type"] == "HANDOFF_STARTED"][0]
        print(f"- Handoff Event: {handoff_evt['description']}")
        assert "retrieved_knowledge_count" in handoff_evt["description"], "Handoff context missing knowledge details"

    # 5. Login as Admin
    print("\n[Step 5] Authenticating Admin account...")
    admin_payload = {"username": "admin", "password": "admin123"}
    req = urllib.request.Request(login_url, method="POST")
    req.add_header('Content-Type', 'application/json')
    with urllib.request.urlopen(req, data=json.dumps(admin_payload).encode('utf-8')) as response:
        res = json.loads(response.read().decode('utf-8'))
        admin_token = res.get("token")
        print(f"Success! Token: {admin_token}")

    # 6. Retrieve approvals and resolve
    print("\n[Step 6] Approving request...")
    appr_url = f"{BASE_URL}/admin/approvals"
    req = urllib.request.Request(appr_url, method="GET")
    with urllib.request.urlopen(req) as response:
        approvals = json.loads(response.read().decode('utf-8'))
        pending = [a for a in approvals if a["request_id"] == req_id and a["status"] == "pending"]
        assert len(pending) > 0, "No pending approval found for request"
        target_appr = pending[0]
        
        approve_url = f"{BASE_URL}/approvals/{target_appr['id']}/approve"
        req_act = urllib.request.Request(approve_url, method="POST")
        with urllib.request.urlopen(req_act) as res_act:
            outcome = json.loads(res_act.read().decode('utf-8'))
            print(f"Approval resolution outcome: {outcome}")
            assert outcome.get("success") is True

    # 7. Verify Completed State
    print("\n[Step 7] Confirming final resolved request state...")
    req_url = f"{BASE_URL}/requests/{req_id}"
    req = urllib.request.Request(req_url, method="GET")
    with urllib.request.urlopen(req) as response:
        res = json.loads(response.read().decode('utf-8'))
        print(f"Final Request Status: {res.get('status')}")
        assert res.get("status") == "RESOLVED"

    print("\nAll advanced registration, handoff, and multi-source knowledge flows verified successfully!")

if __name__ == "__main__":
    test_final_boss_v3()
