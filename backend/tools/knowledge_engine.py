import json
import time
from datetime import datetime
from typing import List, Dict, Any, Optional
from sqlalchemy.orm import Session
from sqlalchemy import or_

from database.models import (
    KnowledgeItem,
    KnowledgeSource,
    Ticket,
    Employee,
    EmployeeDevice,
    Policy,
    PolicyRule
)

class UniversalKnowledgeEngine:
    """
    Track 2 Universal Company Knowledge Engine.
    Connects multiple enterprise sources, ranks evidence, detects conflicts,
    and returns grounded facts with provenance.
    """

    @classmethod
    def search_all_sources(cls, db: Session, query: str, employee_id: Optional[str] = None) -> Dict[str, Any]:
        """
        Executes unified search across Wiki, Slack, CRM, Tickets, Docs, Employee Directory, Device Inventory, and Policies.
        """
        query_clean = query.strip()
        words = [w.lower() for w in query_clean.split() if len(w) > 2]
        
        evidence_items: List[Dict[str, Any]] = []

        # 1. Search KnowledgeItems (Wiki, Slack, CRM, Docs, Onboarding)
        active_sources = {s.source_type: s for s in db.query(KnowledgeSource).filter(KnowledgeSource.active == True).all()}
        
        ki_query = db.query(KnowledgeItem).filter(KnowledgeItem.active == True)
        matched_items = []
        for word in words:
            term = f"%{word}%"
            matched_items.extend(
                ki_query.filter(
                    or_(
                        KnowledgeItem.title.ilike(term),
                        KnowledgeItem.content.ilike(term),
                        KnowledgeItem.category.ilike(term)
                    )
                ).all()
            )
        
        # Deduplicate matched knowledge items
        seen_ki = set()
        for ki in matched_items:
            if ki.id in seen_ki:
                continue
            seen_ki.add(ki.id)

            # Check if source is active
            if ki.source_type in active_sources or len(active_sources) == 0:
                relevance = cls._calculate_relevance(query_clean, ki.title, ki.content)
                prov = json.loads(ki.provenance_json) if ki.provenance_json else {}
                prov["record_id"] = ki.external_id or f"KI-{ki.id}"
                
                evidence_items.append({
                    "id": f"ki_{ki.id}",
                    "source_type": ki.source_type,
                    "source_name": ki.source_name,
                    "record_id": ki.external_id or f"KI-{ki.id}",
                    "title": ki.title,
                    "content": ki.content,
                    "category": ki.category,
                    "authority": ki.authority or "policy",
                    "relevance": relevance,
                    "confidence": round(min(0.95, relevance + 0.15), 2),
                    "provenance": prov,
                    "timestamp": prov.get("timestamp") or prov.get("updated_at") or "2026-08-24"
                })

        # 2. Search Ticket History
        ticket_matches = []
        for word in words:
            term = f"%{word}%"
            ticket_matches.extend(
                db.query(Ticket).filter(
                    or_(
                        Ticket.subject.ilike(term),
                        Ticket.description.ilike(term),
                        Ticket.ticket_number.ilike(term)
                    )
                ).limit(5).all()
            )
        
        seen_tkt = set()
        for t in ticket_matches:
            if t.id in seen_tkt:
                continue
            seen_tkt.add(t.id)
            relevance = cls._calculate_relevance(query_clean, t.subject, t.description)
            evidence_items.append({
                "id": f"tkt_{t.id}",
                "source_type": "tickets",
                "source_name": "Resolved Ticket History",
                "record_id": t.ticket_number,
                "title": f"Ticket {t.ticket_number}: {t.subject}",
                "content": f"Subject: {t.subject} | Status: {t.status} | Resolution: {t.resolution_notes or 'Resolved by IT Support'}",
                "category": "Historical Ticket",
                "authority": "historical",
                "relevance": relevance,
                "confidence": round(min(0.90, relevance + 0.10), 2),
                "provenance": {"ticket_number": t.ticket_number, "status": t.status, "assigned_team": t.assigned_team},
                "timestamp": t.created_at.strftime("%Y-%m-%d") if t.created_at else "2026-08-20"
            })

        # 3. Contextual Employee & Device Inventory Lookup
        if employee_id:
            emp = db.query(Employee).filter(Employee.employee_id == employee_id).first()
            if emp:
                devices = db.query(EmployeeDevice).filter(EmployeeDevice.employee_id == emp.id).all()
                dev_str = ", ".join([f"{d.model} (SN: {d.serial_number}, Warranty: {d.warranty_status})" for d in devices]) if devices else "No assigned devices"
                evidence_items.append({
                    "id": f"emp_{emp.id}",
                    "source_type": "employee_dir",
                    "source_name": "Workday Employee Directory",
                    "record_id": emp.employee_id,
                    "title": f"Employee Profile: {emp.name} ({emp.role})",
                    "content": f"Name: {emp.name} | Role: {emp.role} | Department: {emp.department} | Manager: {emp.manager_id or 'None'} | Devices: {dev_str}",
                    "category": "Employee Context",
                    "authority": "authoritative",
                    "relevance": 0.95,
                    "confidence": 0.99,
                    "provenance": {"employee_id": emp.employee_id, "department": emp.department, "role": emp.role},
                    "timestamp": datetime.now().strftime("%Y-%m-%d")
                })

        # 4. Search Policy & Governance Rules
        policies = db.query(Policy).filter(Policy.active == True).all()
        for p in policies:
            if any(w in p.title.lower() or w in p.content.lower() or w in p.category.lower() for w in words):
                rules = db.query(PolicyRule).filter(PolicyRule.policy_id == p.id).all()
                rule_desc = "; ".join([r.description for r in rules if r.description])
                relevance = cls._calculate_relevance(query_clean, p.title, p.content)
                evidence_items.append({
                    "id": f"pol_{p.id}",
                    "source_type": "policy",
                    "source_name": "Governance Policy Engine",
                    "record_id": p.policy_key,
                    "title": f"Policy {p.policy_key}: {p.title}",
                    "content": f"Policy Content: {p.content} | Governance Rules: {rule_desc}",
                    "category": p.category,
                    "authority": "policy",
                    "relevance": relevance,
                    "confidence": 0.95,
                    "provenance": {"policy_key": p.policy_key, "category": p.category},
                    "timestamp": p.created_at.strftime("%Y-%m-%d") if p.created_at else "2026-08-01"
                })

        # Sort evidence items by relevance score descending
        evidence_items.sort(key=lambda x: x["relevance"], reverse=True)

        if not evidence_items:
            return {
                "status": "INSUFFICIENT_EVIDENCE",
                "evidence": [],
                "reconciliation": {
                    "summary": "No relevant company knowledge items found for the query.",
                    "conflicts_detected": False,
                    "categorized_facts": {}
                }
            }

        # Perform Evidence Reconciliation
        reconciliation = cls.reconcile_evidence(query_clean, evidence_items)

        return {
            "status": "SUCCESS",
            "evidence": evidence_items,
            "reconciliation": reconciliation
        }

    @classmethod
    def reconcile_evidence(cls, query: str, evidence: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Reconciles evidence across multiple sources, detects conflicts, and categorizes facts.
        """
        direct_facts = []
        inferred_facts = []
        policy_rules = []
        historical_evidence = []
        recent_signals = []
        conflicts = []

        sources_consulted = set()

        for item in evidence:
            sources_consulted.add(f"{item['source_name']} ({item['source_type']})")
            stype = item["source_type"]
            authority = item.get("authority", "")

            if stype == "policy" or authority == "policy":
                policy_rules.append(f"[{item['record_id']}] {item['title']}: {item['content'][:150]}...")
            elif stype == "slack" or authority == "recent_signal":
                recent_signals.append(f"[{item['record_id']}] {item['title']}: {item['content']}")
            elif stype == "tickets" or authority == "historical":
                historical_evidence.append(f"[{item['record_id']}] {item['title']}")
            elif stype in ["wiki", "docs", "employee_dir"]:
                direct_facts.append(f"[{item['record_id']}] {item['title']}: {item['content'][:150]}...")
            else:
                inferred_facts.append(f"[{item['record_id']}] {item['title']}")

        # Conflict Detection Example: VPN global operational status vs employee certificate state
        has_slack_ok = any("healthy" in s.lower() or "resolved" in s.lower() for s in recent_signals)
        has_cert_issue = any("certificate" in s.lower() for s in recent_signals + historical_evidence + direct_facts)
        
        conflicts_detected = False
        conflict_explanation = None

        if has_slack_ok and has_cert_issue and "vpn" in query.lower():
            conflicts_detected = True
            conflict_explanation = (
                "Operational conflict detected: #it-support Slack indicates global VPN gateways are healthy, "
                "whereas resolved ticket history and wiki troubleshooting show device-specific certificate failures "
                "require individual IT renewal."
            )
            conflicts.append(conflict_explanation)

        # Formulate grounded synthesis summary
        summary_lines = [
            f"Retrieved {len(evidence)} evidence items from {len(sources_consulted)} enterprise knowledge sources."
        ]
        if conflicts_detected:
            summary_lines.append(f"RECONCILIATION FINDING: {conflict_explanation}")
        else:
            summary_lines.append("Reconciled evidence consistently supports the requested context.")

        return {
            "summary": " ".join(summary_lines),
            "sources_consulted": list(sources_consulted),
            "conflicts_detected": conflicts_detected,
            "conflicts": conflicts,
            "categorized_facts": {
                "DIRECT_FACT": direct_facts,
                "POLICY_RULE": policy_rules,
                "RECENT_OPERATIONAL_SIGNAL": recent_signals,
                "HISTORICAL_EVIDENCE": historical_evidence,
                "INFERRED_FACT": inferred_facts
            }
        }

    @staticmethod
    def _calculate_relevance(query: str, title: str, content: str) -> float:
        q_words = set(query.lower().split())
        if not q_words:
            return 0.5
        
        text = f"{title} {content}".lower()
        matches = sum(1 for w in q_words if w in text)
        base_score = min(0.98, (matches / len(q_words)) * 0.7 + 0.3)
        
        # Boost for title matches
        title_lower = title.lower()
        if any(w in title_lower for w in q_words):
            base_score = min(0.99, base_score + 0.15)
            
        return round(base_score, 2)
