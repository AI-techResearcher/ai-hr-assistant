/* Autonomous HR Assistant — single-page front-end (framework-free for offline use). */
const API = ""; // same origin; nginx proxies /api to the backend

const state = {
  token: localStorage.getItem("hr_token") || null,
  role: localStorage.getItem("hr_role") || null,
  name: localStorage.getItem("hr_name") || null,
  sessionId: null,
};

/* ---------------- HTTP helpers ---------------- */
async function api(path, { method = "GET", body, form } = {}) {
  const headers = {};
  if (state.token) headers["Authorization"] = `Bearer ${state.token}`;
  let payload;
  if (form) {
    headers["Content-Type"] = "application/x-www-form-urlencoded";
    payload = new URLSearchParams(form).toString();
  } else if (body) {
    headers["Content-Type"] = "application/json";
    payload = JSON.stringify(body);
  }
  const res = await fetch(`${API}/api${path}`, { method, headers, body: payload });
  if (res.status === 401) { logout(); throw new Error("Session expired."); }
  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try { detail = (await res.json()).detail || detail; } catch (_) {}
    throw new Error(detail);
  }
  const ct = res.headers.get("content-type") || "";
  return ct.includes("application/json") ? res.json() : res;
}

const peso = (n) => "₱" + Number(n).toLocaleString("en-PH", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));

/* ---------------- Auth ---------------- */
async function login(email, password) {
  const data = await api("/auth/login", { method: "POST", form: { username: email, password } });
  state.token = data.access_token; state.role = data.role; state.name = data.name;
  localStorage.setItem("hr_token", data.access_token);
  localStorage.setItem("hr_role", data.role);
  localStorage.setItem("hr_name", data.name);
}
function logout() {
  state.token = state.role = state.name = null;
  localStorage.clear();
  document.getElementById("app-view").classList.add("hidden");
  document.getElementById("login-view").classList.remove("hidden");
}

/* ---------------- Pages ---------------- */
const pages = {};

pages.chat = () => {
  const suggestions = [
    "How many vacation leaves do I have left?",
    "What is the policy on unused vacation leave?",
    "Show my estimated net pay this month",
    "File 2 days vacation leave next Monday to Tuesday",
    "What is my 13th-month pay?",
  ];
  return `
    <h1 class="page-title">Ask HR</h1>
    <p class="page-sub">Your autonomous assistant for leave, payroll, policy and finance questions.</p>
    <div class="card chat-window">
      <div class="suggestions">${suggestions.map((s) => `<span class="chip">${esc(s)}</span>`).join("")}</div>
      <div class="chat-log" id="chat-log">
        <div class="msg bot">Hi ${esc(state.name)}! I can help with leave balances, company policy, payroll and reimbursements. What would you like to do?</div>
      </div>
      <div class="chat-input">
        <input id="chat-text" placeholder="Type your question…" autocomplete="off" />
        <button id="chat-send">Send</button>
      </div>
    </div>`;
};

pages.chat.mount = () => {
  const log = document.getElementById("chat-log");
  const input = document.getElementById("chat-text");
  const add = (text, who) => {
    const d = document.createElement("div");
    d.className = `msg ${who}`; d.textContent = text;
    log.appendChild(d); log.scrollTop = log.scrollHeight; return d;
  };
  const send = async () => {
    const msg = input.value.trim(); if (!msg) return;
    add(msg, "user"); input.value = "";
    const bubble = add("▍", "bot");
    let text = "";
    try {
      // Stream the answer via Server-Sent Events for a live, typed-out feel.
      const res = await fetch(`${API}/api/chat/stream`, {
        method: "POST",
        headers: { "Content-Type": "application/json", Authorization: `Bearer ${state.token}` },
        body: JSON.stringify({ message: msg, session_id: state.sessionId }),
      });
      if (res.status === 401) { logout(); return; }
      if (!res.ok || !res.body) throw new Error(`stream failed (${res.status})`);
      const reader = res.body.getReader();
      const decoder = new TextDecoder();
      let buf = "";
      while (true) {
        const { value, done } = await reader.read();
        if (done) break;
        buf += decoder.decode(value, { stream: true });
        const parts = buf.split("\n\n"); buf = parts.pop();
        for (const part of parts) {
          const line = part.replace(/^data: ?/, "").trim();
          if (!line) continue;
          const evt = JSON.parse(line);
          if (evt.delta) { text += evt.delta; bubble.textContent = text; log.scrollTop = log.scrollHeight; }
          if (evt.done) state.sessionId = evt.session_id;
        }
      }
      bubble.textContent = text.trim() || "(no response)";
    } catch (e) {
      // Fallback to the non-streaming endpoint.
      try {
        const res = await api("/chat", { method: "POST", body: { message: msg, session_id: state.sessionId } });
        state.sessionId = res.session_id; bubble.textContent = res.answer;
      } catch (e2) { bubble.textContent = "⚠️ " + e2.message; }
    }
  };
  document.getElementById("chat-send").onclick = send;
  input.addEventListener("keydown", (e) => { if (e.key === "Enter") send(); });
  document.querySelectorAll(".chip").forEach((c) => (c.onclick = () => { input.value = c.textContent; send(); }));
};

