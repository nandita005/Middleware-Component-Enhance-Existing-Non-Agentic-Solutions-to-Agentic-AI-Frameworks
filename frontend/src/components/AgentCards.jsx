function Empty() {
  return (
    <section className="card empty">
      <p className="muted">
        No agents yet. Upload a workflow document to run the pipeline.
      </p>
    </section>
  );
}

/**
 * Agent fields come straight from the backend's mapping agent:
 * name, role, icon, description, responsibilities, tools, goal, triggers.
 *
 * inputs/outputs are not returned per-agent; they are derived from the
 * backend's workflow_relationships (from/to/interaction) so nothing is
 * invented — each card states where the mapping comes from.
 */
export default function AgentCards({ results }) {
  const framework = results?.framework;
  if (!framework) return <Empty />;

  const agents = framework.agents || [];
  const relationships = framework.workflow_relationships || [];
  const oversight = framework.human_oversight || [];

  const inputsFor = (name) =>
    relationships.filter((r) => r && r.to === name);
  const outputsFor = (name) =>
    relationships.filter((r) => r && r.from === name);

  return (
    <div className="stack">
      <section className="card">
        <div className="block-head">
          <div>
            <h2 className="card-title">Proposed Agents</h2>
            <p className="muted">
              {agents.length} agent{agents.length === 1 ? "" : "s"} proposed for this workflow
            </p>
          </div>
          <span className="pill pill-proposal">llm_generated_proposal</span>
        </div>
        {framework.note && <p className="disclaimer">{framework.note}</p>}
      </section>

      <section className="grid grid-2 agent-grid">
        {agents.map((agent, i) => {
          const inputs = inputsFor(agent.name);
          const outputs = outputsFor(agent.name);
          return (
            <article className="card agent-card" key={`${agent.name}-${i}`}>
              <header className="agent-head">
                <div className="agent-icon">{agent.icon || "◇"}</div>
                <div className="agent-id">
                  <h3 className="agent-name">{agent.name}</h3>
                  <div className="agent-role">{agent.role}</div>
                </div>
              </header>

              {agent.description && <p className="agent-desc">{agent.description}</p>}
              {agent.goal && (
                <div className="agent-goal">
                  <span className="sub-label">Goal</span>
                  <p>{agent.goal}</p>
                </div>
              )}

              <div className="agent-block">
                <span className="sub-label">Responsibility</span>
                {agent.responsibilities?.length ? (
                  <ul className="list">
                    {agent.responsibilities.map((r, k) => (
                      <li key={k}>{r}</li>
                    ))}
                  </ul>
                ) : (
                  <p className="muted">—</p>
                )}
              </div>

              <div className="agent-block">
                <span className="sub-label">Tools</span>
                {agent.tools?.length ? (
                  <div className="chips">
                    {agent.tools.map((t, k) => (
                      <span className="chip chip-tool" key={k}>
                        {t}
                      </span>
                    ))}
                  </div>
                ) : (
                  <p className="muted">—</p>
                )}
              </div>

              <div className="agent-block">
                <span className="sub-label">Inputs · from workflow relationships</span>
                {inputs.length ? (
                  <ul className="list">
                    {inputs.map((r, k) => (
                      <li key={k}>
                        <strong>{r.from}</strong>
                        {r.interaction ? ` — ${r.interaction}` : ""}
                      </li>
                    ))}
                  </ul>
                ) : (
                  <p className="muted">No incoming relationship defined.</p>
                )}
              </div>

              <div className="agent-block">
                <span className="sub-label">Outputs · to workflow relationships</span>
                {outputs.length ? (
                  <ul className="list">
                    {outputs.map((r, k) => (
                      <li key={k}>
                        <strong>{r.to}</strong>
                        {r.interaction ? ` — ${r.interaction}` : ""}
                      </li>
                    ))}
                  </ul>
                ) : (
                  <p className="muted">No outgoing relationship defined.</p>
                )}
              </div>

              <div className="agent-block">
                <span className="sub-label">Triggers</span>
                {agent.triggers?.length ? (
                  <ul className="list">
                    {agent.triggers.map((t, k) => (
                      <li key={k}>{t}</li>
                    ))}
                  </ul>
                ) : (
                  <p className="muted">—</p>
                )}
              </div>
            </article>
          );
        })}
      </section>

      <section className="card">
        <div className="block-head">
          <h3 className="card-title">Human Oversight</h3>
          <span className="count-badge">{oversight.length}</span>
        </div>
        <p className="muted">
          Framework-level controls that apply across all proposed agents.
        </p>
        {oversight.length ? (
          <ul className="list">
            {oversight.map((item, i) => (
              <li key={i}>{item}</li>
            ))}
          </ul>
        ) : (
          <p className="muted">None returned by the backend.</p>
        )}
      </section>

      {framework.automation_opportunities?.length > 0 && (
        <section className="card">
          <div className="block-head">
            <h3 className="card-title">Automation Opportunities</h3>
            <span className="count-badge">
              {framework.automation_opportunities.length}
            </span>
          </div>
          <div className="table-wrap">
            <table className="table">
              <thead>
                <tr>
                  <th>Task</th>
                  <th>Approach</th>
                  <th>Human in the loop</th>
                </tr>
              </thead>
              <tbody>
                {framework.automation_opportunities.map((o, i) => (
                  <tr key={i}>
                    <td>{o.task}</td>
                    <td>{o.approach}</td>
                    <td>
                      <span className={`pill ${o.human_in_the_loop ? "pill-warn" : "pill-ok"}`}>
                        {o.human_in_the_loop ? "Required" : "Not required"}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}
    </div>
  );
}
