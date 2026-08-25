// ActionMesh Enterprise Operations Console Client
let currentUser = null;
let currentRequestId = null;
let requestPollInterval = null;

document.addEventListener('DOMContentLoaded', () => {
    const savedUser = localStorage.getItem('actionmesh_user');
    if (savedUser) {
        try {
            currentUser = JSON.parse(savedUser);
            setupUserSession();
        } catch (e) {
            localStorage.removeItem('actionmesh_user');
        }
    }
});

function toggleAuthForms(showRegister) {
    document.getElementById('login-card-panel').style.display = showRegister ? 'none' : 'block';
    document.getElementById('register-card-panel').style.display = showRegister ? 'block' : 'none';
}

async function login() {
    const usernameInput = document.getElementById('username-input').value.trim();
    const passwordInput = document.getElementById('password-input').value.trim();

    if (!usernameInput || !passwordInput) {
        alert('Please enter username and password');
        return;
    }

    try {
        const response = await fetch('/api/login', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ username: usernameInput, password: passwordInput })
        });
        
        if (!response.ok) {
            const err = await response.json();
            alert(`Login failed: ${err.detail || 'Invalid credentials'}`);
            return;
        }

        currentUser = await response.json();
        localStorage.setItem('actionmesh_user', JSON.stringify(currentUser));
        setupUserSession();
    } catch (err) {
        alert(`Login error: ${err.message}`);
    }
}

async function registerUser() {
    const username = document.getElementById('reg-username').value.trim();
    const password = document.getElementById('reg-password').value.trim();
    const name = document.getElementById('reg-name').value.trim();
    const email = document.getElementById('reg-email').value.trim();
    const dept = document.getElementById('reg-dept').value.trim();
    const role = document.getElementById('reg-role').value.trim();

    if (!username || !password) {
        alert('Username and password are required.');
        return;
    }

    try {
        const res = await fetch('/api/register', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ username, password, name, email, department: dept, role })
        });

        if (!res.ok) {
            const err = await res.json();
            alert(`Registration failed: ${err.detail}`);
            return;
        }

        alert('Registration successful! Logging in...');
        document.getElementById('username-input').value = username;
        document.getElementById('password-input').value = password;
        toggleAuthForms(false);
        await login();
    } catch (e) {
        alert(`Registration error: ${e.message}`);
    }
}

function logout() {
    currentUser = null;
    currentRequestId = null;
    localStorage.removeItem('actionmesh_user');
    document.getElementById('user-status-section').style.display = 'none';
    document.getElementById('login-view').classList.add('active');
    document.getElementById('employee-view').classList.remove('active');
    document.getElementById('admin-view').classList.remove('active');
}

function setupUserSession() {
    document.getElementById('login-view').classList.remove('active');
    document.getElementById('user-status-section').style.display = 'flex';
    document.getElementById('current-user-label').innerText = `${currentUser.username} (${currentUser.role.toUpperCase()})`;

    if (currentUser.role === 'admin') {
        document.getElementById('admin-view').classList.add('active');
        document.getElementById('employee-view').classList.remove('active');
        loadAdminMetrics();
        loadAdminRequests();
    } else {
        document.getElementById('employee-view').classList.add('active');
        document.getElementById('admin-view').classList.remove('active');
        loadEmployeeProfile();
        loadMyRequestsHistory();
    }
}

// ---------------------------------------------------------
// EMPLOYEE PORTAL LOGIC
// ---------------------------------------------------------

function applyEmployeeQuery(text) {
    document.getElementById('emp-user-input').value = text;
    sendEmployeeQuery();
}

async function loadEmployeeProfile() {
    const body = document.getElementById('emp-devices-body');
    body.innerHTML = `
        <div class="data-card">
            <div class="data-card-title">${currentUser.employee_name || currentUser.username}</div>
            <div class="card-row"><span>ID:</span><span>${currentUser.employee_id}</span></div>
            <div class="card-row"><span>Dept:</span><span>${currentUser.department || 'Engineering'}</span></div>
            <div class="card-row"><span>Email:</span><span>${currentUser.email || 'employee@actionmesh.com'}</span></div>
        </div>
    `;
}

