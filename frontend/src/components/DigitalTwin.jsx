import { useState } from "react";
import { simulateDigitalTwin } from "../api.js";

const ROWS = [
  ["processing_time_minutes", "Processing time / case (min)"],
  ["expected_queue_wait_minutes", "Queue wait / case (min)"],
  ["manual_steps", "Manual steps"],
  ["automated_steps", "Automated steps"],
  ["automation_coverage_pct", "Automation coverage (%)"],
  ["human_intervention_points", "Human intervention points"],
  ["throughput_cases_per_day", "Throughput (cases / day)"],
  ["operational_effort_hours_per_day", "Operational effort (h / day)"],
];

function Empty({ hasResults }) {
  return (
    <section className="card empty">
      <p className="muted">
        {hasResults
          ? "The digital twin did not return a result for this run."
          : "No digital twin yet. Upload a workflow document to run the pipeline."}
      </p>
    </section>
  );
}

function GraphList({ title, graph, showAgents }) {
  const nodes = (graph?.nodes || []).filter((n) => n.kind !== "start" && n.kind !== "end");
  if (!nodes.length) return null;

  return (
    <section className="card">
      <div className="block-head">
        <h3 className="card-title">{title}</h3>
        <span className="count-badge">{nodes.length}</span>
      </div>
      <ul className="list">
        {nodes.map((node) => (
          <li key={node.id}>
            {showAgents && !node.manual ? (
              <span className="chip chip-tool">{node.agent_name || "agent"}</span>
            ) : (
              <span className="chip">manual</span>
            )}{" "}
            {node.name} <span className="muted">({node.duration_minutes} min)</span>
          </li>
        ))}
      </ul>
    </section>
  );
}

export default function DigitalTwin({ results, hasResults }) {
  const twin = results?.digital_twin;
  const [comparison, setComparison] = useState(null);
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);

  if (!twin) return <Empty hasResults={hasResults} />;

  const data = comparison || twin.comparison || {};
  const baseline = data.baseline || {};
  const agentic = data.agentic || {};

  const resimulate = async () => {
    if (!twin.project_id) return;
    setBusy(true);
    setError(null);
    try {
      const res = await simulateDigitalTwin({ project_id: twin.project_id });
      setComparison(res.simulation);
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="stack">
      <section className="card">
        <div className="block-head">
          <div>
            <h2 className="card-title">Digital Twin Simulation</h2>
            <p className="muted">Baseline workflow vs proposed agentic workflow</p>
          </div>
          <div className="chips">
            <span className="pill pill-projection">{data.label || twin.label || "simulated"}</span>
            <button className="btn btn-ghost" onClick={resimulate} disabled={busy || !twin.project_id}>
              {busy ? "Simulating…" : "Re-simulate"}
            </button>
          </div>
        </div>
        <p className="disclaimer">{data.projection_label || twin.note}</p>
        {error && <p className="error-text">{error}</p>}
      </section>

      <section className="grid grid-4">
        <div className="card stat">
          <div className="stat-value">{baseline.processing_time_minutes ?? "—"}</div>
          <div className="stat-label">Baseline min / case</div>
        </div>
        <div className="card stat">
          <div className="stat-value">{agentic.processing_time_minutes ?? "—"}</div>
          <div className="stat-label">Agentic min / case</div>
        </div>
        <div className="card stat">
          <div className="stat-value">{agentic.automation_coverage_pct ?? "—"}%</div>
          <div className="stat-label">Automation coverage</div>
        </div>
        <div className="card stat">
          <div className="stat-value">{agentic.operational_effort_hours_per_day ?? "—"}</div>
          <div className="stat-label">Agentic effort (h/day)</div>
        </div>
      </section>

      <section className="card">
        <div className="block-head">
          <h3 className="card-title">Metric Comparison</h3>
          <span className="pill pill-projection">simulated</span>
        </div>
        <div className="table-wrap">
          <table className="table">
            <thead>
              <tr>
                <th>Metric</th>
                <th>Baseline</th>
                <th>Agentic</th>
                <th>Change</th>
                <th>Direction</th>
              </tr>
            </thead>
            <tbody>
              {(data.deltas || []).map((delta) => (
                <tr key={delta.metric}>
                  <td>{ROWS.find(([key]) => key === delta.metric)?.[1] || delta.metric}</td>
                  <td>{delta.baseline}</td>
                  <td>{delta.agentic}</td>
                  <td>
                    {delta.absolute_change > 0 ? "+" : ""}
                    {delta.absolute_change} ({delta.percent_change > 0 ? "+" : ""}
                    {delta.percent_change}%)
                  </td>
                  <td>
                    <span
                      className={`pill ${
                        delta.direction === "improvement"
                          ? "pill-ok"
                          : delta.direction === "regression"
                          ? "pill-err"
                          : "pill-warn"
                      }`}
                    >
                      {delta.direction}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section className="grid grid-2">
        <GraphList title="Baseline Graph" graph={twin.baseline_graph} showAgents={false} />
        <GraphList title="Agentic Graph" graph={twin.agentic_graph} showAgents />
      </section>

      {data.assumptions?.length > 0 && (
        <section className="card">
          <div className="block-head">
            <h3 className="card-title">Assumptions</h3>
            <span className="count-badge">{data.assumptions.length}</span>
          </div>
          <ul className="list">
            {data.assumptions.map((item, i) => (
              <li key={i}>{item}</li>
            ))}
          </ul>
        </section>
      )}
    </div>
  );
}
