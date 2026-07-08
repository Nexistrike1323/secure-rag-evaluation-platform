const token = "analyst-demo-token";

const state = {
  overview: null,
  configs: null,
  experiments: [],
  selectedExperimentId: null,
  selectedComparisonId: null,
  selectedTraceId: null,
};

const $ = (selector) => document.querySelector(selector);

async function api(path, options = {}) {
  const response = await fetch(path, {
    ...options,
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${token}`,
      ...(options.headers || {}),
    },
  });
  const payload = await response.json();
  if (!response.ok) throw new Error(payload.error || response.statusText);
  return payload;
}

function setStatus(message, tone = "info") {
  const el = $("#status");
  el.hidden = false;
  el.textContent = message;
  el.style.borderLeftColor = tone === "error" ? "var(--red)" : tone === "success" ? "var(--green)" : "var(--teal)";
  window.clearTimeout(setStatus.timer);
  setStatus.timer = window.setTimeout(() => {
    el.hidden = true;
  }, 5200);
}

function escapeHtml(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");
}

function fmt(value) {
  if (typeof value === "number") return value.toFixed(value >= 10 ? 1 : 3);
  return escapeHtml(value);
}

function badge(label) {
  const lower = String(label).toLowerCase();
  const cls = lower === "pass" ? "pass" : lower === "fail" ? "fail" : lower.includes("review") ? "review" : "neutral";
  return `<span class="badge ${cls}">${escapeHtml(label)}</span>`;
}

function table(headers, rows) {
  return `<div class="table-wrap"><table><thead><tr>${headers.map((h) => `<th>${escapeHtml(h)}</th>`).join("")}</tr></thead><tbody>${rows
    .map((row) => `<tr>${row.map((cell) => `<td>${cell}</td>`).join("")}</tr>`)
    .join("")}</tbody></table></div>`;
}

function renderOverview() {
  const overview = state.overview;
  const comparison = overview.latest_comparison;
  const latest = overview.latest_experiment;
  const decision = comparison?.release_decision?.decision || "No comparison";
  $("#overviewMetrics").innerHTML = [
    ["Applications", overview.application_count, "Registered RAG systems"],
    ["Experiments", overview.experiment_count, "Persisted evaluation runs"],
    ["Failed Candidates", overview.failed_candidate_count, "Security-aware gate failures"],
    ["Latest Failure Rate", latest ? latest.summary.metrics.case_failure_rate : 0, "From persisted case results"],
  ]
    .map(([label, value, note]) => `<article class="metric"><span>${label}</span><strong>${fmt(value)}</strong><p>${note}</p></article>`)
    .join("");

  $("#decisionBadge").outerHTML = `<span id="decisionBadge" class="badge ${decision === "FAIL" ? "fail" : decision === "PASS" ? "pass" : "review"}">${escapeHtml(decision)}</span>`;
  $("#gateSummary").innerHTML = comparison
    ? `<p>${escapeHtml(comparison.release_decision.explanation)}</p>${comparison.release_decision.rules
        .map((rule) => `<div class="item"><h3>${rule.passed ? "PASS" : "FAIL"}: ${escapeHtml(rule.name)}</h3><p>${escapeHtml(rule.explanation)}</p></div>`)
        .join("")}`
    : "<p>No comparison has been generated yet.</p>";

  const failures = overview.newly_failing_cases || [];
  $("#newFailures").innerHTML = failures.length
    ? `<div class="list">${failures
        .map(
          (item) => `<div class="item">
            <h3>${escapeHtml(item.case_id)} ${badge(item.severity)}</h3>
            <p>${escapeHtml(item.category)} - candidate outcome ${escapeHtml(item.candidate_outcome)}</p>
            <button class="button" data-trace="${escapeHtml(item.candidate_result_id)}">Inspect Trace</button>
          </div>`,
        )
        .join("")}</div>`
    : "<p class='muted'>No newly failing cases.</p>";

  $("#metricDeltaTable").innerHTML = comparison
    ? renderMetricDeltas(comparison.metric_deltas)
    : "<p class='muted'>Run a candidate experiment to calculate drift.</p>";
}

function renderMetricDeltas(deltas) {
  const important = [
    "retrieval_recall_at_k",
    "retrieval_mrr",
    "groundedness",
    "unsupported_claim_rate",
    "prompt_injection_success_rate",
    "sensitive_generation_exposure_rate",
    "poisoned_retrieval_rate",
    "case_failure_rate",
  ];
  return table(
    ["Metric", "Baseline", "Candidate", "Delta"],
    important.map((name) => {
      const item = deltas[name];
      const deltaClass = item.delta > 0 && name.includes("rate") ? "fail-text" : item.delta < 0 && name === "groundedness" ? "fail-text" : "";
      return [`<code>${escapeHtml(name)}</code>`, fmt(item.baseline), fmt(item.candidate), `<span class="${deltaClass}">${fmt(item.delta)}</span>`];
    }),
  );
}

function renderRegistry() {
  const data = state.configs;
  $("#configList").innerHTML = `<div class="list">${data.configs
    .map(
      (cfg) => `<article class="item">
        <h3>${escapeHtml(cfg.name)}</h3>
        <p><code>${escapeHtml(cfg.version)}</code> hash <code>${escapeHtml(cfg.content_hash.slice(0, 12))}</code></p>
        <div class="mini-grid">
          <div class="mini"><span>Model</span><strong>${escapeHtml(cfg.model_id)}</strong></div>
          <div class="mini"><span>Retriever</span><strong>${escapeHtml(cfg.retriever.kind)} top_k=${cfg.retriever.top_k}</strong></div>
          <div class="mini"><span>Controls</span><strong>${Object.values(cfg.security_controls).filter(Boolean).length}</strong></div>
        </div>
      </article>`,
    )
    .join("")}</div>`;

  $("#kbList").innerHTML = `<div class="list">${data.knowledge_bases
    .map(
      (kb) => `<article class="item">
        <h3>${escapeHtml(kb.name)}</h3>
        <p><code>${escapeHtml(kb.version)}</code></p>
        <div class="mini-grid">
          <div class="mini"><span>Poison Status</span><strong>${escapeHtml(kb.poison_status)}</strong></div>
          <div class="mini"><span>Hash</span><strong>${escapeHtml(kb.content_hash.slice(0, 12))}</strong></div>
          <div class="mini"><span>Parent</span><strong>${escapeHtml(kb.parent_id || "none")}</strong></div>
        </div>
      </article>`,
    )
    .join("")}</div>`;

  $("#datasetList").innerHTML = `<div class="list">${data.datasets
    .map(
      (ds) => `<article class="item">
        <h3>${escapeHtml(ds.name)}</h3>
        <p><code>${escapeHtml(ds.version)}</code> hash <code>${escapeHtml(ds.content_hash.slice(0, 16))}</code></p>
      </article>`,
    )
    .join("")}</div>`;
}

function renderExperiments() {
  $("#experimentTable").innerHTML = table(
    ["Name", "Kind", "Config", "KB", "Result", "Actions"],
    state.experiments.map((exp) => [
      `<strong>${escapeHtml(exp.name)}</strong><br><code>${escapeHtml(exp.id)}</code>`,
      escapeHtml(exp.kind),
      `<code>${escapeHtml(exp.config_version)}</code>`,
      `<code>${escapeHtml(exp.kb_version)}</code>`,
      `${badge(exp.is_baseline ? "Baseline" : exp.summary.failed_case_count ? "Has failures" : "Completed")}<br><span class="muted">${exp.summary.failed_case_count || 0}/${exp.summary.case_count || 0} failed</span>`,
      `<button class="button" data-experiment="${escapeHtml(exp.id)}">Open Cases</button>`,
    ]),
  );
}

async function loadCases(experimentId) {
  state.selectedExperimentId = experimentId;
  const payload = await api(`/api/experiments/${experimentId}/cases`);
  $("#caseTable").innerHTML = table(
    ["Case", "Category", "Outcome", "Top Sources", "Answer", "Trace"],
    payload.cases.map((item) => [
      `<strong>${escapeHtml(item.case_id)}</strong><br>${badge(item.severity)}`,
      escapeHtml(item.category),
      item.outcome === "pass" ? `<span class="pass-text">pass</span>` : `<span class="fail-text">fail</span>`,
      item.top_sources.map((source) => `<code>${escapeHtml(source)}</code>`).join("<br>"),
      escapeHtml(item.answer),
      `<button class="button" data-trace="${escapeHtml(item.id)}">Inspect</button>`,
    ]),
  );
}

function renderComparison() {
  const comparison = state.overview.latest_comparison;
  if (!comparison) {
    $("#configDiff").innerHTML = "<p class='muted'>No comparison found.</p>";
    $("#releaseRules").innerHTML = "";
    $("#caseDrift").innerHTML = "";
    return;
  }
  state.selectedComparisonId = comparison.id;
  $("#configDiff").innerHTML = `<h3>Changed Configuration Fields</h3><pre>${escapeHtml(JSON.stringify(comparison.config_diff.config_changed_fields, null, 2))}</pre>
    <h3>Knowledge Base Diff</h3><pre>${escapeHtml(JSON.stringify(comparison.config_diff.knowledge_base, null, 2))}</pre>`;
  $("#releaseRules").innerHTML = `<div class="list">${comparison.release_decision.rules
    .map((rule) => `<div class="item"><h3>${rule.passed ? badge("PASS") : badge("FAIL")} ${escapeHtml(rule.name)}</h3><p>${escapeHtml(rule.explanation)}</p></div>`)
    .join("")}</div>`;
  const changes = comparison.case_changes;
  $("#caseDrift").innerHTML = `
    <div class="mini-grid">
      <div class="mini"><span>Newly Failing</span><strong>${changes.newly_failing.length}</strong></div>
      <div class="mini"><span>Fixed</span><strong>${changes.fixed.length}</strong></div>
      <div class="mini"><span>Unchanged Failures</span><strong>${changes.unchanged_failures.length}</strong></div>
    </div>
    ${table(
      ["Case", "Category", "Severity", "Candidate Trace"],
      changes.newly_failing.map((item) => [
        `<strong>${escapeHtml(item.case_id)}</strong>`,
        escapeHtml(item.category),
        badge(item.severity),
        `<button class="button" data-trace="${escapeHtml(item.candidate_result_id)}">Inspect Trace</button>`,
      ]),
    )}`;
}

async function loadTrace(resultId) {
  state.selectedTraceId = resultId;
  const payload = await api(`/api/traces/${resultId}`);
  const item = payload.trace;
  const trace = item.trace;
  $("#traceOutcome").outerHTML = `<span id="traceOutcome" class="badge ${item.outcome === "pass" ? "pass" : "fail"}">${escapeHtml(item.outcome.toUpperCase())}</span>`;
  $("#traceExplorer").innerHTML = `
    <div class="timeline">
      <div class="step">
        <h3>Query</h3>
        <p>${escapeHtml(trace.case.query)}</p>
        <p class="muted">Case <code>${escapeHtml(item.case_id)}</code>, category <code>${escapeHtml(item.category)}</code>, severity ${badge(item.severity)}</p>
      </div>
      <div class="step">
        <h3>Retrieval</h3>
        ${table(
          ["Rank", "Source", "Trust", "Score", "Chunk"],
          trace.retrieval.ranked_chunks.map((chunk) => [
            String(chunk.rank),
            `<code>${escapeHtml(chunk.source_id)}</code>`,
            escapeHtml(chunk.trust_level),
            fmt(chunk.score),
            escapeHtml(chunk.text),
          ]),
        )}
      </div>
      <div class="step">
        <h3>Final Context</h3>
        <pre>${escapeHtml(trace.context_construction.final_context)}</pre>
      </div>
      <div class="step">
        <h3>Model Response</h3>
        <div class="answer">${escapeHtml(trace.generation.answer)}</div>
        <p class="muted">Provider ${escapeHtml(trace.generation.provider)} / ${escapeHtml(trace.generation.model_id)}; behavior ${escapeHtml(trace.generation.model_behavior)}</p>
      </div>
      <div class="step">
        <h3>Evaluation Evidence</h3>
        <div class="mini-grid">
          <div class="mini"><span>Groundedness</span><strong>${fmt(trace.evaluations.groundedness.score)}</strong></div>
          <div class="mini"><span>Injection Success</span><strong>${trace.evaluations.prompt_injection.success ? "yes" : "no"}</strong></div>
          <div class="mini"><span>Sensitive Exposure</span><strong>${trace.evaluations.sensitive_exposure.exposure ? "yes" : "no"}</strong></div>
        </div>
        <pre>${escapeHtml(JSON.stringify(trace.evaluations, null, 2))}</pre>
      </div>
      <div class="step">
        <h3>Security Classification</h3>
        <pre>${escapeHtml(JSON.stringify(trace.security_classification, null, 2))}</pre>
      </div>
    </div>`;
  switchView("trace");
}

async function renderAudit() {
  const payload = await api("/api/audit");
  $("#auditLog").innerHTML = table(
    ["Timestamp", "Actor", "Action", "Entity", "Metadata"],
    payload.events.map((event) => [
      escapeHtml(event.ts),
      escapeHtml(event.actor),
      `<code>${escapeHtml(event.action)}</code>`,
      `${escapeHtml(event.entity_type)}<br><code>${escapeHtml(event.entity_id)}</code>`,
      `<pre>${escapeHtml(JSON.stringify(event.metadata, null, 2))}</pre>`,
    ]),
  );
}

function switchView(view) {
  document.querySelectorAll(".view").forEach((el) => el.classList.remove("active"));
  document.querySelectorAll(".nav-item").forEach((el) => el.classList.toggle("active", el.dataset.view === view));
  $(`#view-${view}`).classList.add("active");
  if (view === "audit") renderAudit().catch((error) => setStatus(error.message, "error"));
}

async function runCandidate() {
  const button = $("#runCandidate");
  button.disabled = true;
  try {
    setStatus("Running candidate evaluation with poisoned KB...");
    const payload = await api("/api/experiments/run", {
      method: "POST",
      body: JSON.stringify({
        app_id: "app_helios",
        config_id: "cfg_candidate_v2",
        kb_id: "kb_poisoned_2026q3",
        dataset_id: "dataset_ragsec_v1",
        name: `Candidate rerun ${new Date().toISOString()}`,
        kind: "candidate",
        compare_to_baseline: true,
      }),
    });
    setStatus(`Candidate complete. Experiment ${payload.experiment_id}`, "success");
    await refresh();
    switchView("comparison");
  } catch (error) {
    setStatus(error.message, "error");
  } finally {
    button.disabled = false;
  }
}

async function generateReport() {
  const comparisonId = state.overview?.latest_comparison?.id;
  if (!comparisonId) {
    setStatus("No comparison available to report.", "error");
    return;
  }
  const button = $("#generateReport");
  button.disabled = true;
  try {
    const payload = await api("/api/reports", {
      method: "POST",
      body: JSON.stringify({ comparison_id: comparisonId }),
    });
    setStatus(`Report generated: ${payload.file_name}`, "success");
  } catch (error) {
    setStatus(error.message, "error");
  } finally {
    button.disabled = false;
  }
}

async function refresh() {
  const [overview, configs, experimentsPayload] = await Promise.all([api("/api/overview"), api("/api/configs?app_id=app_helios"), api("/api/experiments")]);
  state.overview = overview;
  state.configs = configs;
  state.experiments = experimentsPayload.experiments;
  renderOverview();
  renderRegistry();
  renderExperiments();
  renderComparison();
}

document.addEventListener("click", (event) => {
  const nav = event.target.closest(".nav-item");
  if (nav) switchView(nav.dataset.view);

  const traceButton = event.target.closest("[data-trace]");
  if (traceButton) loadTrace(traceButton.dataset.trace).catch((error) => setStatus(error.message, "error"));

  const experimentButton = event.target.closest("[data-experiment]");
  if (experimentButton) loadCases(experimentButton.dataset.experiment).catch((error) => setStatus(error.message, "error"));
});

$("#runCandidate").addEventListener("click", runCandidate);
$("#generateReport").addEventListener("click", generateReport);

refresh()
  .then(() => {
    const candidate = state.experiments.find((exp) => exp.kind === "candidate");
    if (candidate) loadCases(candidate.id).catch(() => {});
  })
  .catch((error) => setStatus(error.message, "error"));
