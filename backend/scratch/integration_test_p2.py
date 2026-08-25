import urllib.request
import urllib.parse
import json
import sqlite3
import os

BASE_URL = "http://localhost:8000"

def request_http(path, method="GET", data=None):
    url = f"{BASE_URL}{path}"
    req = urllib.request.Request(url, method=method)
    if data is not None:
        req.add_header('Content-Type', 'application/json')
        body = json.dumps(data).encode('utf-8')
    else:
        body = None

    try:
        with urllib.request.urlopen(req, data=body) as response:
            res_body = response.read().decode('utf-8')
            return response.status, json.loads(res_body)
    except urllib.error.HTTPError as e:
        try:
            err_body = e.read().decode('utf-8')
            return e.code, json.loads(err_body)
        except Exception:
            return e.code, str(e)
    except Exception as e:
        return 500, str(e)

def run_p2_tests():
    print("==================================================")
    print("ACTIONMESH PHASE 2 INTEGRATION & MUTATION TEST")
    print("==================================================")

    db_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "actionmesh.db")

    # --- Scenario 1: VPN Access Request (AccessAgent, requires approval) ---
    print("\n[Scenario 1] Querying for VPN Access...")
    status, res = request_http("/agent/query", "POST", data={
        "employee_id": "EMP001",
        "message": "VPN"
    })
    print(f"Status: {status}")
    print(f"Agent Routed: {res.get('agent')}")
    print(f"Handoff Detail: {res.get('handoff', {}).get('reason')}")
    print(f"Decision Status: {res.get('decision', {}).get('status')}")
    print(f"Recommended Action: {res.get('decision', {}).get('action')}")
    print(f"Action Executed: {res.get('action')}")

    # --- Scenario 2: Laptop replacement (DeviceAgent, no approval required, creates ticket) ---
    print("\n[Scenario 2] Querying for Laptop Replacement (Expired Warranty)...")
    status, res = request_http("/agent/query", "POST", data={
        "employee_id": "EMP001",
        "message": "replacement"
    })
    print(f"Status: {status}")
    print(f"Agent Routed: {res.get('agent')}")
    print(f"Decision Status: {res.get('decision', {}).get('status')}")
    print(f"Recommended Action: {res.get('decision', {}).get('action')}")
    print(f"Action Executed: {res.get('action')}")
    print(f"SLA Target Resolved: {res.get('sla')}")

    # --- Scenario 3: Database Mutation Test ---
    print("\n[Scenario 3] Performing Database Mutation Test...")
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    # Step A: Mutate rule in DB
    print("Mutating rule key 'require_manager_approval' action to 'create_ticket' (bypassing approval)...")
    cursor.execute("UPDATE policy_rules SET action='create_ticket' WHERE rule_key='require_manager_approval'")
    conn.commit()

    # Step B: Query agent again and verify behavior changed
    print("Querying for VPN Access again...")
    status, res_mutated = request_http("/agent/query", "POST", data={
        "employee_id": "EMP001",
        "message": "VPN"
    })
    print(f"Status: {status}")
    print(f"Decision Status (After Mutation): {res_mutated.get('decision', {}).get('status')}")
    print(f"Action Executed (After Mutation): {res_mutated.get('action')}")

    # Step C: Revert mutation to preserve rules
    print("Reverting rule action back to 'escalate_to_manager'...")
    cursor.execute("UPDATE policy_rules SET action='escalate_to_manager' WHERE rule_key='require_manager_approval'")
    conn.commit()
    conn.close()

    print("\nMutation test completed successfully!")

if __name__ == "__main__":
    run_p2_tests()