async function loadMyRequestsHistory() {
    const listDiv = document.getElementById('my-requests-list');
    try {
        const res = await fetch(`/api/requests?employee_id=${currentUser.employee_id}`);
        const requests = await res.json();

        if (!requests || requests.length === 0) {
            listDiv.innerHTML = `<div style="text-align:center; color:var(--text-secondary); margin-top:2rem;">No requests yet.</div>`;
            return;
        }

        listDiv.innerHTML = requests.map(r => `
            <div class="list-item ${currentRequestId === r.request_id ? 'active' : ''}" onclick="selectEmployeeRequest('${r.request_id}')">
                <div style="font-weight:700; font-size:0.85rem; display:flex; justify-space-between;">
                    <span>${r.request_id}</span>
                    <span class="badge ${r.status === 'RESOLVED' ? 'green' : (r.status === 'WAITING_FOR_APPROVAL' ? 'blue' : 'orange')}">${r.status}</span>
                </div>
                <div style="font-size:0.8rem; color:var(--text-secondary); margin-top:0.2rem;">${r.original_query.substring(0, 45)}...</div>
            </div>
        `).join('');
    } catch (e) {
        console.error("Error loading requests history", e);
    }
}

async function sendEmployeeQuery() {
    const input = document.getElementById('emp-user-input');
    const msg = input.value.trim();
    if (!msg) return;

    input.value = '';

    const chatLog = document.getElementById('emp-chat-log');
    chatLog.innerHTML = `<div class="bubble user" style="font-weight:600; color:var(--accent-orange);">Query: ${msg}</div>`;

    document.getElementById('emp-workflow-graph').innerHTML = `
        <div style="text-align:center; color:var(--accent-orange); margin-top:3rem; font-weight:600;">
            ⚡ Orchestrator processing query & evaluating policies...
        </div>
    `;

    try {
        const response = await fetch('/api/query', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                employee_id: currentUser.employee_id,
                message: msg
            })
        });

        if (!response.ok) {
            const errText = await response.text();
            let detail = 'Server Error';
            try {
                const parsed = JSON.parse(errText);
                detail = parsed.detail || detail;
            } catch (e) {
                detail = errText.substring(0, 100);
            }
            alert(`Execution failed: ${detail}`);
            return;
        }

        const data = await response.json();
        currentRequestId = data.request_id;
        
        await loadMyRequestsHistory();
        await selectEmployeeRequest(currentRequestId);

    } catch (err) {
        alert(`Error executing query: ${err.message}`);
    }
}

async function selectEmployeeRequest(requestId) {
    currentRequestId = requestId;
    loadMyRequestsHistory();

    try {
        const res = await fetch(`/api/requests/${requestId}`);
        const details = await res.json();

        // 1. Update Chat Bubble
        const chatLog = document.getElementById('emp-chat-log');
        chatLog.innerHTML = `
            <div style="font-size:0.85rem; line-height:1.4;">
                ${markedFormat(details.response_text || 'Processing...')}
            </div>
        `;

        // 2. Render Orchestration Graph
        renderOrchestrationGraph('emp-workflow-graph', details);

        // 3. Render Knowledge Source Evidence Panel
        renderKnowledgeEvidence('emp-knowledge-evidence', details);

        // 4. Render Execution Trace Timeline
        renderTimeline('emp-timeline-body', details.traces || []);

    } catch (err) {
        console.error("Error loading request details", err);
    }
}

// ---------------------------------------------------------
// GRAPH & EVIDENCE RENDERERS
// ---------------------------------------------------------

