/* GridScope API operations panel.
 * Configure window.IEEE118_API_BASE_URL before this script when the Render URL differs.
 */
(() => {
  "use strict";

  const API_BASE = (window.IEEE118_API_BASE_URL || "https://ieee118-power-api.onrender.com").replace(/\/$/, "");
  const style = document.createElement("style");
  style.textContent = `
    .api-ops { margin-top:14px; padding:16px; border:1px solid rgba(95,160,190,.25); border-radius:12px; background:linear-gradient(145deg,rgba(18,35,52,.98),rgba(13,25,40,.99)); color:#dce8f4; }
    .api-ops-head { display:flex; align-items:center; justify-content:space-between; gap:12px; flex-wrap:wrap; }
    .api-ops h2 { margin:4px 0 0; font-size:15px; }
    .api-ops .api-eyebrow { color:#80c9da; font-size:9px; font-weight:800; letter-spacing:1.4px; }
    .api-status { padding:6px 9px; border:1px solid #40536a; border-radius:6px; color:#a9b8c9; font-size:9px; font-weight:800; }
    .api-status.online { color:#80e0b9; border-color:rgba(65,215,161,.35); background:rgba(65,215,161,.08); }
    .api-status.offline { color:#ff9a9f; border-color:rgba(251,116,129,.35); background:rgba(251,116,129,.08); }
    .api-copy { margin:10px 0 12px; color:#91a3b8; font-size:10px; line-height:1.55; }
    .api-actions { display:flex; gap:8px; flex-wrap:wrap; }
    .api-actions button { padding:9px 12px; border:1px solid #34516a; border-radius:7px; background:#17334a; color:#dff5ff; font:700 10px inherit; cursor:pointer; }
    .api-actions button:disabled { opacity:.5; cursor:wait; }
    .api-output { margin-top:12px; padding:11px; border:1px solid rgba(112,139,167,.18); border-radius:8px; background:rgba(7,17,29,.55); color:#aabbd0; font:10px/1.6 ui-monospace,monospace; white-space:pre-wrap; overflow-wrap:anywhere; min-height:38px; }
    .api-footnote { margin:9px 0 0; color:#71869d; font-size:9px; line-height:1.5; }
    @media(max-width:600px){.api-ops{padding:12px}.api-actions button{flex:1}}
  `;
  document.head.appendChild(style);

  function init() {
    const kpis = document.querySelector(".kpi-grid");
    if (!kpis || document.querySelector(".api-ops")) return;

    const panel = document.createElement("section");
    panel.className = "api-ops";
    panel.setAttribute("aria-labelledby", "api-ops-title");
    panel.innerHTML = `
      <div class="api-ops-head">
        <div><div class="api-eyebrow">ENGINEERING API · LIVE COMPUTATION</div><h2 id="api-ops-title">Solver & resilience operations</h2></div>
        <span id="api-connection" class="api-status">Checking API…</span>
      </div>
      <p class="api-copy">Run an independent backend AC power-flow solution, screen every in-service line and transformer for single-branch N-1 outages, or calculate the project resilience screening index.</p>
      <div class="api-actions">
        <button type="button" data-action="solve">Run AC power flow</button>
        <button type="button" data-action="n1">Run N-1 screening</button>
        <button type="button" data-action="resilience">Assess resilience</button>
      </div>
      <div id="api-output" class="api-output" role="status" aria-live="polite">Waiting for backend connection.</div>
      <p class="api-footnote">Bus 76's 0.943 pu reference value is a PV-bus voltage setpoint in the benchmark data; matching it alone is not independent solver validation. Compare the full voltage profile, branch flows and generator reactive power. Results in this panel are sourced from the Python backend, not the illustrative dashboard values.</p>
    `;
    kpis.insertAdjacentElement("afterend", panel);

    const status = panel.querySelector("#api-connection");
    const output = panel.querySelector("#api-output");
    const buttons = [...panel.querySelectorAll("button[data-action]")];

    async function api(path, options = {}) {
      const response = await fetch(API_BASE + path, {
        ...options,
        headers: { "Content-Type": "application/json", ...(options.headers || {}) }
      });
      const body = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(body.detail || `API request failed (${response.status})`);
      return body;
    }

    async function checkConnection() {
      try {
        const [health, network] = await Promise.all([
          api("/health"),
          api("/api/v1/network")
        ]);
        status.textContent = `API ONLINE · ${network.buses} BUSES · ${network.branches} BRANCHES`;
        status.className = "api-status online";
        output.textContent = `${health.status}. Connected to ${network.case} · ${network.lines} lines + ${network.transformers} transformers · ${network.generators} generator sources.\nBackend: ${API_BASE}`;
      } catch (error) {
        status.textContent = "API OFFLINE";
        status.className = "api-status offline";
        output.textContent = `Backend not reachable: ${error.message}\nConfirm the Render service is deployed and CORS_ORIGINS includes this GitHub Pages origin.\nExpected API base: ${API_BASE}`;
      }
    }

    async function runAction(action) {
      buttons.forEach(button => button.disabled = true);
      output.textContent = "Running calculation. This may take a little while…";
      try {
        if (action === "solve") {
          const result = await api("/api/v1/powerflow/run", {
            method: "POST", body: JSON.stringify({ enforce_q_lims: false })
          });
          const s = result.system;
          const b76 = result.buses.find(bus => bus.bus === 76);
          output.textContent = [
            "AC POWER FLOW CONVERGED",
            `Solver: ${result.solver}`,
            `Classification: ${result.classification}`,
            `Buses / branches: ${s.buses} / ${s.branches}`,
            `Generation / demand: ${s.generation_mw.toFixed(2)} / ${s.demand_mw.toFixed(2)} MW`,
            `Real losses: ${s.real_losses_mw.toFixed(3)} MW`,
            `Voltage range: ${s.minimum_voltage_pu.toFixed(4)}–${s.maximum_voltage_pu.toFixed(4)} pu`,
            `Minimum-voltage bus: ${s.minimum_voltage_bus}`,
            `Bus 76: ${b76.voltage_pu.toFixed(4)} pu, angle ${b76.angle_deg.toFixed(3)}°`,
            "Reactive-power limits: not enforced (MATPOWER-style unconstrained Q-limit run)."
          ].join("\n");
        } else if (action === "n1") {
          const result = await api("/api/v1/contingency/n-1", {
            method: "POST", body: JSON.stringify({ enforce_q_lims: false })
          });
          const insecure = result.contingencies.filter(item => !item.secure_by_thresholds).slice(0, 6);
          output.textContent = [
            "N-1 SINGLE-BRANCH OUTAGE SCREENING",
            `Tested: ${result.tested} · Converged: ${result.converged} · Secure by thresholds: ${result.secure}`,
            `Classification: ${result.classification}`,
            "First flagged contingencies:",
            ...(insecure.length ? insecure.map(item => `${item.outage} (Bus ${item.from_bus}–${item.to_bus}): ${item.status}`) : ["No flagged cases in the returned screening."]),
            "Thresholds: 0.95–1.05 pu and 100% branch loading."
          ].join("\n");
        } else {
          const result = await api("/api/v1/resilience/assessment", {
            method: "POST", body: JSON.stringify({ enforce_q_lims: false })
          });
          const r = result.resilience;
          output.textContent = [
            "RESILIENCE SCREENING",
            `Project heuristic index: ${r.score.toFixed(2)} / 100`,
            `Tested: ${r.contingencies_tested} · Converged: ${r.converged_contingencies} · Secure: ${r.secure_contingencies}`,
            `Classification: ${r.classification}`,
            r.formula
          ].join("\n");
        }
      } catch (error) {
        output.textContent = `Calculation failed: ${error.message}`;
      } finally {
        buttons.forEach(button => button.disabled = false);
      }
    }

    buttons.forEach(button => button.addEventListener("click", () => runAction(button.dataset.action)));
    checkConnection();
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();
})();
