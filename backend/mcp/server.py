import sys
import json
from typing import Any, Dict, List
from sqlalchemy.orm import Session
from database.connection import SessionLocal

# Import existing tools/skills
from tools.enterprise_tools import (
    get_employee,
    get_employee_devices,
    search_policies,
    get_policy,
    get_policy_rules,
    get_sla_policy,
    search_knowledge,
)
from tools.action_tools import create_ticket, update_ticket, escalate_ticket, request_approval
from agents.handoff import HandoffEngine

class MCPServer:
    """
    Lightweight, standard-compliant MCP Server over stdio / JSON-RPC.
    Exposes ActionMesh reusable skills to external AI agents.
    """

    TOOLS = {
        "search_knowledge": {
            "description": "Search active enterprise knowledge across wiki, documents, and CRM logs.",
            "parameters": {"type": "object", "properties": {"query": {"type": "string"}}, "required": ["query"]}
        },
        "get_employee": {
            "description": "Retrieve employee profile using employee_id.",
            "parameters": {"type": "object", "properties": {"employee_id": {"type": "string"}}, "required": ["employee_id"]}
        },
        "get_employee_devices": {
            "description": "Retrieve active device status and warranties for an employee.",
            "parameters": {"type": "object", "properties": {"employee_id": {"type": "string"}}, "required": ["employee_id"]}
        },
        "search_policies": {
            "description": "Search company policy content match against a query term.",
            "parameters": {"type": "object", "properties": {"query": {"type": "string"}}, "required": ["query"]}
        },
        "get_policy": {
            "description": "Retrieve specific policy detail by its unique policy key.",
            "parameters": {"type": "object", "properties": {"policy_key": {"type": "string"}}, "required": ["policy_key"]}
        },
        "get_policy_rules": {
            "description": "Retrieve all evaluation rules for a specific policy ID.",
            "parameters": {"type": "object", "properties": {"policy_id": {"type": "integer"}}, "required": ["policy_id"]}
        },
        "get_sla_policy": {
            "description": "Retrieve resolution time targets for a priority level.",
            "parameters": {"type": "object", "properties": {"priority": {"type": "string"}}, "required": ["priority"]}
        },
        "create_ticket": {
            "description": "Create a service ticket and record to AuditLog.",
            "parameters": {
                "type": "object",
                "properties": {
                    "ticket_number": {"type": "string"},
                    "employee_id": {"type": "string"},
                    "subject": {"type": "string"},
                    "description": {"type": "string"},
                    "category": {"type": "string"},
                    "priority": {"type": "string"},
                    "assigned_team": {"type": "string"},
                },
                "required": ["ticket_number", "employee_id", "subject", "description"]
            }
        },
        "update_ticket": {
            "description": "Update ticket status, team, or priority in database.",
            "parameters": {
                "type": "object",
                "properties": {
                    "ticket_id": {"type": "integer"},
                    "status": {"type": "string"},
                    "assigned_team": {"type": "string"},
                    "priority": {"type": "string"},
                },
                "required": ["ticket_id"]
            }
        },
        "escalate_ticket": {
            "description": "Escalate ticket priority and route to escalation team.",
            "parameters": {
                "type": "object",
                "properties": {
                    "ticket_id": {"type": "integer"},
                    "new_priority": {"type": "string"},
                    "new_assigned_team": {"type": "string"},
                },
                "required": ["ticket_id", "new_priority", "new_assigned_team"]
            }
        },
        "request_approval": {
            "description": "Request human sign-off for a policy rule match.",
            "parameters": {
                "type": "object",
                "properties": {
                    "action": {"type": "string"},
                    "entity_type": {"type": "string"},
                    "entity_id": {"type": "string"},
                    "reason": {"type": "string"},
                },
                "required": ["action", "entity_type", "reason"]
            }
        },
        "handoff_agent": {
            "description": "Analyze message context to determine target specialist agent.",
            "parameters": {
                "type": "object",
                "properties": {
                    "message": {"type": "string"},
                    "policies": {"type": "array", "items": {"type": "object"}},
                    "knowledge_items": {"type": "array", "items": {"type": "object"}},
                },
                "required": ["message"]
            }
        }
    }

    def __init__(self):
        self.db: Session = SessionLocal()

    def list_tools(self) -> List[Dict[str, Any]]:
        return [
            {"name": name, "description": details["description"], "inputSchema": details["parameters"]}
            for name, details in self.TOOLS.items()
        ]

    def call_tool(self, name: str, arguments: Dict[str, Any]) -> Dict[str, Any]:
        if name not in self.TOOLS:
            return {"error": f"Tool '{name}' not found."}

        try:
            if name == "search_knowledge":
                res = search_knowledge(self.db, arguments["query"])
                return {"results": [{"id": k.id, "title": k.title, "content": k.content} for k in res]}

            elif name == "get_employee":
                emp = get_employee(self.db, arguments["employee_id"])
                if not emp:
                    return {"error": "Employee not found."}
                return {"employee": {"id": emp.id, "employee_id": emp.employee_id, "name": emp.name, "email": emp.email, "department": emp.department}}

            elif name == "get_employee_devices":
                devices = get_employee_devices(self.db, arguments["employee_id"])
                if not devices:
                    return {"results": []}
                return {"results": [{"id": d.id, "device_type": d.device_type, "model": d.model, "status": d.status, "warranty_status": d.warranty_status} for d in devices]}

            elif name == "search_policies":
                res = search_policies(self.db, arguments["query"])
                return {"results": [{"id": p.id, "policy_key": p.policy_key, "title": p.title, "content": p.content} for p in res]}

            elif name == "get_policy":
                p = get_policy(self.db, arguments["policy_key"])
                if not p:
                    return {"error": "Policy not found."}
                return {"policy": {"id": p.id, "policy_key": p.policy_key, "title": p.title, "content": p.content}}

            elif name == "get_policy_rules":
                rules = get_policy_rules(self.db, arguments["policy_id"])
                return {"rules": [{"id": r.id, "rule_key": r.rule_key, "operator": r.operator, "threshold_value": r.threshold_value, "action": r.action} for r in rules]}

            elif name == "get_sla_policy":
                sla = get_sla_policy(self.db, arguments["priority"])
                if not sla:
                    return {"error": "SLA policy not found."}
                return {"sla": {"id": sla.id, "name": sla.name, "priority": sla.priority, "first_response_minutes": sla.first_response_minutes, "resolution_minutes": sla.resolution_minutes}}

            elif name == "create_ticket":
                ticket = create_ticket(
                    self.db,
                    arguments["ticket_number"],
                    arguments["employee_id"],
                    arguments["subject"],
                    arguments["description"],
                    arguments.get("category"),
                    arguments.get("priority"),
                    arguments.get("assigned_team")
                )
                if not ticket:
                    return {"error": "Failed to create ticket / ticket already exists."}
                return {"success": True, "ticket_id": ticket.id, "ticket_number": ticket.ticket_number}

            elif name == "update_ticket":
                return update_ticket(
                    self.db,
                    arguments["ticket_id"],
                    arguments.get("status"),
                    arguments.get("assigned_team"),
                    arguments.get("priority")
                )

            elif name == "escalate_ticket":
                return escalate_ticket(
                    self.db,
                    arguments["ticket_id"],
                    arguments["new_priority"],
                    arguments["new_assigned_team"]
                )

            elif name == "request_approval":
                return request_approval(
                    self.db,
                    arguments["action"],
                    arguments["entity_type"],
                    arguments.get("entity_id"),
                    arguments["reason"]
                )

            elif name == "handoff_agent":
                return HandoffEngine.determine_routing(
                    arguments["message"],
                    arguments.get("policies", []),
                    arguments.get("knowledge_items", [])
                )

        except Exception as e:
            return {"error": str(e)}

        return {"error": "Method execution unhandled."}

    def run(self):
        """
        Run stdio loop listening for JSON-RPC messages.
        """
        for line in sys.stdin:
            try:
                request = json.loads(line.strip())
                method = request.get("method")
                req_id = request.get("id")

                if method == "tools/list":
                    response = {"jsonrpc": "2.0", "id": req_id, "result": self.list_tools()}
                elif method == "tools/call":
                    params = request.get("params", {})
                    name = params.get("name")
                    arguments = params.get("arguments", {})
                    res = self.call_tool(name, arguments)
                    response = {"jsonrpc": "2.0", "id": req_id, "result": res}
                else:
                    response = {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32601, "message": "Method not found"}}

                print(json.dumps(response))
                sys.stdout.flush()
            except Exception as e:
                err_resp = {"jsonrpc": "2.0", "error": {"code": -32700, "message": f"Parse error: {e}"}}
                print(json.dumps(err_resp))
                sys.stdout.flush()

if __name__ == "__main__":
    server = MCPServer()
    # If arguments are passed, allow quick command line testing, otherwise run stdio loop
    if len(sys.argv) > 1 and sys.argv[1] == "list":
        print(json.dumps(server.list_tools(), indent=2))
    else:
        server.run()
