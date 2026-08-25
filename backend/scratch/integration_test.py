import urllib.request
import urllib.parse
import json
import sqlite3
import os

BASE_URL = "http://localhost:8000"

def request_http(path, method="GET", data=None, params=None):
    url = f"{BASE_URL}{path}"
    if params:
        url += "?" + urllib.parse.urlencode(params)
        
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

def run_integration_test():
    results = {}

    print("==================================================")
    print("ACTIONMESH SYSTEM INTEGRATION TEST")
    print("==================================================")

    # 1. Create a policy
    print("\n[Step 1] Creating a Policy...")
    policy_data = {
        "policy_key": "POL-VPN-ACCESS",
        "title": "VPN Access and Approval Policy",
        "category": "Access Management",
        "content": "All VPN access requests require explicit manager approval. VPN access must adhere to the POL-VPN-ACCESS guidelines.",
        "source": "Security Handbook",
        "version": "1.0",
        "active": True
    }
    status, body = request_http("/data/policies", "POST", data=policy_data)
    print(f"Status: {status}")
    print(f"Body: {body}")
    results["create_policy"] = (status, body)
    
    policy_id = None
    if status == 200:
        policy_id = body.get("policy_id")
    elif status == 409:
        print("Policy already exists. Fetching existing policy ID...")
        get_status, get_body = request_http(f"/data/policies/{policy_data['policy_key']}")
        if get_status == 200:
            policy_id = get_body.get("id")
            print(f"Retrieved existing policy ID: {policy_id}")

    if not policy_id:
        print("Failed to create or retrieve policy. Aborting remaining tests.")
        return

    # 2. Create a policy rule
    print("\n[Step 2] Creating a Policy Rule...")
    rule_data = {
        "policy_id": policy_id,
        "rule_key": "require_manager_approval",
        "operator": "==",
        "threshold_value": 1.0,
        "unit": "bool",
        "action": "escalate_to_manager",
        "description": "If user requests VPN access, escalate to manager for approval."
    }
    status, body = request_http("/data/policy-rules", "POST", data=rule_data)
    print(f"Status: {status}")
    print(f"Body: {body}")
    results["create_rule"] = (status, body)

    # 3. Create an SLA policy
    print("\n[Step 3] Creating an SLA Policy...")
    sla_data = {
        "name": "Access Request SLA",
        "priority": "Medium",
        "first_response_minutes": 120,
        "resolution_minutes": 480,
        "escalation_enabled": True,
        "active": True
    }
    status, body = request_http("/data/sla-policies", "POST", data=sla_data)
    print(f"Status: {status}")
    print(f"Body: {body}")
    results["create_sla"] = (status, body)

    # 4. Create a Knowledge Item
    print("\n[Step 4] Creating a Knowledge Item...")
    knowledge_data = {
        "source_type": "wiki",
        "source_name": "IT Wiki",
        "title": "Configuring Company VPN",
        "content": "To set up VPN, submit a request which triggers rules in POL-VPN-ACCESS policy. You will need your employee manager's approval.",
        "category": "Access Management",
        "external_id": "WIKI-VPN-02",
        "metadata_json": None
    }
    status, body = request_http("/data/knowledge", "POST", data=knowledge_data)
    print(f"Status: {status}")
    print(f"Body: {body}")
    results["create_knowledge"] = (status, body)

    # 5. Query /agent/query
    print("\n[Step 5] Querying agent for 'VPN'...")
    query_payload = {
        "employee_id": "EMP001",
        "message": "VPN"
    }
    status, body = request_http("/agent/query", "POST", data=query_payload)
    print(f"Status: {status}")
    print(f"Body:\n{json.dumps(body, indent=2)}")
    results["agent_query"] = (status, body)

    # 6. Test ticket creation
    print("\n[Step 6] Test ticket creation through actions API...")
    import time
    ticket_num = f"TKT-VPN-{int(time.time())}"
    ticket_params = {
        "ticket_number": ticket_num,
        "employee_id": "EMP001",
        "subject": "Request for VPN Access",
        "description": "Please grant VPN access for remote work.",
        "category": "Access Management",
        "priority": "Medium",
        "assigned_team": "IT Security"
    }
    status, body = request_http("/actions/tickets", "POST", params=ticket_params)
    print(f"Status: {status}")
    print(f"Body: {body}")
    results["create_ticket"] = (status, body)

    # 7. Verify ticket and AuditLog persistence in the SQLite DB
    print("\n[Step 7] Checking SQLite database persistence...")
    db_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "actionmesh.db")
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    # Query ticket
    cursor.execute(f"SELECT id, ticket_number, subject, status FROM tickets WHERE ticket_number='{ticket_num}'")
    ticket_row = cursor.fetchone()
    print(f"Database Ticket Query Result: {ticket_row}")
    results["db_ticket_persisted"] = ticket_row is not None

    # Query audit logs
    cursor.execute("SELECT id, action, actor, entity_type, entity_id, details FROM audit_logs ORDER BY id DESC LIMIT 1")
    audit_row = cursor.fetchone()
    print(f"Database AuditLog Query Result: {audit_row}")
    results["db_audit_persisted"] = audit_row is not None

    conn.close()

if __name__ == "__main__":
    run_integration_test()