function renderOrchestrationGraph(containerId, details) {
    const graphDiv = document.getElementById(containerId);
    if (!graphDiv) return;

    const traces = details.traces || [];
    const handoffs = details.handoffs || [];
    const policies = details.policies || [];
    const actions = details.actions || [];
    const tickets = details.tickets || [];
    const approvals = details.approvals || [];

    let nodesHtml = '';

    // Node 1: Request & Orchestrator
    nodesHtml += `
        <div class="graph-node completed">
            <div class="graph-node-title">1. ORCHESTRATOR AGENT</div>
            <div>Request: ${details.original_query.substring(0, 40)}...</div>
            <div style="font-size:0.75rem; color:var(--accent-green); margin-top:0.2rem;">Stage: ${details.request_type || 'INCIDENT'}</div>
        </div>
    `;

    // Node 2: Universal Knowledge Agent
    const evidenceCount = details.knowledge_evidence ? details.knowledge_evidence.length : 0;
    nodesHtml += `
        <div class="graph-node completed">
            <div class="graph-node-title">2. UNIVERSAL KNOWLEDGE AGENT</div>
            <div>Multi-Source Search (${evidenceCount} facts retrieved)</div>
            <div style="font-size:0.75rem; color:var(--text-secondary);">Reconciled Wiki, Slack, CRM, Tickets</div>
        </div>
    `;

    // Node 3: Specialist Agent (Handoff Edge if present)
    if (handoffs.length > 0) {
        const h = handoffs[0];
        nodesHtml += `
            <div style="font-size:0.75rem; color:var(--accent-orange); font-weight:700; margin:-0.2rem 0;">
                ↓ HANDOFF: ${h.from_agent} → ${h.to_agent} (${h.reason.substring(0, 35)}...)
            </div>
        `;
    }

    const specialistName = details.selected_agent || 'Support Agent';
    nodesHtml += `
        <div class="graph-node completed">
            <div class="graph-node-title">3. ${specialistName.toUpperCase()}</div>
            <div>Specialist Domain Analysis & Context Transfer</div>
            <div style="font-size:0.75rem; color:var(--text-secondary);">Context Payload Received</div>
        </div>
    `;

    // Node 4: Policy Engine
    const polStatus = details.decision_status || 'ALLOWED';
    const polClass = polStatus === 'APPROVAL_REQUIRED' ? 'waiting' : 'completed';
    nodesHtml += `
        <div class="graph-node ${polClass}">
            <div class="graph-node-title">4. GOVERNANCE POLICY ENGINE</div>
            <div>Decision: ${polStatus}</div>
            <div style="font-size:0.75rem; color:var(--text-secondary);">${polStatus === 'APPROVAL_REQUIRED' ? 'Manager Approval Mandated' : 'Policy Rules Satisfied'}</div>
        </div>
    `;

    // Node 5: Action & Verification / Approval Node
    if (details.status === 'WAITING_FOR_APPROVAL') {
        nodesHtml += `
            <div class="graph-node waiting">
                <div class="graph-node-title">5. APPROVAL AGENT (PAUSED)</div>
                <div>Status: WAITING_FOR_APPROVAL</div>
                <div style="font-size:0.75rem; color:var(--accent-blue);">Awaiting Administrator Sign-off</div>
            </div>
        `;
    } else if (actions.length > 0 || tickets.length > 0) {
        const act = actions[0] || {};
        const verified = act.verified ? 'Verified (DB Read-Back)' : 'Pending';
        nodesHtml += `
            <div class="graph-node completed">
                <div class="graph-node-title">5. KNOWLEDGE-TO-ACTION AGENT</div>
                <div>Action: CREATE_TICKET (${tickets[0] ? tickets[0].ticket_number : 'TKT'})</div>
                <div style="font-size:0.75rem; color:var(--accent-green);">Verification: ${verified}</div>
            </div>
        `;
    } else {
        nodesHtml += `
            <div class="graph-node completed">
                <div class="graph-node-title">5. KNOWLEDGE ANSWER (NO TICKET)</div>
                <div>Informational Request Resolved</div>
                <div style="font-size:0.75rem; color:var(--accent-green);">Grounded Answer Returned</div>
            </div>
        `;
    }

    graphDiv.innerHTML = nodesHtml;
}

function renderKnowledgeEvidence(containerId, details) {
    const container = document.getElementById(containerId);
    if (!container) return;

    const evidence = details.knowledge_evidence || [];
    const reconciliation = details.reconciled_facts || {};

    if (evidence.length === 0) {
        container.innerHTML = `<div style="text-align:center; color:var(--text-secondary); margin-top:1rem;">No evidence records.</div>`;
        return;
    }

    let html = `
        <div style="font-weight:700; font-size:0.8rem; color:var(--accent-orange); margin-bottom:0.5rem;">
            RECONCILIATION SUMMARY
        </div>
        <div style="font-size:0.75rem; color:var(--text-primary); margin-bottom:0.8rem; padding:0.5rem; background:#f8f9fa; border-radius:6px; border:1px solid var(--border-color);">
            ${reconciliation.summary || 'Multi-source evidence reconciled successfully.'}
        </div>
    `;

    html += evidence.map(e => `
        <div class="data-card" style="margin-bottom:0.5rem; padding:0.6rem;">
            <div style="display:flex; justify-content:space-between; font-weight:700; font-size:0.75rem;">
                <span class="badge orange">${e.source_name}</span>
                <span style="color:var(--text-secondary);">${e.record_id}</span>
            </div>
            <div style="font-weight:600; font-size:0.8rem; margin-top:0.3rem;">${e.title}</div>
            <div style="font-size:0.75rem; color:var(--text-secondary); margin-top:0.2rem;">${e.content.substring(0, 100)}...</div>
            <div style="display:flex; justify-content:space-between; font-size:0.7rem; color:var(--accent-green); margin-top:0.3rem;">
                <span>Authority: ${e.authority || 'policy'}</span>
                <span>Relevance: ${(e.relevance * 100).toFixed(0)}%</span>
            </div>
        </div>
    `).join('');

    container.innerHTML = html;
}

