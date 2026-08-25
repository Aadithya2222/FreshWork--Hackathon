import urllib.request
import json

BASE_URL = "http://localhost:8000"

def test_p3_flows():
    print("==================================================")
    print("ACTIONMESH MVP - FINAL PRODUCTIZATION TEST SUITE")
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

    # 2. Query as Employee
    print("\n[Step 2] Sending query as Employee (triggers request/trace DB logging)...")
    query_url = f"{BASE_URL}/agent/query?token={emp_token}"
    query_payload = {"employee_id": "EMP001", "message": "My laptop is broken and I also need VPN access."}
    
    req = urllib.request.Request(query_url, method="POST")
    req.add_header('Content-Type', 'application/json')
    with urllib.request.urlopen(req, data=json.dumps(query_payload).encode('utf-8')) as response:
        res = json.loads(response.read().decode('utf-8'))
        req_id = res.get("request_id")
        print(f"Request Created: {req_id}")
        print(f"Orchestration Outcome: {res.get('decision', {}).get('reason')}")

    # 3. Retrieve employee requests history
    print("\n[Step 3] Fetching Employee historical request logs...")
    history_url = f"{BASE_URL}/me/requests?token={emp_token}"
    req = urllib.request.Request(history_url, method="GET")
    with urllib.request.urlopen(req) as response:
        res = json.loads(response.read().decode('utf-8'))
        print(f"Found {len(res)} total requests in history.")
        assert len(res) > 0, "No requests found in history"

    # 4. Login as Admin
    print("\n[Step 4] Authenticating Admin account...")
    admin_payload = {"username": "admin", "password": "admin123"}
    req = urllib.request.Request(login_url, method="POST")
    req.add_header('Content-Type', 'application/json')
    with urllib.request.urlopen(req, data=json.dumps(admin_payload).encode('utf-8')) as response:
        res = json.loads(response.read().decode('utf-8'))
        admin_token = res.get("token")
        print(f"Success! Role: {res.get('role')} | Token: {admin_token}")

    # 5. Fetch Admin dashboard metrics
    print("\n[Step 5] Fetching Admin dashboard operational statistics...")
    dash_url = f"{BASE_URL}/admin/dashboard"
    req = urllib.request.Request(dash_url, method="GET")
    with urllib.request.urlopen(req) as response:
        res = json.loads(response.read().decode('utf-8'))
        print("Database Metrics:")
        print(json.dumps(res, indent=2))
        assert res.get("total_requests") > 0, "Dashboard requests count is zero"

    # 6. Approvals Queue Management
    print("\n[Step 6] Loading Access approvals queue...")
    appr_url = f"{BASE_URL}/admin/approvals"
    req = urllib.request.Request(appr_url, method="GET")
    with urllib.request.urlopen(req) as response:
        approvals = json.loads(response.read().decode('utf-8'))
        print(f"Found {len(approvals)} approvals in queue.")
        if len(approvals) > 0:
            pending = [a for a in approvals if a["status"] == "pending"]
            if len(pending) > 0:
                target_appr = pending[0]
                print(f"Resolving Approval ID {target_appr['id']} -> APPROVED...")
                resolve_url = f"{BASE_URL}/approvals/{target_appr['id']}/approve"
                req_act = urllib.request.Request(resolve_url, method="POST")
                with urllib.request.urlopen(req_act) as res_act:
                    outcome = json.loads(res_act.read().decode('utf-8'))
                    print(f"Approval update outcome: {outcome}")

    print("\nAll Productization E2E Flows Verified Successfully!")

if __name__ == "__main__":
    test_p3_flows()
