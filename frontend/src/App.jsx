import { useCallback, useEffect, useMemo, useState } from "react";
import Sidebar from "./components/Sidebar.jsx";
import Upload from "./components/Upload.jsx";
import Pipeline from "./components/Pipeline.jsx";
import AnalysisResults from "./components/AnalysisResults.jsx";
import AgentCards from "./components/AgentCards.jsx";
import RoadmapTimeline from "./components/RoadmapTimeline.jsx";
import ReportPanel from "./components/ReportPanel.jsx";
import Dashboard from "./components/Dashboard.jsx";
import DigitalTwin from "./components/DigitalTwin.jsx";
import { fetchHealth, runPipeline, STAGES } from "./api.js";

const NAV = [
  { id: "dashboard", label: "Dashboard" },
  { id: "upload", label: "Upload Workflow" },
  { id: "pipeline", label: "Pipeline" },
  { id: "results", label: "Analysis Results" },
  { id: "agents", label: "Proposed Agents" },
  { id: "twin", label: "Digital Twin" },
  { id: "roadmap", label: "Roadmap" },
  { id: "report", label: "Final Report" },
];

const initialStages = () =>
  STAGES.map((s) => ({ ...s, status: "pending", error: null }));

export default function App() {
  const [view, setView] = useState("dashboard");
  const [health, setHealth] = useState(null);
  const [healthError, setHealthError] = useState(null);
  const [file, setFile] = useState(null);
  const [stages, setStages] = useState(initialStages);
  const [running, setRunning] = useState(false);
  const [results, setResults] = useState(null);
  const [runError, setRunError] = useState(null);
  const [quotaError, setQuotaError] = useState(false);

  const loadHealth = useCallback(() => {
    fetchHealth()
      .then((h) => {
        setHealth(h);
        setHealthError(null);
      })
      .catch((e) => {
        setHealth(null);
        setHealthError(e.message);
      });
  }, []);

  useEffect(() => {
    loadHealth();
    const t = setInterval(loadHealth, 30000);
    return () => clearInterval(t);
  }, [loadHealth]);

  const handleRun = useCallback(
    async (chosenFile) => {
      setRunning(true);
      setResults(null);
      setRunError(null);
      setQuotaError(false);
      setStages(initialStages());
      setView("pipeline");
      try {
        const { data } = await runPipeline(chosenFile, {
          onStageUpdate: (index, patch) =>
            setStages((prev) =>
              prev.map((stage, i) => (i === index ? { ...stage, ...patch } : stage))
            ),
        });
        setResults(data);
        setView("results");
      } catch (error) {
        setRunError(error.message);
        setQuotaError(Boolean(error.quota));
      } finally {
        setRunning(false);
        loadHealth();
      }
    },
    [loadHealth]
  );

  const stats = useMemo(() => {
    const d = results;
    return {
      processes: d?.analysis?.processes?.length ?? 0,
      patterns: d?.patterns?.patterns?.length ?? 0,
      agents: d?.framework?.agents?.length ?? 0,
      phases: d?.roadmap?.phases?.length ?? 0,
      tools: d?.framework?.tools_required?.length ?? 0,
    };
  }, [results]);

  const body = () => {
    switch (view) {
      case "upload":
        return (
          <Upload
            file={file}
            setFile={setFile}
            onRun={handleRun}
            running={running}
            quotaError={quotaError}
            runError={runError}
            hasResults={Boolean(results)}
          />
        );
      case "pipeline":
        return (
          <Pipeline
            stages={stages}
            running={running}
            quotaError={quotaError}
            runError={runError}
            onRetry={() => file && handleRun(file)}
            canRetry={Boolean(file) && !running}
          />
        );
      case "results":
        return <AnalysisResults results={results} />;
      case "agents":
        return <AgentCards results={results} />;
      case "twin":
        return <DigitalTwin results={results} hasResults={Boolean(results)} />;
      case "roadmap":
        return <RoadmapTimeline results={results} />;
      case "report":
        return <ReportPanel results={results} />;
      default:
        return (
          <Dashboard
            health={health}
            healthError={healthError}
            stats={stats}
            hasResults={Boolean(results)}
            onStart={() => setView("upload")}
          />
        );
    }
  };

  return (
    <div className="app">
      <Sidebar
        nav={NAV}
        active={view}
        onSelect={setView}
        health={health}
        healthError={healthError}
        hasResults={Boolean(results)}
      />
      <main className="main">
        <header className="topbar">
          <div>
            <h1 className="topbar-title">Agentic Transformation Middleware</h1>
            <p className="topbar-sub">
              Transform existing non-agentic business workflows into agentic AI architectures.
            </p>
          </div>
          <div className="topbar-badges">
            {health && (
              <>
                <span className="badge badge-ok">● {health.status}</span>
                <span className="badge">{health.llm_provider || "no provider"}</span>
                <span className="badge">{health.model}</span>
                <span
                  className={`badge ${health.rag === "ready" ? "badge-ok" : ""}`}
                >
                  rag: {health.rag || "unknown"}
                </span>
                <span
                  className={`badge ${
                    health.database?.connected ? "badge-ok" : ""
                  }`}
                >
                  db: {health.database?.mode || "unknown"}
                </span>
              </>
            )}
            {healthError && <span className="badge badge-err">backend offline</span>}
          </div>
        </header>
        <div className="content">{body()}</div>
      </main>
    </div>
  );
}
