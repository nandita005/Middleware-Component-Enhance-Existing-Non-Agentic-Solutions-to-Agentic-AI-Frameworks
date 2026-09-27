export default function Dashboard({ health, healthError, stats, hasResults, onStart }) {
  const cards = [
    { label: "Processes Found", value: stats.processes },
    { label: "Patterns Detected", value: stats.patterns },
    { label: "Proposed Agents", value: stats.agents },
    { label: "Tools Required", value: stats.tools },
    { label: "Roadmap Phases", value: stats.phases },
  ];

  return (
    <div className="stack">
      <section className="hero card">
        <div className="hero-badge">Non-agentic → Agentic AI</div>
        <h2>Agentic Transformation Middleware</h2>
        <p className="muted">
          Transform existing non-agentic business workflows into agentic AI architectures.
          Upload a workflow document and the middleware runs a seven-stage pipeline: parsing,
          content analysis, pattern recognition, agent mapping, simulation, roadmap and a
          final report.
        </p>
        <div className="hero-actions">
          <button className="btn btn-primary" onClick={onStart}>
            {hasResults ? "Run Another Workflow" : "Analyze a Workflow"}
          </button>
        </div>
      </section>

      <section className="grid grid-5">
        {cards.map((c) => (
          <div className="card stat" key={c.label}>
            <div className="stat-value">{hasResults ? c.value : "—"}</div>
            <div className="stat-label">{c.label}</div>
          </div>
        ))}
      </section>

      <section className="grid grid-2">
        <div className="card">
          <h3 className="card-title">Service Health</h3>
          {healthError ? (
            <p className="error-text">
              Cannot reach the backend at http://127.0.0.1:5000 — start it with{" "}
              <code>python app.py</code>.
            </p>
          ) : health ? (
            <dl className="kv">
              <dt>Status</dt>
              <dd>{health.status}</dd>
              <dt>Service</dt>
              <dd>{health.service}</dd>
              <dt>Provider</dt>
              <dd>{health.llm_provider || "not configured"}</dd>
              <dt>Model</dt>
              <dd>{health.model}</dd>
              <dt>API key</dt>
              <dd>{health.llm_configured ? "configured" : "missing"}</dd>
              <dt>Version</dt>
              <dd>{health.version}</dd>
              {health.llm_error && (
                <>
                  <dt>Provider error</dt>
                  <dd className="error-text">{health.llm_error}</dd>
                </>
              )}
            </dl>
          ) : (
            <p className="muted">Connecting…</p>
          )}
        </div>

        <div className="card">
          <h3 className="card-title">Pipeline Stages</h3>
          <ol className="stage-overview">
            <li>Parsing</li>
            <li>Content Analysis</li>
            <li>Pattern Recognition</li>
            <li>Agent Mapping</li>
            <li>Simulation / Impact</li>
            <li>Roadmap</li>
            <li>Final Report</li>
          </ol>
        </div>
      </section>
    </div>
  );
}
