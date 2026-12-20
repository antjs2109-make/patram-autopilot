"use strict";

const state = {
  seeds: [],
  playbooks: [],
  currentCase: null,
  pendingCorrections: [],
  showReviewForm: true,
};

const $ = (sel) => document.querySelector(sel);
const $$ = (sel) => Array.from(document.querySelectorAll(sel));

function esc(v) {
  return String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}

async function api(path, opts = {}) {
  const res = await fetch(path, { headers: { "Content-Type": "application/json" }, ...opts });
  let body = null;
  try { body = await res.json(); } catch (e) { body = null; }
  if (!res.ok) {
    let detail = "HTTP " + res.status;
    if (body && body.detail) detail = typeof body.detail === "string" ? body.detail : JSON.stringify(body.detail);
    throw new Error(detail);
  }
  return body;
}

let toastTimer = null;
function toast(msg) {
  const el = $("#toast");
  el.textContent = msg;
  el.hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { el.hidden = true; }, 2600);
}

function decisionClass(d) {
  if (d === "PASS" || d === "APPROVED") return "pass";
  if (d === "FAIL" || d === "REJECTED") return "fail";
  return "abstain";
}

function moneyStr(m) {
  const sym = m.currency === "USD" ? "$" : m.currency === "INR" ? "₹" : "";
  const n = Number(m.amount);
  return sym + n.toLocaleString("en-US", { maximumFractionDigits: 2 });
}

function valueStr(v) {
  if (v === null || v === undefined) return "—";
  if (typeof v === "object" && "amount" in v) return moneyStr(v);
  if (v === true) return "Yes";
  if (v === false) return "No";
  return String(v);
}

function fieldDisplay(fv) {
  if (fv.status === "missing") return "— (missing)";
  if (fv.status === "unreadable") return "(unreadable — not guessed)";
  if (fv.status === "low_confidence") {
    const p = Math.round(fv.confidence * 100) + "%";
    return fv.value === null || fv.value === undefined
      ? `(unconfirmed, OCR confidence ${fv.confidence.toFixed(2)})`
      : `${valueStr(fv.value)} (unconfirmed ${fv.confidence.toFixed(2)})`;
  }
  return valueStr(fv.value);
}

/* ------------------------------------------------------------------ tabs */

function switchTab(name) {
  $$(".tab").forEach((b) => b.classList.toggle("active", b.dataset.tab === name));
  ["intake", "case", "cases", "eval"].forEach((v) => { $("#view-" + v).hidden = v !== name; });
  window.scrollTo({ top: 0 });
  if (name === "cases") loadCases();
  if (name === "case") renderCase(state.currentCase);
}

function setCurrentCase(c) {
  state.currentCase = c;
  state.pendingCorrections = [];
  state.showReviewForm = true;
}

/* ------------------------------------------------------------------ seeds */

function renderSeeds() {
  const grid = $("#seed-grid");
  grid.innerHTML = state.seeds.map((s) => `
    <article class="seed-card" data-testid="seed-${esc(s.id)}">
      <span class="seed-badge">${esc(s.playbook_id)}</span>
      <h3>${esc(s.title)}</h3>
      <p>${esc(s.subtitle)}</p>
      <div class="seed-docs">${s.documents.map((d) => `<span class="doc-tag">${esc(d.name)}</span>`).join("")}</div>
      <button class="btn primary" type="button" data-seed="${esc(s.id)}" data-testid="run-seed-${esc(s.id)}">Run pipeline →</button>
    </article>`).join("");
  grid.querySelectorAll("[data-seed]").forEach((btn) => {
    btn.addEventListener("click", () => runSeed(btn.dataset.seed, btn));
  });
}

async function runSeed(seedId, btn) {
  const old = btn.textContent;
  btn.disabled = true;
  btn.textContent = "Running…";
  try {
    const c = await api(`/api/seeds/${encodeURIComponent(seedId)}`, { method: "POST", body: "{}" });
    setCurrentCase(c);
    switchTab("case");
    refreshCasesCount();
  } catch (e) {
    toast("Error: " + e.message);
  } finally {
    btn.disabled = false;
    btn.textContent = old;
  }
}

