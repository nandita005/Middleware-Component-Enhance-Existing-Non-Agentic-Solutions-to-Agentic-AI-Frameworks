function Empty() {
  return (
    <section className="card empty">
      <p className="muted">
        No roadmap yet. Upload a workflow document to run the pipeline.
      </p>
    </section>
  );
}

export default function RoadmapTimeline({ results }) {
  const roadmap = results?.roadmap;
  const simulation = results?.simulation;
  if (!roadmap) return <Empty />;

  const phases = roadmap.phases || [];
  const risks = roadmap.risks || [];
  const roi = roadmap.projected_roi || {};

  return (
    <div className="stack">
      <section className="card">
        <div className="block-head">
          <div>
            <h2 className="card-title">Transformation Roadmap</h2>
            <p className="muted">
              {phases.length} phase{phases.length === 1 ? "" : "s"} · {roadmap.timeline}
            </p>
          </div>
          <span className="pill pill-proposal">llm_generated_proposal</span>
        </div>
      </section>

      <section className="card">
        <ol className="timeline">
          {phases.map((phase, i) => (
            <li className="timeline-item" key={`${phase.name ?? i}-${i}`}>
              <div className="timeline-marker">
                <span className="timeline-dot">{i + 1}</span>
                {i < phases.length - 1 && <span className="timeline-line" />}
              </div>
              <div className="timeline-body">
                <div className="timeline-head">
                  <span className="timeline-name">{phase.name}</span>
                  <span className="timeline-title">{phase.title}</span>
                  <span className="pill pill-duration">
                    {phase.timeline || phase.duration}
                  </span>
                </div>

                {phase.tasks?.length > 0 && (
                  <div className="agent-block">
                    <span className="sub-label">Tasks</span>
                    <ul className="list">
                      {phase.tasks.map((t, k) => (
                        <li key={k}>{t}</li>
                      ))}
                    </ul>
                  </div>
                )}

                {phase.milestones?.length > 0 && (
                  <div className="agent-block">
                    <span className="sub-label">Milestones</span>
                    <div className="chips">
                      {phase.milestones.map((m, k) => (
                        <span className="chip" key={k}>
                          {m}
                        </span>
                      ))}
                    </div>
                  </div>
                )}

                {phase.deliverables?.length > 0 && (
                  <div className="agent-block">
                    <span className="sub-label">Deliverables</span>
                    <div className="chips">
                      {phase.deliverables.map((d, k) => (
                        <span className="chip chip-tool" key={k}>
                          {d}
                        </span>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            </li>
          ))}
        </ol>
      </section>

      <section className="grid grid-4">
        <div className="card stat">
          <div className="stat-value">{roi.initial_investment ?? "—"}</div>
          <div className="stat-label">Initial Investment</div>
        </div>
        <div className="card stat">
          <div className="stat-value">{roi.annual_savings ?? "—"}</div>
          <div className="stat-label">Annual Savings</div>
        </div>
        <div className="card stat">
          <div className="stat-value">{roi.breakeven_months ?? "—"}</div>
          <div className="stat-label">Breakeven (months)</div>
        </div>
        <div className="card stat">
          <div className="stat-value">{roi.three_year_roi ?? "—"}</div>
          <div className="stat-label">3-Year ROI</div>
        </div>
      </section>
      {roi.basis && <p className="disclaimer">ROI basis: {roi.basis}</p>}

      {risks.length > 0 && (
        <section className="card">
          <div className="block-head">
            <h3 className="card-title">Risks</h3>
            <span className="count-badge">{risks.length}</span>
          </div>
          <div className="risk-grid">
            {risks.map((risk, i) => (
              <div className="risk" key={i}>
                <div className="risk-head">
                  <span className="risk-name">{risk.title || risk.name}</span>
                  <span
                    className={`pill ${
                      String(risk.severity || risk.level || "").toLowerCase() === "high" ||
                      String(risk.level || "").toLowerCase() === "critical"
                        ? "pill-err"
                        : "pill-warn"
                    }`}
                  >
                    {risk.severity || risk.level}
                  </span>
                </div>
                {risk.description && <p>{risk.description}</p>}
                {risk.mitigation && (
                  <p className="muted">
                    <span className="sub-label">Mitigation</span> {risk.mitigation}
                  </p>
                )}
              </div>
            ))}
          </div>
        </section>
      )}

      {roadmap.success_criteria?.length > 0 && (
        <section className="card">
          <div className="block-head">
            <h3 className="card-title">Success Criteria</h3>
            <span className="count-badge">{roadmap.success_criteria.length}</span>
          </div>
          <ul className="list">
            {roadmap.success_criteria.map((c, i) => (
              <li key={i}>{c}</li>
            ))}
          </ul>
        </section>
      )}

      {simulation?.estimate_disclaimer && (
        <p className="disclaimer">{simulation.estimate_disclaimer}</p>
      )}
    </div>
  );
}