function renderTimeline(containerId, traces) {
    const container = document.getElementById(containerId);
    if (!container) return;

    if (traces.length === 0) {
        container.innerHTML = `<div style="text-align:center; color:var(--text-secondary); margin-top:1rem;">No trace events.</div>`;
        return;
    }

    container.innerHTML = traces.map(t => `
        <div class="timeline-step completed">
            <div class="step-icon">✓</div>
            <div class="step-details">
                <div class="step-title">${t.event_type} <span style="font-size:0.7rem; color:var(--text-secondary); font-weight:400;">(${t.agent})</span></div>
                <div class="step-desc">${t.description}</div>
                <div style="font-size:0.7rem; color:var(--text-secondary); margin-top:0.1rem;">Duration: ${t.duration_ms}ms | ${t.timestamp || ''}</div>
            </div>
        </div>
    `).join('');
}

// Simple markdown-style text formatting helper
function markedFormat(text) {
    if (!text) return '';
    return text
        .replace(/### (.*?)\n/g, '<h4 style="font-family:\'Space Grotesk\',sans-serif; color:var(--accent-orange); margin-top:0.5rem;">$1</h4>')
        .replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>')
        .replace(/`(.*?)`/g, '<code style="background:#f1f3f5; padding:0.1rem 0.3rem; border-radius:4px; font-size:0.8rem;">$1</code>')
        .replace(/\n/g, '<br>');
}

// ---------------------------------------------------------
// ADMIN PORTAL LOGIC
// ---------------------------------------------------------

function switchAdminTab(tabName) {
    document.querySelectorAll('.admin-nav-item').forEach(el => el.classList.remove('active'));
    document.querySelectorAll('.admin-tab-content').forEach(el => el.style.display = 'none');

    const targetTab = document.getElementById(`admin-tab-${tabName}`);
    if (targetTab) targetTab.style.display = 'block';

    // Highlight menu
    if (event && event.currentTarget) {
        event.currentTarget.classList.add('active');
    }

    if (tabName === 'dashboard') loadAdminMetrics();
    if (tabName === 'requests') loadAdminRequests();
    if (tabName === 'tickets') loadAdminTickets();
    if (tabName === 'approvals') loadAdminApprovals();
    if (tabName === 'policies') loadAdminPolicies();
    if (tabName === 'knowledge') loadAdminKnowledge();
}

async function loadAdminMetrics() {
    try {
        const res = await fetch('/api/admin/metrics');
        const m = await res.json();

        document.getElementById('metric-requests').innerText = m.total_requests || 0;
        document.getElementById('metric-approvals').innerText = m.pending_approvals || 0;
        document.getElementById('metric-tickets').innerText = m.total_tickets || 0;
        document.getElementById('metric-employees').innerText = m.evaluator_score ? `${m.evaluator_score}/100` : '100';

        // Load live operations feed
        const reqRes = await fetch('/api/requests');
        const reqs = await reqRes.json();
        const feedDiv = document.getElementById('admin-audit-list');

        if (reqs.length === 0) {
            feedDiv.innerHTML = `<div style="text-align:center; color:var(--text-secondary); padding:2rem;">No operational activity.</div>`;
            return;
        }

        feedDiv.innerHTML = reqs.slice(0, 10).map(r => `
            <div style="display:flex; justify-content:space-between; padding:0.6rem; background:#f8f9fa; border:1px solid var(--border-color); border-radius:6px;">
                <div>
                    <strong>${r.request_id}</strong> (${r.employee_id}) — <em>${r.original_query.substring(0, 45)}...</em>
                </div>
                <div>
                    <span class="badge ${r.status === 'RESOLVED' ? 'green' : 'blue'}">${r.status}</span>
                </div>
            </div>
        `).join('');

    } catch (e) {
        console.error("Error loading metrics", e);
    }
}

async function loadAdminRequests() {
    try {
        const res = await fetch('/api/requests');
        const requests = await res.json();
        const tbody = document.querySelector('#admin-requests-table tbody');

        if (requests.length === 0) {
            tbody.innerHTML = `<tr><td colspan="5" style="text-align:center;">No requests found.</td></tr>`;
            return;
        }

        tbody.innerHTML = requests.map(r => `
            <tr onclick="loadAdminRequestDetail('${r.request_id}')" style="cursor:pointer;">
                <td><strong>${r.request_id}</strong></td>
                <td>${r.employee_id}</td>
                <td>${r.original_query.substring(0, 30)}...</td>
                <td><span class="badge orange">${r.selected_agent || 'Orchestrator'}</span></td>
                <td><span class="badge ${r.status === 'RESOLVED' ? 'green' : 'blue'}">${r.status}</span></td>
            </tr>
        `).join('');

        if (requests.length > 0) {
            loadAdminRequestDetail(requests[0].request_id);
        }
    } catch (e) {
        console.error("Error loading requests", e);
    }
}

async function loadAdminRequestDetail(requestId) {
    try {
        document.getElementById('admin-detail-title').innerText = `Request ${requestId}`;
        const res = await fetch(`/api/requests/${requestId}`);
        const details = await res.json();

        renderOrchestrationGraph('admin-detail-graph', details);
        renderTimeline('admin-detail-timeline', details.traces || []);
    } catch (e) {
        console.error("Error loading request detail", e);
    }
}

async function loadAdminTickets() {
    try {
        const res = await fetch('/api/tickets');
        const tickets = await res.json();
        const tbody = document.querySelector('#admin-tickets-table tbody');

        if (tickets.length === 0) {
            tbody.innerHTML = `<tr><td colspan="7" style="text-align:center;">No tickets logged.</td></tr>`;
            return;
        }

        tbody.innerHTML = tickets.map(t => `
            <tr>
                <td><strong>${t.ticket_number}</strong></td>
                <td>${t.request_id || '-'}</td>
                <td>${t.employee_id}</td>
                <td>${t.category || 'IT Support'}</td>
                <td><span class="badge orange">${t.priority}</span></td>
                <td><span class="badge ${t.status === 'RESOLVED' ? 'green' : 'blue'}">${t.status}</span></td>
                <td>${t.assigned_team}</td>
            </tr>
        `).join('');
    } catch (e) {
        console.error("Error loading tickets", e);
    }
}

async function loadAdminApprovals() {
    try {
        const res = await fetch('/api/approvals');
        const approvals = await res.json();
        const tbody = document.querySelector('#admin-approvals-table tbody');

        if (approvals.length === 0) {
            tbody.innerHTML = `<tr><td colspan="6" style="text-align:center;">No pending approvals in queue.</td></tr>`;
            return;
        }

        tbody.innerHTML = approvals.map(a => `
            <tr>
                <td><strong>#${a.id}</strong></td>
                <td>${a.request_id}</td>
                <td>${a.entity_type} (${a.action})</td>
                <td>${a.reason || 'Manager authorization required'}</td>
                <td><span class="badge ${a.status === 'approved' ? 'green' : (a.status === 'rejected' ? 'red' : 'blue')}">${a.status}</span></td>
                <td>
                    ${a.status === 'pending' ? `
                        <button class="action-btn approve" onclick="actOnApproval(${a.id}, 'approved')">Approve</button>
                        <button class="action-btn reject" onclick="actOnApproval(${a.id}, 'rejected')">Reject</button>
                    ` : 'Completed'}
                </td>
            </tr>
        `).join('');
    } catch (e) {
        console.error("Error loading approvals", e);
    }
}

async function actOnApproval(approvalId, decision) {
    try {
        const res = await fetch(`/api/approvals/${approvalId}/action`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ decision })
        });

        if (!res.ok) {
            alert('Approval action failed');
            return;
        }

        alert(`Approval request ${decision.toUpperCase()} successfully! Workflow resumed.`);
        loadAdminApprovals();
        loadAdminMetrics();
    } catch (e) {
        alert(`Error: ${e.message}`);
    }
}