pages.leave = async () => {
  const [balances, types, requests] = await Promise.all([
    api("/leave/balances"), api("/leave/types"), api("/leave/requests"),
  ]);
  const balRows = balances.map((b) => `
    <tr><td>${esc(b.leave_type)}</td><td>${b.available}</td><td>${b.accrued}</td><td>${b.used}</td></tr>`).join("")
    || `<tr><td colspan="4">No balances on record.</td></tr>`;
  const typeOpts = types.map((t) => `<option value="${t.code}">${esc(t.name)}</option>`).join("");
  const reqRows = requests.map((r) => `
    <tr><td>#${r.id}</td><td>${r.start_date} → ${r.end_date}</td><td>${r.days}</td>
    <td><span class="badge ${r.status}">${r.status}</span></td></tr>`).join("")
    || `<tr><td colspan="4">No requests yet.</td></tr>`;
  return `
    <h1 class="page-title">Leave</h1>
    <p class="page-sub">Check balances and file leave in seconds — no forms, no waiting.</p>
    <div class="grid cols-2">
      <div class="card">
        <h3>My balances</h3>
        <table><thead><tr><th>Type</th><th>Available</th><th>Accrued</th><th>Used</th></tr></thead>
        <tbody>${balRows}</tbody></table>
      </div>
      <div class="card">
        <h3>File a leave request</h3>
        <label>Leave type</label><select id="lv-type">${typeOpts}</select>
        <div class="row">
          <div><label>Start date</label><input id="lv-start" type="date" /></div>
          <div><label>End date</label><input id="lv-end" type="date" /></div>
        </div>
        <label>Reason (optional)</label><input id="lv-reason" placeholder="e.g. Family trip" />
        <button class="full" id="lv-submit">Submit request</button>
        <div id="lv-msg" class="error-text hidden"></div>
      </div>
    </div>
    <div class="card">
      <h3>My recent requests</h3>
      <table><thead><tr><th>ID</th><th>Dates</th><th>Days</th><th>Status</th></tr></thead>
      <tbody>${reqRows}</tbody></table>
    </div>`;
};

pages.leave.mount = () => {
  document.getElementById("lv-submit").onclick = async () => {
    const msg = document.getElementById("lv-msg");
    msg.classList.add("hidden");
    try {
      await api("/leave/requests", { method: "POST", body: {
        leave_type_code: document.getElementById("lv-type").value,
        start_date: document.getElementById("lv-start").value,
        end_date: document.getElementById("lv-end").value,
        reason: document.getElementById("lv-reason").value || null,
      }});
      render("leave");
    } catch (e) { msg.textContent = e.message; msg.classList.remove("hidden"); }
  };
};

