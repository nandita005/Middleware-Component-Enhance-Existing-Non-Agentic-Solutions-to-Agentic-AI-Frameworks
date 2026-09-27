const STATUS_LABEL = {
  pending: "Pending",
  processing: "Processing",
  completed: "Completed",
  failed: "Failed",
};

const STAGE_DETAIL = {
  parsing: "Extract document metadata, entities and domain.",
  knowledge_analysis: "Identify processes, inefficiencies and bottlenecks.",
  pattern_recognition: "Detect recurring workflow patterns and severity.",
  agent_mapping: "Map the workflow onto a proposed agent architecture.",
  scenario_estimation: "Project the impact of the proposed agent system.",
  roadmap: "Build the phased transformation roadmap and ROI outlook.",
  report: "Assemble the final HTML transformation report.",
};

export default function Pipeline({ stages, running, quotaError, runError, onRetry, canRetry }) {
  const done = stages.filter((s) => s.status === "completed").length;

  return (
    <div className="stack">
      <section className="card">
        <div className="pipeline-head">
          <div>
            <h2 className="card-title">Transformation Pipeline</h2>
            <p className="muted">
              {running
                ? `Processing stage ${Math.min(done + 1, stages.length)} of ${stages.length}…`
                : done === stages.length
                ? "All stages completed."
                : `${done} of ${stages.length} stages completed.`}
            </p>
          </div>
          <div className="pipeline-count">
            <span className="pipeline-count-num">{done}</span>
            <span className="pipeline-count-den">/{stages.length}</span>
          </div>
        </div>

        <div className="pipeline-track">
          <div
            className="pipeline-fill"
            style={{ width: `${(done / stages.length) * 100}%` }}
          />
        </div>

        <ol className="pipeline-list">
          {stages.map((stage, i) => (
            <li key={stage.key} className={`pipeline-stage status-${stage.status}`}>
              <div className="stage-rail">
                <span className="stage-index">{i + 1}</span>
                {i < stages.length - 1 && <span className="stage-line" />}
              </div>
              <div className="stage-body">
                <div className="stage-row">
                  <span className="stage-name">{stage.label}</span>
                  <span className={`stage-status pill-${stage.status}`}>
                    {stage.status === "processing" && <span className="spinner small" />}
                    {STATUS_LABEL[stage.status]}
                  </span>
                </div>
                <div className="stage-desc">{STAGE_DETAIL[stage.key]}</div>
                <code className="stage-endpoint">{stage.endpoint}</code>
              </div>
            </li>
          ))}
        </ol>
      </section>

      {runError && (
        <section className={`card ${quotaError ? "card-quota" : ""}`}>
          <h3 className="card-title">
            {quotaError ? "Provider quota exceeded" : "Stage failed"}
          </h3>
          {quotaError ? (
            <p className="error-text quota-text">
              LLM provider quota exceeded. Please try again when the provider quota resets or
              switch provider.
            </p>
          ) : (
            <p className="error-text">{runError}</p>
          )}
          {!quotaError && <p className="muted">The pipeline stopped at the stage shown above.</p>}
          {canRetry && (
            <div className="upload-actions">
              <button className="btn btn-primary" onClick={onRetry}>
                Retry Pipeline
              </button>
            </div>
          )}
        </section>
      )}
    </div>
  );
}
