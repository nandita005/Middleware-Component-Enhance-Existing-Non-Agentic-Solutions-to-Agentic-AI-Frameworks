export default function Sidebar({ nav, active, onSelect, health, healthError, hasResults }) {
  const disabled = (id) =>
    ["results", "agents", "roadmap", "report"].includes(id) && !hasResults;

  return (
    <aside className="sidebar">
      <div className="brand">
        <div className="brand-mark">◇</div>
        <div>
          <div className="brand-name">Agentic Middleware</div>
          <div className="brand-tag">Transformation Console</div>
        </div>
      </div>

      <nav className="nav">
        {nav.map((item) => {
          const isDisabled = disabled(item.id);
          return (
            <button
              key={item.id}
              className={`nav-item ${active === item.id ? "active" : ""}`}
              onClick={() => !isDisabled && onSelect(item.id)}
              disabled={isDisabled}
              title={isDisabled ? "Run a transformation first" : undefined}
            >
              {item.label}
            </button>
          );
        })}
      </nav>

      <div className="sidebar-status">
        <div className="status-label">Backend</div>
        {healthError ? (
          <div className="status-line status-down">
            <span className="dot" /> Offline — http://127.0.0.1:5000
          </div>
        ) : health ? (
          <>
            <div className="status-line status-up">
              <span className="dot" /> {health.status}
            </div>
            <div className="status-meta">
              {health.llm_provider || "no provider"} · {health.model}
            </div>
            <div className="status-meta">
              {health.llm_configured ? "API key configured" : "API key missing"}
            </div>
            <div className="status-meta">v{health.version}</div>
          </>
        ) : (
          <div className="status-line">
            <span className="dot pulse" /> Connecting…
          </div>
        )}
      </div>
    </aside>
  );
}