/* --------------------------------------------------------------- raw input */

async function runRaw() {
  const text = $("#raw-input").value;
  const errEl = $("#raw-error");
  errEl.hidden = true;
  if (!text.trim()) { errEl.textContent = "Paste a document or a JSON pack first."; errEl.hidden = false; return; }
  const btn = $("#raw-run");
  btn.disabled = true;
  try {
    const payload = { text, playbook_id: $("#playbook-select").value, title: null, as_of: null };
    const c = await api("/api/cases/raw", { method: "POST", body: JSON.stringify(payload) });
    setCurrentCase(c);
    switchTab("case");
    refreshCasesCount();
  } catch (e) {
    errEl.textContent = e.message;
    errEl.hidden = false;
  } finally {
    btn.disabled = false;
  }
}

async function loadJsonSample() {
  try {
    const res = await fetch("/api/samples/json-pack");
    const txt = await res.text();
    $("#raw-input").value = txt;
    $("#playbook-select").value = "vendor-compliance";
    toast("JSON sample loaded — press Run pipeline");
  } catch (e) {
    toast("Could not load sample: " + e.message);
  }
}

/* ------------------------------------------------------------------- case */

function renderCase(c) {
  const root = $("#case-root");
  const empty = $("#case-empty");
  if (!c) {
    empty.hidden = false;
    root.innerHTML = "";
    return;
  }
  empty.hidden = true;

  const m = c.machine_result;
  const f = c.final_result;
  const hr = c.human_review;
  const correctionsApplied = Object.keys(c.applied_corrections || {}).length > 0;
  const dcls = decisionClass(m.decision);

  const stagesHtml = f.stages.map((s) => `
    <div class="stage ${esc(s.status)}" data-testid="stage-${esc(s.id)}">
      <div class="stage-top"><span class="stage-num">${esc(s.index)}</span><span>${esc(s.title)}</span>
        <span class="badge ${esc(s.status)}">${esc(s.status === "queued" ? "queued" : s.status === "attention" ? "attention" : "done")}</span></div>
      <div class="stage-sub">${esc(s.subtitle)}</div>
      <div class="stage-detail">${esc(s.detail)}</div>
    </div>`).join("");

  const docsHtml = f.documents.map((doc) => {
    const fieldRows = Object.values(doc.fields).map((fv) => `
      <tr class="status-${esc(fv.status)}">
        <td>${esc(fv.label)}</td>
        <td class="fv-val">${esc(fieldDisplay(fv))}</td>
        <td>${fv.status === "ok" ? Math.round(fv.confidence * 100) + "%" : `<span class="badge ${esc(fv.status)}">${esc(fv.status.replace("_", " "))}</span>`}</td>
      </tr>`).join("");
    const table = fieldRows
      ? `<table class="fields"><thead><tr><th>Field</th><th>Value</th><th>Conf.</th></tr></thead><tbody>${fieldRows}</tbody></table>`
      : `<div class="hint">No schema fields for this document type (non-blocking supporting document).</div>`;
    return `
      <div class="doc-card kind-${esc(doc.kind === "other" ? "other" : "known")}" data-testid="doc-card" data-doc-kind="${esc(doc.kind)}">
        <div class="doc-head">
          <span class="doc-name">${esc(doc.name)}</span>
          <span class="kind-chip" data-testid="doc-kind">${esc(doc.kind_label)}</span>
          <span class="conf">${Math.round(doc.kind_confidence * 100)}%</span>
        </div>
        <div class="doc-reason">${esc(doc.kind_reason)}</div>
        ${table}
        ${doc.notes.length ? `<div class="hint">${doc.notes.map(esc).join(" · ")}</div>` : ""}
      </div>`;
  }).join("");

  const checksHtml = f.checks.map((ck) => `
    <tr class="check-row check-${esc(ck.status)}" data-testid="check-row" data-status="${esc(ck.status)}">
      <td><div class="rule-id">${esc(ck.rule_id)}</div></td>
      <td><span class="badge ${esc(ck.status)}">${esc(ck.status)}</span></td>
      <td><div class="check-name">${esc(ck.name)}</div></td>
      <td><div class="check-msg">${esc(ck.message)}</div>
        ${ck.expected || ck.actual ? `<div class="check-actual">expected: ${esc(ck.expected ?? "—")} · actual: ${esc(ck.actual ?? "—")}</div>` : ""}</td>
      <td>${ck.reason_code ? `<span class="code-chip">${esc(ck.reason_code)}</span>` : `<span class="hint">—</span>`}</td>
    </tr>`).join("");

  const formFieldsHtml = f.form.fields.map((ff) => `
    <div class="form-field st-${esc(ff.status)}">
      <div class="fl">${esc(ff.label)}</div>
      <div class="fv">${esc(ff.value)}</div>
    </div>`).join("");

  let reviewHtml;
  if (hr) {
    const corr = hr.corrections && Object.keys(hr.corrections).length
      ? `<div class="hint">Corrections: ${Object.entries(hr.corrections).map(([k, v]) => `<code>${esc(k)} = ${esc(v)}</code>`).join(" ")}</div>`
      : "";
    reviewHtml = `
      <div class="review-record ${hr.overrode_machine ? "overridden" : ""}" data-testid="review-record">
        <div><b data-testid="human-outcome">${esc(hr.final_decision)}</b> · reviewer: ${esc(hr.reviewer)} · ${esc(hr.reviewed_at)}</div>
        <div class="hint">machine decision: ${esc(hr.machine_decision)} → after corrections: ${esc(hr.decision_after_corrections)} → human: ${esc(hr.final_decision)} ${hr.overrode_machine ? "(override recorded)" : ""}</div>
        <div>Note: ${esc(hr.note || "—")}</div>
        ${corr}
      </div>
      ${state.showReviewForm ? buildReviewForm() : `<button class="btn ghost" type="button" id="review-again" data-testid="review-again">Review again</button>`}`;
  } else {
    reviewHtml = buildReviewForm();
  }

  const auditHtml = (c.audit || []).map((e) => `
    <li class="audit-item" data-testid="audit-item" data-event="${esc(e.event)}">
      <span class="audit-ts">${esc(String(e.ts).slice(11, 19))}</span>
      <span class="audit-ev">${esc(e.event)}</span>
      <span class="audit-actor">${esc(e.actor)}</span>
      <span class="audit-detail">${esc(JSON.stringify(e.detail).slice(0, 240))}</span>
    </li>`).join("");

  root.innerHTML = `
    <div class="case-head">
      <div>
        <h1 class="case-title">${esc(c.title)}</h1>
        <div class="case-meta">${esc(c.playbook_name)} · check date <b>${esc(c.as_of)}</b> · ${esc(c.case_id)} · mode: ${esc(m.mode)} · source: ${esc(c.source)}</div>
      </div>
      <button class="btn ghost" type="button" id="back-to-intake">← Back to intake</button>
    </div>

    <div class="decision-banner ${dcls}" data-testid="decision-banner" data-decision="${esc(m.decision)}">
      <div class="decision-word" data-testid="decision-text">${esc(m.decision)}</div>
      <div class="decision-body">
        <div class="decision-label">${esc(m.decision === "PASS" ? "APPROVED — AUTO-CLEARED (pending reviewer sign-off)" : m.decision === "FAIL" ? "REJECTED — RETURN TO VENDOR" : "REFERRED TO HUMAN REVIEW")}</div>
        <div class="decision-summary" data-testid="decision-summary">${esc(m.summary)}</div>
        <div class="reason-codes" data-testid="reason-codes">${m.reason_codes.map((rc) => `<span class="code-chip">${esc(rc)}</span>`).join("")}</div>
      </div>
    </div>

    ${hr ? "" : `<div class="hint" style="margin:-.5rem 0 .9rem">Machine decision. Use stage 4 below to record a human decision (approve / reject / request documents) — every action is appended to the audit log.</div>`}

    <div class="stepper" data-testid="stepper">${stagesHtml}</div>

    <section class="card">
      <h2>① Documents read <span class="hint">Classify &amp; Extract · ${f.documents.length} document(s)${correctionsApplied ? " · re-validated after human corrections" : ""}</span></h2>
      <div class="doc-grid">${docsHtml}</div>
    </section>

    <section class="card">
      <h2>② Check rules <span class="hint">${f.checks.length} rule(s) · ${f.checks.filter((x) => x.status === "pass").length} pass · ${f.checks.filter((x) => x.status === "fail").length} fail · ${f.checks.filter((x) => x.status === "abstain").length} abstain</span></h2>
      <div style="overflow-x:auto">
        <table class="checks" data-testid="checks-table">
          <thead><tr><th>Rule</th><th>Status</th><th>Check</th><th>Message</th><th>Reason code</th></tr></thead>
          <tbody>${checksHtml}</tbody>
        </table>
      </div>
    </section>

    <section class="card">
      <h2>③ Auto-filled form <span class="hint">${esc(f.form.form_id)}</span></h2>
      <div class="form-title" data-testid="form-title">${esc(f.form.title)}</div>
      <div class="form-grid" data-testid="form-grid">${formFieldsHtml}</div>
      <details>
        <summary>Markdown version (copy / export)</summary>
        <pre data-testid="form-markdown">${esc(f.form.markdown)}</pre>
      </details>
    </section>

    <section class="card">
      <h2>④ Human review gate <span class="hint">Human-in-the-loop · append-only audit log</span></h2>
      ${reviewHtml}
    </section>

    <section class="card">
      <h2>Audit log <span class="hint">${(c.audit || []).length} entr${(c.audit || []).length === 1 ? "y" : "ies"}</span></h2>
      <ol class="audit-list" data-testid="audit-list">${auditHtml}</ol>
    </section>`;

  bindCaseHandlers(c);
}