pages.payslip = async () => {
  const p = await api("/payroll/me");
  const t = await api("/payroll/me/13th-month");
  const line = (l, v, strong) => `<tr><td>${l}</td><td style="text-align:right">${strong ? "<strong>" : ""}${peso(v)}${strong ? "</strong>" : ""}</td></tr>`;
  return `
    <h1 class="page-title">Payslip</h1>
    <p class="page-sub">Your pay is computed automatically with PH statutory deductions.</p>
    <div class="grid cols-3">
      <div class="stat"><div class="label">Gross pay</div><div class="value">${peso(p.gross_pay)}</div></div>
      <div class="stat"><div class="label">Total deductions</div><div class="value">${peso(p.total_deductions)}</div></div>
      <div class="stat"><div class="label">Net pay</div><div class="value">${peso(p.net_pay)}</div></div>
    </div>
    <div class="grid cols-2">
      <div class="card"><h3>Breakdown</h3>
        <table>
          ${line("Basic pay", p.basic_pay)}
          ${line("Overtime", p.overtime_pay)}
          ${line("Gross pay", p.gross_pay, true)}
          ${line("SSS contribution", p.sss_ee)}
          ${line("PhilHealth", p.philhealth_ee)}
          ${line("Pag-IBIG", p.pagibig_ee)}
          ${line("Withholding tax (BIR)", p.withholding_tax)}
          ${line("Net pay", p.net_pay, true)}
        </table>
      </div>
      <div class="card"><h3>This year</h3>
        <div class="stat" style="margin-bottom:1rem"><div class="label">Estimated 13th-month pay</div><div class="value">${peso(t.thirteenth_month_pay)}</div></div>
        <button id="dl-payslip">⬇ Download payslip PDF</button>
        <div id="ps-msg" class="error-text hidden"></div>
      </div>
    </div>`;
};

pages.payslip.mount = () => {
  document.getElementById("dl-payslip").onclick = async () => {
    const msg = document.getElementById("ps-msg"); msg.classList.add("hidden");
    try {
      const res = await api("/payroll/me/payslip");
      const blob = await res.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a"); a.href = url; a.download = "payslip.pdf"; a.click();
      URL.revokeObjectURL(url);
    } catch (e) { msg.textContent = e.message; msg.classList.remove("hidden"); }
  };
};

pages.finance = async () => {
  const [claims, loans] = await Promise.all([api("/finance/reimbursements"), api("/finance/loans")]);
  const claimRows = claims.map((c) => `
    <tr><td>${esc(c.category)}</td><td>${esc(c.description || "")}</td><td>${peso(c.amount)}</td>
    <td><span class="badge ${c.status}">${c.status}</span></td></tr>`).join("")
    || `<tr><td colspan="4">No claims filed.</td></tr>`;
  const loanRows = loans.map((l) => `
    <tr><td>${esc(l.loan_type)}</td><td>${peso(l.balance)}</td><td>${peso(l.monthly_amortization)}</td><td>${esc(l.status)}</td></tr>`).join("")
    || `<tr><td colspan="4">No active loans.</td></tr>`;
  return `
    <h1 class="page-title">Finance</h1>
    <p class="page-sub">Reimbursement claims and salary loans, all in one place.</p>
    <div class="grid cols-2">
      <div class="card"><h3>File a reimbursement</h3>
        <label>Category</label>
        <select id="rb-cat"><option>Travel</option><option>Meals</option><option>Medical</option><option>Supplies</option><option>Training</option><option>Other</option></select>
        <label>Amount (PHP)</label><input id="rb-amt" type="number" min="1" step="0.01" />
        <label>Description</label><input id="rb-desc" placeholder="What is this for?" />
        <button class="full" id="rb-submit">Submit claim</button>
        <div id="rb-msg" class="error-text hidden"></div>
      </div>
      <div class="card"><h3>My loans</h3>
        <table><thead><tr><th>Type</th><th>Balance</th><th>Monthly</th><th>Status</th></tr></thead>
        <tbody>${loanRows}</tbody></table>
      </div>
    </div>
    <div class="card"><h3>My reimbursement claims</h3>
      <table><thead><tr><th>Category</th><th>Description</th><th>Amount</th><th>Status</th></tr></thead>
      <tbody>${claimRows}</tbody></table>
    </div>`;
};

pages.finance.mount = () => {
  document.getElementById("rb-submit").onclick = async () => {
    const msg = document.getElementById("rb-msg"); msg.classList.add("hidden");
    try {
      await api("/finance/reimbursements", { method: "POST", body: {
        category: document.getElementById("rb-cat").value,
        amount: parseFloat(document.getElementById("rb-amt").value),
        description: document.getElementById("rb-desc").value || null,
      }});
      render("finance");
    } catch (e) { msg.textContent = e.message; msg.classList.remove("hidden"); }
  };
};

