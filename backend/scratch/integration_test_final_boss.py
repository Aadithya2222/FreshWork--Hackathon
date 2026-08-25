import urllib.request
import json
import time

BASE_URL = "http://localhost:8000"

def test_final_boss():
    print("==================================================")
    print("ACTIONMESH MVP - ADVANCED CONTROL PLANE E2E TEST")
    print("==================================================")

    # 1. Login as Employee
    print("\n[Step 1] Authenticating Employee account...")
    login_url = f"{BASE_URL}/auth/login"
    emp_payload = {"username": "employee", "password": "employee123"}
    
    req = urllib.request.Request(login_url, method="POST")
    req.add_header('Content-Type', 'application/json')
    with urllib.request.urlopen(req, data=json.dumps(emp_payload).encode('utf-8')) as response:
        res = json.loads(response.read().decode('utf-8'))
        emp_token = res.get("token")
        print(f"Success! Role: {res.get('role')} | Token: {emp_token}")

    # 2. Submit Multi-Intent Query
    print("\n[Step 2] Submitting multi-intent request (Laptop broken + VPN access)...")
    query_url = f"{BASE_URL}/agent/query?token={emp_token}"
    query_payload = {"employee_id": "EMP001", "message": "My laptop is broken and I also need VPN access."}
    
    req = urllib.request.Request(query_url, method="POST")
    req.add_header('Content-Type', 'application/json')
    with urllib.request.urlopen(req, data=json.dumps(query_payload).encode('utf-8')) as response:
        res = json.loads(response.read().decode('utf-8'))
        req_id = res.get("request_id")
        parent_status = res.get("status")
        print(f"Request Created: {req_id}")
        print(f"Initial Parent Status: {parent_status}")
        assert parent_status == "PARTIALLY_COMPLETED", f"Expected PARTIALLY_COMPLETED but got {parent_status}"

    # 3. Check Subtasks
    print("\n[Step 3] Fetching decomposed subtasks...")
    subtasks_url = f"{BASE_URL}/requests/{req_id}/subtasks"
    req = urllib.request.Request(subtasks_url, method="GET")
    with urllib.request.urlopen(req) as response:
        subtasks = json.loads(response.read().decode('utf-8'))
        print(f"Found {len(subtasks)} subtask branches:")
        for s in subtasks:
            print(f"- Branch: {s['intent']} | Agent: {s['agent_name']} | Status: {s['status']}")
        
        # Verify branches
        intents = [s["intent"] for s in subtasks]
        assert "IT Support" in intents, "IT Support branch missing"
        assert "Access Management" in intents, "Access Management branch missing"

    # 4. Login as Admin
    print("\n[Step 4] Authenticating Admin account...")
    admin_payload = {"username": "admin", "password": "admin123"}
    req = urllib.request.Request(login_url, method="POST")
    req.add_header('Content-Type', 'application/json')
    with urllib.request.urlopen(req, data=json.dumps(admin_payload).encode('utf-8')) as response:
        res = json.loads(response.read().decode('utf-8'))
        admin_token = res.get("token")
        print(f"Success! Role: {res.get('role')} | Token: {admin_token}")

    # 5. Fetch Approvals Queue & Approve
    print("\n[Step 5] Resolving Pending VPN approval request in queue...")
    appr_url = f"{BASE_URL}/admin/approvals"
    req = urllib.request.Request(appr_url, method="GET")
    with urllib.request.urlopen(req) as response:
        approvals = json.loads(response.read().decode('utf-8'))
        pending = [a for a in approvals if a["request_id"] == req_id and a["status"] == "pending"]
        assert len(pending) > 0, "No pending approval found for request"
        target_appr = pending[0]
        
        print(f"Approving Request ID {req_id} (Approval ID {target_appr['id']})...")
        approve_url = f"{BASE_URL}/approvals/{target_appr['id']}/approve"
        req_act = urllib.request.Request(approve_url, method="POST")
        with urllib.request.urlopen(req_act) as res_act:
            outcome = json.loads(res_act.read().decode('utf-8'))
            print(f"Approval resolution outcome: {outcome}")
            assert outcome.get("success") is True, "Approval execution failed"

    # 6. Verify Resumed State
    print("\n[Step 6] Verifying updated request status after administrative approval...")
    req_url = f"{BASE_URL}/requests/{req_id}"
    req = urllib.request.Request(req_url, method="GET")
    with urllib.request.urlopen(req) as response:
        res = json.loads(response.read().decode('utf-8'))
        final_status = res.get("status")
        print(f"Final Parent Status: {final_status}")
        assert final_status == "RESOLVED", f"Expected parent request to resolve to RESOLVED but got {final_status}"

    print("\n[Step 7] Checking final resumed subtask states...")
    req = urllib.request.Request(subtasks_url, method="GET")
    with urllib.request.urlopen(req) as response:
        subtasks = json.loads(response.read().decode('utf-8'))
        for s in subtasks:
            print(f"- Branch: {s['intent']} | Status: {s['status']}")
            assert s["status"] == "RESOLVED", f"Expected subtask to resolve but got {s['status']}"

    print("\nAll Advanced E2E Multi-Agent Workflows Verified Successfully!")

if __name__ == "__main__":
    test_final_boss()