function buildReviewForm() {
  return `
    <form id="review-form" data-testid="review-form">
      <div class="row wrap">
        <label for="review-action">Decision</label>
        <select id="review-action" data-testid="review-action">
          <option value="">— select —</option>
          <option value="approve">Approve → APPROVED</option>
          <option value="reject">Reject → REJECTED</option>
          <option value="request_documents">Request more documents → DOCUMENTS_REQUESTED</option>
        </select>
        <label for="reviewer-name">Reviewer</label>
        <input id="reviewer-name" data-testid="reviewer-name" placeholder="e.g. A. Sharma (Compliance)"/>
      </div>
      <label for="review-note">Note</label>
      <textarea id="review-note" data-testid="review-note" rows="2" placeholder="Reason for the decision (kept in the audit log)"></textarea>
      <div class="corrections">
        <div class="hint">Optional field correction — re-runs validation with your value. Path format <code>kind.field</code>, e.g. <code>safety_certificate.valid_until</code> or <code>insurance_coi.coverage_limit</code>.</div>
        <div class="row wrap">
          <input id="correction-path" data-testid="correction-path" placeholder="kind.field"/>
          <input id="correction-value" data-testid="correction-value" placeholder="corrected value"/>
          <button class="btn ghost" type="button" id="add-correction" data-testid="add-correction">Add correction</button>
        </div>
        <ul id="correction-list" data-testid="correction-list"></ul>
      </div>
      <div class="row">
        <button class="btn primary" type="submit" data-testid="review-submit">Record human decision</button>
      </div>
      <div id="review-error" class="error" data-testid="review-error" hidden></div>
    </form>`;
}