pages.approvals = async () => {
  const reqs = await api("/leave/approvals");
  const rows = reqs.map((r) => `
    <tr><td>#${r.id}</td><td>${r.start_date} → ${r.end_date}</td><td>${r.days}</td>
    <td>
      <button class="secondary" data-act="approve" data-id="${r.id}">Approve</button>
      <button class="ghost" data-act="reject" data-id="${r.id}">Reject</button>
    </td></tr>`).join("") || `<tr><td colspan="4">No pending requests. 🎉</td></tr>`;
  return `
    <h1 class="page-title">Approvals</h1>
    <p class="page-sub">Leave requests awaiting your decision.</p>
    <div class="card"><table>
      <thead><tr><th>ID</th><th>Dates</th><th>Days</th><th>Action</th></tr></thead>
      <tbody>${rows}</tbody></table></div>`;
};

pages.approvals.mount = () => {
  document.querySelectorAll("[data-act]").forEach((b) => (b.onclick = async () => {
    await api(`/leave/requests/${b.dataset.id}/decision`, { method: "POST", body: { approve: b.dataset.act === "approve" } });
    render("approvals");
  }));
};

pages.admin = async () => {
  const s = await api("/admin/stats");
  const deptRows = s.headcount_by_department.map((d) => `<tr><td>${esc(d.department)}</td><td>${d.headcount}</td></tr>`).join("");
  return `
    <h1 class="page-title">HR Dashboard</h1>
    <p class="page-sub">Company-wide HR metrics at a glance.</p>
    <div class="grid cols-3">
      <div class="stat"><div class="label">Headcount</div><div class="value">${s.headcount}</div></div>
      <div class="stat"><div class="label">On probation</div><div class="value">${s.probationary}</div></div>
      <div class="stat"><div class="label">Pending leave</div><div class="value">${s.pending_leave_requests}</div></div>
      <div class="stat"><div class="label">Pending claims</div><div class="value">${s.pending_reimbursements}</div></div>
      <div class="stat"><div class="label">Est. monthly gross</div><div class="value">${peso(s.estimated_monthly_gross_payroll)}</div></div>
      <div class="stat"><div class="label">Est. monthly net</div><div class="value">${peso(s.estimated_monthly_net_payroll)}</div></div>
    </div>
    <div class="card"><h3>Headcount by department</h3>
      <table><thead><tr><th>Department</th><th>Headcount</th></tr></thead><tbody>${deptRows}</tbody></table>
    </div>`;
};

/* ---------------- Router / shell ---------------- */
async function render(page) {
  document.querySelectorAll(".nav-item").forEach((n) => n.classList.toggle("active", n.dataset.page === page));
  const content = document.getElementById("content");
  content.innerHTML = `<div class="notice">Loading…</div>`;
  try {
    content.innerHTML = await pages[page]();
    if (pages[page].mount) pages[page].mount();
  } catch (e) {
    content.innerHTML = `<div class="card error-text">⚠️ ${esc(e.message)}</div>`;
  }
}

function enterApp() {
  document.getElementById("login-view").classList.add("hidden");
  document.getElementById("app-view").classList.remove("hidden");
  document.getElementById("user-name").textContent = state.name || "Employee";
  document.getElementById("user-role").textContent = (state.role || "").replace("_", " ");
  const isManagerOrAdmin = state.role === "manager" || state.role === "hr_admin";
  document.getElementById("nav-approvals").classList.toggle("hidden", !isManagerOrAdmin);
  document.getElementById("nav-admin").classList.toggle("hidden", state.role !== "hr_admin");
  document.querySelectorAll(".nav-item").forEach((n) => (n.onclick = () => render(n.dataset.page)));
  document.getElementById("logout-btn").onclick = logout;
  render("chat");
}

/* ---------------- Bootstrap ---------------- */
document.getElementById("login-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const btn = document.getElementById("login-btn");
  const err = document.getElementById("login-error");
  err.classList.add("hidden"); btn.disabled = true; btn.textContent = "Signing in…";
  try {
    await login(document.getElementById("email").value, document.getElementById("password").value);
    enterApp();
  } catch (e2) { err.textContent = e2.message; err.classList.remove("hidden"); }
  finally { btn.disabled = false; btn.textContent = "Sign in"; }
});

if (state.token) enterApp();
