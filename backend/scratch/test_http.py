import urllib.request
import json

def test_endpoint(url, data=None):
    req = urllib.request.Request(url)
    if data:
        req.add_header('Content-Type', 'application/json')
        jsondata = json.dumps(data).encode('utf-8')
    else:
        jsondata = None
        
    try:
        with urllib.request.urlopen(req, data=jsondata) as response:
            res = response.read().decode('utf-8')
            return json.loads(res)
    except Exception as e:
        print(f"Error calling {url}: {e}")
        return None

def main():
    print("Testing /health...")
    health = test_endpoint("http://localhost:8000/health")
    print(f"Health: {health}")
    
    print("\nTesting POST /data/knowledge...")
    knowledge_payload = {
        "source_type": "documentation",
        "source_name": "Developer Docs",
        "title": "VPN Setup Manual",
        "content": "To configure VPN access, use the pulse secure client with profile vpn.actionmesh.com.",
        "category": "Network",
        "external_id": "KNOW-VPN-01",
        "metadata_json": None
    }
    post_res = test_endpoint("http://localhost:8000/data/knowledge", data=knowledge_payload)
    print(f"POST Response: {post_res}")

    print("\nTesting /agent/query with 'VPN'...")
    query_payload = {
        "employee_id": "EMP001",
        "message": "VPN"
    }
    agent_res = test_endpoint("http://localhost:8000/agent/query", data=query_payload)
    import pprint
    pprint.pprint(agent_res)

if __name__ == "__main__":
    main()