async function loadAdminPolicies() {
    const container = document.getElementById('admin-policies-list');
    try {
        const res = await fetch('/api/policies');
        const policies = await res.json();

        if (!policies || policies.length === 0) {
            container.innerHTML = `<div style="text-align:center; color:var(--text-secondary); padding:2rem;">No governance policies found.</div>`;
            return;
        }

        container.innerHTML = policies.map(p => `
            <div class="data-card" style="margin-bottom:1rem; padding:1rem; background:#ffffff;">
                <div style="display:flex; justify-space-between; align-items:center;">
                    <div style="font-weight:700; font-size:0.95rem; font-family:'Space Grotesk', sans-serif;">
                        ${p.title} <span class="badge orange">${p.policy_key}</span>
                    </div>
                    <span class="badge ${p.active ? 'green' : 'red'}">${p.active ? 'ACTIVE' : 'INACTIVE'}</span>
                </div>
                <div style="font-size:0.85rem; color:var(--text-secondary); margin-top:0.4rem;">${p.content}</div>
                <div style="margin-top:0.8rem; border-top:1px dashed var(--border-color); padding-top:0.5rem;">
                    <div style="font-size:0.75rem; font-weight:700; color:var(--accent-orange); text-transform:uppercase;">Rules Engine Rules:</div>
                    ${p.rules.map(r => `
                        <div style="font-size:0.8rem; margin-top:0.3rem; background:#f8f9fa; padding:0.4rem 0.6rem; border-radius:6px; border:1px solid var(--border-color);">
                            <strong>${r.rule_key}</strong> (op: <code>${r.operator}</code> ${r.threshold_value}) → Action: <span class="badge blue">${r.action}</span>
                            <div style="font-size:0.75rem; color:var(--text-secondary); margin-top:0.1rem;">${r.description || ''}</div>
                        </div>
                    `).join('')}
                </div>
            </div>
        `).join('');
    } catch (e) {
        console.error("Error loading policies", e);
    }
}