function renderCorrectionList() {
  const ul = $("#correction-list");
  if (!ul) return;
  ul.innerHTML = state.pendingCorrections.map(([k, v]) => `<li><code>${esc(k)}</code> = <code>${esc(v)}</code></li>`).join("");
}

function bindCaseHandlers(c) {
  const back = $("#back-to-intake");
  if (back) back.addEventListener("click", () => switchTab("intake"));
  const again = $("#review-again");
  if (again) again.addEventListener("click", () => { state.showReviewForm = true; renderCase(state.currentCase); });
  const addBtn = $("#add-correction");
  if (addBtn) {
    addBtn.addEventListener("click", () => {
      const p = $("#correction-path").value.trim();
      const v = $("#correction-value").value.trim();
      if (!p || !v) { toast("Enter both a field path and a corrected value"); return; }
      state.pendingCorrections.push([p, v]);
      $("#correction-path").value = "";
      $("#correction-value").value = "";
      renderCorrectionList();
    });
  }
  const form = $("#review-form");
  if (form) {
    form.addEventListener("submit", async (ev) => {
      ev.preventDefault();
      const errEl = $("#review-error");
      errEl.hidden = true;
      const action = $("#review-action").value;
      const reviewer = $("#reviewer-name").value.trim();
      const note = $("#review-note").value.trim();
      if (!action) { errEl.textContent = "Select a decision (approve / reject / request_documents)."; errEl.hidden = false; return; }
      if (!reviewer) { errEl.textContent = "Reviewer name is required."; errEl.hidden = false; return; }
      const corrections = {};
      state.pendingCorrections.forEach(([k, v]) => { corrections[k] = v; });
      const p = $("#correction-path").value.trim();
      const v = $("#correction-value").value.trim();
      if (p && v) corrections[p] = v;
      try {
        const updated = await api(`/api/cases/${encodeURIComponent(c.case_id)}/review`, {
          method: "POST",
          body: JSON.stringify({ action, reviewer, note, corrections }),
        });
        state.currentCase = updated;
        state.pendingCorrections = [];
        state.showReviewForm = false;
        renderCase(updated);
        refreshCasesCount();
        toast("Human decision recorded in the audit log");
      } catch (e) {
        errEl.textContent = e.message;
        errEl.hidden = false;
      }
    });
  }
}

