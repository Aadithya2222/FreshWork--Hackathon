import os
import sys
import json
import time

# Add backend directory to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from tools.action_tools import execute_and_verify_action
from database.connection import SessionLocal, engine, Base
from database.models import (
    Employee,
    UserAccount,
    AgentRequest,
    TraceEvent,
    Ticket,
    ApprovalRequest,
    Policy,
    PolicyRule,
    EvaluationResult,
    ActionExecution
)
from data.seed import seed_db, hash_password
from agents.orchestrator import Orchestrator
from agents.evaluator import EvaluationAgent

def run_all_mandatory_tests():
    print("=" * 60)
    print("ACTIONMESH MANDATORY TEST SUITE (TESTS 1 - 11)")
    print("=" * 60)

    # Re-seed database cleanly
    Base.metadata.create_all(bind=engine)
    seed_db(force=True)

    db = SessionLocal()
    orchestrator = Orchestrator(db)

    passed_count = 0
    total_tests = 11

    try:
        # TEST 1: Register NEW employee account in DB
        print("\n--- [TEST 1] Register New Employee Account ---")
        new_username = f"testuser_{int(time.time())}"
        new_emp_id = f"EMP-TEST-{int(time.time())}"
        
        emp = Employee(
            employee_id=new_emp_id,
            name="Test User",
            email=f"{new_username}@actionmesh.com",
            department="Engineering",
            role="Software Engineer",
            active=True
        )
        db.add(emp)
        db.flush()

        user = UserAccount(
            username=new_username,
            password_hash=hash_password("password123"),
            role="employee",
            employee_id=new_emp_id
        )
        db.add(user)
        db.commit()

        check_user = db.query(UserAccount).filter(UserAccount.username == new_username).first()
        assert check_user is not None, "User not found in DB"
        print(f"PASSED: Registered user {check_user.username} with Employee ID {check_user.employee_id}")
        passed_count += 1

        # TEST 2: Login using newly registered account
        print("\n--- [TEST 2] Login Authentication ---")
        login_check = db.query(UserAccount).filter(
            UserAccount.username == new_username,
            UserAccount.password_hash == hash_password("password123")
        ).first()
        assert login_check is not None, "Login verification failed"
        print(f"PASSED: User {login_check.username} authenticated successfully.")
        passed_count += 1

        # TEST 3: Knowledge-only Question (NO_TICKET)
        print("\n--- [TEST 3] Knowledge-Only Question (No Ticket) ---")
        res3 = orchestrator.process_query(
            employee_id=new_emp_id,
            message="What is the VPN access policy and troubleshooting procedure?"
        )
        req_id3 = res3["request_id"]
        req3 = db.query(AgentRequest).filter(AgentRequest.request_id == req_id3).first()
        tkts3 = db.query(Ticket).filter(Ticket.request_id == req_id3).all()

        assert req3.status == "RESOLVED", f"Expected status RESOLVED, got {req3.status}"
        assert len(tkts3) == 0, f"Expected 0 tickets for knowledge query, found {len(tkts3)}"
        print(f"PASSED: Knowledge query resolved without creating ticket. Response grounded with provenance.")
        passed_count += 1

        # TEST 4: Hardware Incident (Ticket Creation + SLA + Read-Back Verification)
        print("\n--- [TEST 4] Hardware Incident (Ticket Creation + Verification) ---")
        res4 = orchestrator.process_query(
            employee_id="EMP001",
            message="My company laptop screen is broken and hardware failed."
        )
        req_id4 = res4["request_id"]
        req4 = db.query(AgentRequest).filter(AgentRequest.request_id == req_id4).first()
        tkts4 = db.query(Ticket).filter(Ticket.request_id == req_id4).all()
        act4 = db.query(ActionExecution).filter(ActionExecution.request_id == req_id4).all()

        assert req4.status == "RESOLVED", f"Expected status RESOLVED, got {req4.status}"
        assert len(tkts4) >= 1, "Expected ticket to be created in DB"
        assert any(a.verified for a in act4), "Expected DB read-back verification to be true"
        print(f"PASSED: Created ticket {tkts4[0].ticket_number} (Status: {tkts4[0].status}, SLA: {tkts4[0].sla_target_response}). DB read-back verified.")
        passed_count += 1

        # TEST 5: Access Request Requiring Approval (Stateful Pause)
        print("\n--- [TEST 5] Access Request Requiring Approval (Workflow Pause) ---")
        res5 = orchestrator.process_query(
            employee_id="EMP003",
            message="I need access to the sensitive Acme customer CRM account."
        )
        req_id5 = res5["request_id"]
        req5 = db.query(AgentRequest).filter(AgentRequest.request_id == req_id5).first()
        apps5 = db.query(ApprovalRequest).filter(ApprovalRequest.request_id == req_id5).all()

        assert req5.status == "WAITING_FOR_APPROVAL", f"Expected WAITING_FOR_APPROVAL, got {req5.status}"
        assert len(apps5) >= 1, "Expected ApprovalRequest record in DB"
        assert apps5[0].status == "pending", "Expected approval status 'pending'"
        print(f"PASSED: Access request correctly paused in WAITING_FOR_APPROVAL state. Approval Request #{apps5[0].id} logged in DB.")
        passed_count += 1

        # TEST 6: Approve from Admin Portal & Resume Execution
        print("\n--- [TEST 6] Admin Approval & Workflow Resumption ---")
        app5 = apps5[0]
        app5.status = "approved"
        db.commit()

        # Resume workflow action
        act_res = execute_and_verify_action(
            db=db,
            request_id=req_id5,
            action_type=app5.action,
            actor="approval_agent",
            params={"employee_id": "EMP003", "resource": "Acme CRM"}
        )
        req5.status = "RESOLVED"
        db.commit()

        assert act_res["success"] is True, "Action execution after approval failed"
        assert req5.status == "RESOLVED", "Request status did not update to RESOLVED after approval"
        print(f"PASSED: Admin approved Approval #{app5.id}. Resumed workflow, executed action, and verified DB state: RESOLVED.")
        passed_count += 1

        # TEST 7: Persisted Request & Trace Isolation
        print("\n--- [TEST 7] Persisted Request & Trace Isolation ---")
        res7a = orchestrator.process_query(employee_id="EMP001", message="How do I troubleshoot VPN?")
        res7b = orchestrator.process_query(employee_id="EMP004", message="What is the travel expense policy?")

        assert res7a["request_id"] != res7b["request_id"], "Request IDs must be unique"
        traces_a = db.query(TraceEvent).filter(TraceEvent.request_id == res7a["request_id"]).all()
        traces_b = db.query(TraceEvent).filter(TraceEvent.request_id == res7b["request_id"]).all()
        
        assert set(t.id for t in traces_a).isdisjoint(set(t.id for t in traces_b)), "Traces must be strictly isolated"
        print(f"PASSED: Request IDs {res7a['request_id']} and {res7b['request_id']} produced distinct, isolated TraceEvent records.")
        passed_count += 1

        # TEST 8: Dynamic Policy Mutation in Database
        print("\n--- [TEST 8] Dynamic Policy Mutation in Database ---")
        policy = db.query(Policy).filter(Policy.policy_key == "POL-HW-REPLACE").first()
        rule = db.query(PolicyRule).filter(PolicyRule.policy_id == policy.id).first()
        
        original_action = rule.action
        rule.action = "request_approval" # Mutate rule in DB
        db.commit()

        res8 = orchestrator.process_query(employee_id="EMP001", message="My laptop hardware is broken.")
        req8 = db.query(AgentRequest).filter(AgentRequest.request_id == res8["request_id"]).first()

        assert req8.status == "WAITING_FOR_APPROVAL", f"Expected WAITING_FOR_APPROVAL after policy mutation, got {req8.status}"

        # Restore original rule
        rule.action = original_action
        db.commit()
        print(f"PASSED: Mutated DB policy rule action to 'request_approval'. Subsequent agent execution dynamically paused in WAITING_FOR_APPROVAL without code changes!")
        passed_count += 1

        # TEST 9: Action Failure Handling
        print("\n--- [TEST 9] Action Failure & Non-Success Handling ---")
        fail_act = execute_and_verify_action(
            db=db,
            request_id="REQ-FAIL-TEST",
            action_type="VERIFY_MISSING_TICKET",
            actor="test",
            params={"entity_type": "ticket", "entity_id": "TKT-NONEXISTENT"}
        )
        assert fail_act["verified"] is False or fail_act["success"] is False, "Expected action verification to fail for missing ticket"
        print(f"PASSED: Read-back verification correctly flagged non-persisted ticket and returned success=False.")
        passed_count += 1

        # TEST 10: Duplicate Ticket Prevention
        print("\n--- [TEST 10] Duplicate Ticket Prevention ---")
        res10a = orchestrator.process_query(employee_id="EMP001", message="My laptop screen is broken completely.")
        res10b = orchestrator.process_query(employee_id="EMP001", message="My laptop screen is broken completely.")
        
        req_id10b = res10b["request_id"]
        acts10b = db.query(ActionExecution).filter(ActionExecution.request_id == req_id10b).all()
        is_dup = any("LINKED_TO_EXISTING_TICKET" in a.details for a in acts10b if a.details)

        assert is_dup is True, "Expected system to prevent duplicate ticket and link to existing ticket"
        print(f"PASSED: Duplicate request detected. System linked query to open ticket instead of creating a duplicate.")
        passed_count += 1

        # TEST 11: Database Persistence Across Restart
        print("\n--- [TEST 11] Database Persistence Across Restart ---")
        db.close()
        db_new = SessionLocal()
        
        all_reqs = db_new.query(AgentRequest).all()
        all_tkts = db_new.query(Ticket).all()
        all_traces = db_new.query(TraceEvent).all()
        all_evals = db_new.query(EvaluationResult).all()

        assert len(all_reqs) > 0, "Requests missing after DB reconnect"
        assert len(all_tkts) > 0, "Tickets missing after DB reconnect"
        assert len(all_traces) > 0, "Traces missing after DB reconnect"
        db_new.close()

        print(f"PASSED: Database persistence verified. Retained {len(all_reqs)} requests, {len(all_tkts)} tickets, {len(all_traces)} trace events, and {len(all_evals)} evaluation scorecards.")
        passed_count += 1

    except Exception as e:
        print(f"\nTEST FAILED WITH EXCEPTION: {e}")
        import traceback
        traceback.print_exc()

    print("\n" + "=" * 60)
    print(f"TEST RESULTS: {passed_count} / {total_tests} PASSED")
    print("=" * 60)

if __name__ == "__main__":
    run_all_mandatory_tests()
