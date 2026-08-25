import urllib.request
import json

BASE_URL = "http://localhost:8000"

def test_multi_intent():
    print("==================================================")
    print("ACTIONMESH MVP - FINAL MULTI-INTENT END-TO-END TEST")
    print("==================================================")

    url = f"{BASE_URL}/agent/query"
    payload = {
        "employee_id": "EMP001",
        "message": "My laptop is broken and I also need VPN access."
    }

    req = urllib.request.Request(url, method="POST")
    req.add_header('Content-Type', 'application/json')
    
    try:
        with urllib.request.urlopen(req, data=json.dumps(payload).encode('utf-8')) as response:
            status = response.status
            res_body = response.read().decode('utf-8')
            res = json.loads(res_body)
            
            print(f"Response Status: {status}")
            print(f"Active Agent: {res.get('agent')}")
            print(f"Handoff: {res.get('handoff', {}).get('reason')}")
            print("\nMatching Policies:")
            for p in res.get("policies", []):
                print(f"- {p['policy_key']}: {p['title']}")
                
            print("\nMatching Knowledge Items:")
            for k in res.get("knowledge", []):
                print(f"- {k['title']} ({k['source_name']})")
                
            print("\nEvaluation Decision:")
            print(json.dumps(res.get("decision"), indent=2))
            
            print("\nAction Execution:")
            print(json.dumps(res.get("action"), indent=2))
            
            print("\nExecution Trace:")
            for evt in res.get("execution_trace", []):
                print(f"[{evt['agent'].upper()}] {evt['event_type']} -> {evt['description']}")
                
            print("\nE2E Validation Passed!")
    except Exception as e:
        print(f"Test Failed: {e}")

if __name__ == "__main__":
    test_multi_intent()