/* ------------------------------------------------------------------ cases */

async function refreshCasesCount() {
  try {
    const data = await api("/api/cases");
    $("#cases-count").textContent = data.cases.length;
  } catch (e) { /* non-fatal */ }
}

async function loadCases() {
  const el = $("#cases-list");
  try {
    const data = await api("/api/cases");
    $("#cases-count").textContent = data.cases.length;
    if (!data.cases.length) {
      el.innerHTML = `<div class="empty">No cases yet — run a seed pack from the Intake tab.</div>`;
      return;
    }
    const rows = data.cases.map((c) => `
      <tr data-testid="case-row" data-case-id="${esc(c.case_id)}">
        <td><button class="link-btn" type="button" data-open="${esc(c.case_id)}">${esc(c.title)}</button><div class="hint">${esc(c.case_id)} · ${esc(c.source)}</div></td>
        <td>${esc(c.playbook_name)}</td>
        <td>${c.doc_count}</td>
        <td><span class="badge ${decisionClass(c.machine_decision)}">${esc(c.machine_decision)}</span></td>
        <td>${c.status === "human_reviewed" ? `<span class="badge ok">${esc(c.decision)}</span>` : `<span class="hint">awaiting review</span>`}</td>
        <td class="hint">${esc(c.created_at)}</td>
      </tr>`).join("");
    el.innerHTML = `<table class="cases" data-testid="cases-table">
      <thead><tr><th>Case</th><th>Playbook</th><th>Docs</th><th>Machine</th><th>Human</th><th>Created</th></tr></thead>
      <tbody>${rows}</tbody></table>`;
    el.querySelectorAll("[data-open]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        try {
          const c = await api(`/api/cases/${encodeURIComponent(btn.dataset.open)}`);
          setCurrentCase(c);
          switchTab("case");
        } catch (e) { toast("Error: " + e.message); }
      });
    });
  } catch (e) {
    el.innerHTML = `<div class="error">${esc(e.message)}</div>`;
  }
}