async function loadAdminKnowledge() {
    const container = document.getElementById('admin-knowledge-list');
    try {
        const res = await fetch('/api/knowledge');
        const data = await res.json();

        let html = '';

        // Sources summary
        html += `
            <div style="margin-bottom:1.5rem;">
                <h4 style="font-family:'Space Grotesk', sans-serif; font-size:0.9rem; margin-bottom:0.6rem;">Registered Enterprise Knowledge Sources</h4>
                <div style="display:grid; grid-template-columns: repeat(4, 1fr); gap:0.8rem;">
                    ${data.sources.map(s => `
                        <div class="data-card" style="padding:0.6rem; background:#ffffff;">
                            <div style="font-weight:700; font-size:0.8rem;">${s.name}</div>
                            <div style="display:flex; justify-content:space-between; font-size:0.7rem; color:var(--text-secondary); margin-top:0.3rem;">
                                <span>Type: ${s.source_type}</span>
                                <span class="badge green">Authority: ${s.authority}</span>
                            </div>
                        </div>
                    `).join('')}
                </div>
            </div>
        `;

        // Knowledge Items
        html += `<h4 style="font-family:'Space Grotesk', sans-serif; font-size:0.9rem; margin-bottom:0.6rem;">Knowledge Base Content Records</h4>`;
        html += data.items.map(k => `
            <div class="data-card" style="margin-bottom:0.8rem; padding:0.8rem; background:#ffffff;">
                <div style="display:flex; justify-content:space-between; font-weight:700; font-size:0.85rem;">
                    <span>${k.title}</span>
                    <span class="badge orange">${k.source_name} (${k.external_id || k.id})</span>
                </div>
                <div style="font-size:0.8rem; color:var(--text-secondary); margin-top:0.3rem; line-height:1.4;">${k.content}</div>
                <div style="display:flex; gap:1rem; font-size:0.75rem; color:var(--accent-green); margin-top:0.4rem;">
                    <span>Category: ${k.category || 'General'}</span>
                    <span>Authority: ${k.authority || 'policy'}</span>
                </div>
            </div>
        `).join('');

        container.innerHTML = html;
    } catch (e) {
        console.error("Error loading knowledge", e);
    }
}
