function Empty() {
  return (
    <section className="card empty">
      <p className="muted">
        No analysis yet. Upload a workflow document to run the pipeline.
      </p>
    </section>
  );
}

function ChipList({ items }) {
  if (!items?.length) return <p className="muted">None identified.</p>;
  return (
    <div className="chips">
      {items.map((item, i) => (
        <span className="chip" key={i}>
          {item}
        </span>
      ))}
    </div>
  );
}

function EntityTable({ rows, columns }) {
  if (!rows?.length) return <p className="muted">None identified.</p>;
  return (
    <div className="table-wrap">
      <table className="table">
        <thead>
          <tr>
            {columns.map((c) => (
              <th key={c.key}>{c.label}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row, i) => (
            <tr key={i}>
              {columns.map((c) => (
                <td key={c.key}>{row[c.key] ?? "—"}</td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function Block({ title, children, badge }) {
  return (
    <div className="block">
      <div className="block-head">
        <h4 className="block-title">{title}</h4>
        {badge != null && <span className="count-badge">{badge}</span>}
      </div>
      {children}
    </div>
  );
}

export default function AnalysisResults({ results }) {
  if (!results) return <Empty />;

  const { parse, analysis, patterns, framework, simulation, roadmap } = results;
  const impact = patterns?.estimated_impact_metrics || {};
  const projected = simulation?.projected_impact || {};

  return (
    <div className="stack">
      <section className="grid grid-4">
        <div className="card stat">
          <div className="stat-value">{parse?.total_processes ?? "—"}</div>
          <div className="stat-label">Total Processes</div>
        </div>
        <div className="card stat">
          <div className="stat-value">{analysis?.processes?.length ?? 0}</div>
          <div className="stat-label">Processes</div>
        </div>
        <div className="card stat">
          <div className="stat-value">{patterns?.patterns?.length ?? 0}</div>
          <div className="stat-label">Patterns</div>
        </div>
        <div className="card stat">
          <div className="stat-value">{framework?.agents?.length ?? 0}</div>
          <div className="stat-label">Proposed Agents</div>
        </div>
      </section>

      {parse && (
        <section className="card">
          <div className="block-head">
            <h3 className="card-title">Document Parsing</h3>
            <span className="pill pill-source">actual_input_analysis</span>
          </div>
          <dl className="kv">
            <dt>Primary domain</dt>
            <dd>{parse.primary_domain}</dd>
            <dt>Document count</dt>
            <dd>{parse.document_count}</dd>
            <dt>Total processes</dt>
            <dd>{parse.total_processes}</dd>
            <dt>Document types</dt>
            <dd>
              <ChipList items={parse.document_types} />
            </dd>
            <dt>Key entities</dt>
            <dd>
              <ChipList items={parse.key_entities} />
            </dd>
            <dt>Summary</dt>
            <dd>{parse.summary || "—"}</dd>
          </dl>
        </section>
      )}

      <section className="card">
        <h3 className="card-title">Processes</h3>
        <EntityTable
          rows={analysis?.processes}
          columns={[
            { key: "name", label: "Process" },
            { key: "description", label: "Description" },
            { key: "manual_effort", label: "Manual Effort" },
          ]}
        />
      </section>

      <section className="grid grid-3">
        <div className="card">
          <Block title="Inefficiencies" badge={analysis?.inefficiencies?.length ?? 0}>
            <EntityTable
              rows={analysis?.inefficiencies}
              columns={[
                { key: "issue", label: "Issue" },
                { key: "impact", label: "Impact" },
                { key: "frequency", label: "Frequency" },
              ]}
            />
          </Block>
        </div>
        <div className="card">
          <Block title="Bottlenecks" badge={analysis?.bottlenecks?.length ?? 0}>
            <EntityTable
              rows={analysis?.bottlenecks}
              columns={[
                { key: "location", label: "Location" },
                { key: "cause", label: "Cause" },
                { key: "delay_time", label: "Delay" },
              ]}
            />
          </Block>
        </div>
        <div className="card">
          <Block
            title="Decision Patterns"
            badge={analysis?.decision_patterns?.length ?? 0}
          >
            <EntityTable
              rows={analysis?.decision_patterns}
              columns={[
                { key: "decision_type", label: "Decision" },
                { key: "current_method", label: "Method" },
                { key: "rules", label: "Rules" },
              ]}
            />
          </Block>
        </div>
      </section>

      <section className="card">
        <div className="block-head">
          <h3 className="card-title">Pattern Recognition</h3>
          <span className="pill pill-source">actual_input_analysis</span>
        </div>
        <EntityTable
          rows={patterns?.patterns}
          columns={[
            { key: "type", label: "Pattern" },
            { key: "description", label: "Description" },
            { key: "frequency", label: "Frequency" },
            { key: "time_cost", label: "Time Cost" },
          ]}
        />
        {patterns?.estimate_disclaimer && (
          <p className="disclaimer">{patterns.estimate_disclaimer}</p>
        )}
      </section>

      <section className="grid grid-4">
        {[
          ["Time Waste (hrs/mo)", impact.time_waste_hours_per_month],
          ["Error Rate (%)", impact.error_rate_percentage],
          ["Cost / Month", impact.cost_per_month],
          ["Affected Employees", impact.affected_employees],
        ].map(([label, value]) => (
          <div className="card stat" key={label}>
            <div className="stat-value">{value ?? "—"}</div>
            <div className="stat-label">{label}</div>
          </div>
        ))}
      </section>

      {framework && (
        <section className="card">
          <div className="block-head">
            <h3 className="card-title">Proposed Architecture</h3>
            <span className="pill pill-proposal">llm_generated_proposal</span>
          </div>

          <Block
            title="Tools Required"
            badge={framework.tools_required?.length ?? 0}
          >
            <EntityTable
              rows={framework.tools_required}
              columns={[
                { key: "tool", label: "Tool" },
                { key: "purpose", label: "Purpose" },
              ]}
            />
          </Block>

          <Block
            title="Workflow Relationships"
            badge={framework.workflow_relationships?.length ?? 0}
          >
            <EntityTable
              rows={framework.workflow_relationships}
              columns={[
                { key: "from", label: "From" },
                { key: "to", label: "To" },
                { key: "interaction", label: "Interaction" },
              ]}
            />
          </Block>

          <Block
            title="Collaboration Model"
            badge={framework.collaboration_model?.handoff_points?.length ?? 0}
          >
            {framework.collaboration_model?.workflow && (
              <p>{framework.collaboration_model.workflow}</p>
            )}
            {framework.collaboration_model?.communication_pattern && (
              <p className="muted">
                Communication: {framework.collaboration_model.communication_pattern}
              </p>
            )}
            <div className="sub-label">Handoff points</div>
            <ChipList items={framework.collaboration_model?.handoff_points} />
          </Block>

          <Block title="Human-in-the-Loop Controls" badge={framework.human_oversight?.length ?? 0}>
            <ul className="list">
              {(framework.human_oversight || []).map((item, i) => (
                <li key={i}>{item}</li>
              ))}
            </ul>
            {framework.automation_opportunities?.length > 0 && (
              <>
                <div className="sub-label">Automation opportunities flagged for human review</div>
                <EntityTable
                  rows={framework.automation_opportunities.filter(
                    (o) => o && o.human_in_the_loop
                  )}
                  columns={[
                    { key: "task", label: "Task" },
                    { key: "approach", label: "Approach" },
                  ]}
                />
              </>
            )}
          </Block>

          <Block
            title="Implementation Requirements"
            badge={framework.implementation_requirements?.length ?? 0}
          >
            <ul className="list">
              {(framework.implementation_requirements || []).map((item, i) => (
                <li key={i}>{item}</li>
              ))}
            </ul>
          </Block>

          {framework.note && <p className="disclaimer">{framework.note}</p>}
        </section>
      )}

      {simulation && (
        <section className="card">
          <div className="block-head">
            <h3 className="card-title">Projected Impact</h3>
            <span className="pill pill-projection">llm_generated_projection</span>
          </div>
          <dl className="kv">
            {Object.entries(projected).map(([key, value]) => (
              <div key={key} className="kv-pair">
                <dt>{key.replace(/_/g, " ")}</dt>
                <dd>{String(value)}</dd>
              </div>
            ))}
          </dl>
          {simulation.scenario?.description && (
            <>
              <div className="sub-label">Scenario</div>
              <p>{simulation.scenario.description}</p>
            </>
          )}
          {simulation.estimate_disclaimer && (
            <p className="disclaimer">{simulation.estimate_disclaimer}</p>
          )}
        </section>
      )}

      {roadmap && (
        <section className="card">
          <div className="block-head">
            <h3 className="card-title">Roadmap Summary</h3>
            <span className="pill pill-proposal">llm_generated_proposal</span>
          </div>
          <dl className="kv">
            <dt>Timeline</dt>
            <dd>{roadmap.timeline}</dd>
            <dt>Phases</dt>
            <dd>{roadmap.phases?.length ?? 0}</dd>
            <dt>Success criteria</dt>
            <dd>
              <ChipList items={roadmap.success_criteria} />
            </dd>
          </dl>
        </section>
      )}
    </div>
  );
}