/* -------------------------------------------------------------- evaluation */

async function runEval() {
  const btn = $("#run-eval");
  btn.disabled = true;
  try {
    const rep = await api("/api/eval/run", { method: "POST", body: "{}" });
    renderEval(rep);
  } catch (e) {
    $("#eval-summary").className = "eval-summary bad";
    $("#eval-summary").textContent = "Error: " + e.message;
  } finally {
    btn.disabled = false;
  }
}

function renderEval(rep) {
  const sum = $("#eval-summary");
  sum.className = "eval-summary " + (rep.all_ok ? "ok" : "bad");
  sum.textContent = `${rep.passed}/${rep.total} exact match · decision accuracy ${(rep.decision_accuracy * 100).toFixed(0)}% · reason-code match ${(rep.code_exact_match * 100).toFixed(0)}%`;

  const dist = rep.distribution_actual || {};
  let html = `
    <div class="eval-metrics">
      <div class="metric ${rep.all_ok ? "pass" : "bad"}"><div class="m-val">${rep.passed}/${rep.total}</div><div class="m-label">exact match (decision + codes)</div></div>
      <div class="metric"><div class="m-val">${(rep.decision_accuracy * 100).toFixed(0)}%</div><div class="m-label">decision accuracy</div></div>
      <div class="metric"><div class="m-val">${(rep.code_exact_match * 100).toFixed(0)}%</div><div class="m-label">reason-code exact match</div></div>
      <div class="metric"><div class="m-val">${dist.PASS || 0} / ${dist.FAIL || 0} / ${dist.ABSTAIN || 0}</div><div class="m-label">PASS / FAIL / ABSTAIN (actual)</div></div>
    </div>
    <div style="overflow-x:auto">
    <table class="eval" data-testid="eval-table">
      <thead><tr><th>Case</th><th>Scenario</th><th>Expected</th><th>Actual</th><th>Expected reasons</th><th>Actual reasons</th><th>Result</th></tr></thead>
      <tbody>`;
  for (const r of rep.rows) {
    html += `
      <tr data-testid="eval-row" data-ok="${r.ok}" data-case="${esc(r.id)}" class="${r.ok ? "row-ok" : "row-bad"}">
        <td><b>${esc(r.id)}</b></td>
        <td>${esc(r.title)}</td>
        <td><span class="badge ${decisionClass(r.expected_decision)}">${esc(r.expected_decision)}</span></td>
        <td><span class="badge ${decisionClass(r.actual_decision)}">${esc(r.actual_decision)}</span></td>
        <td class="codes">${esc(r.expected_codes.join(", "))}</td>
        <td class="codes">${esc(r.actual_codes.join(", "))}</td>
        <td><b>${r.ok ? "PASS" : "FAIL"}</b></td>
      </tr>`;
  }
  html += `</tbody></table></div>`;
  $("#eval-root").innerHTML = html;
}

/* -------------------------------------------------------------------- init */

async function init() {
  $$(".tab").forEach((b) => b.addEventListener("click", () => switchTab(b.dataset.tab)));
  $("#raw-run").addEventListener("click", runRaw);
  $("#load-json-sample").addEventListener("click", loadJsonSample);
  $("#run-eval").addEventListener("click", runEval);

  try {
    const [health, pb, seeds] = await Promise.all([api("/api/health"), api("/api/playbooks"), api("/api/seeds")]);
    state.playbooks = pb.playbooks;
    state.seeds = seeds.seeds;
    $("#mode-pill").textContent = health.llm_enabled
      ? "LLM-assisted extraction"
      : "keyless · deterministic (no API key)";
    $("#playbook-select").innerHTML = pb.playbooks
      .map((p) => `<option value="${esc(p.id)}">${esc(p.name)}</option>`).join("");
    renderSeeds();
    refreshCasesCount();
  } catch (e) {
    toast("Failed to initialise: " + e.message);
  }
}

document.addEventListener("DOMContentLoaded", init);
