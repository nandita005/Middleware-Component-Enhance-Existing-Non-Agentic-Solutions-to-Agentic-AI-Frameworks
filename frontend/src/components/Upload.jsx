import { useRef, useState } from "react";

export default function Upload({
  file,
  setFile,
  onRun,
  running,
  quotaError,
  runError,
  hasResults,
}) {
  const inputRef = useRef(null);
  const [dragging, setDragging] = useState(false);
  const [localError, setLocalError] = useState(null);

  const accept = (selected) => {
    if (!selected) return;
    const name = selected.name.toLowerCase();
    if (!name.endsWith(".pdf") && !name.endsWith(".txt")) {
      setLocalError("Unsupported format. Supported formats: pdf, txt.");
      setFile(null);
      return;
    }
    setLocalError(null);
    setFile(selected);
  };

  const onDrop = (e) => {
    e.preventDefault();
    setDragging(false);
    accept(e.dataTransfer.files?.[0]);
  };

  return (
    <div className="stack">
      <section className="card">
        <h2 className="card-title">Upload Workflow</h2>
        <p className="muted">
          Provide the non-agentic workflow document (PDF or TXT) to analyze.
        </p>

        <div
          className={`dropzone ${dragging ? "dragging" : ""} ${file ? "has-file" : ""}`}
          onDragOver={(e) => {
            e.preventDefault();
            setDragging(true);
          }}
          onDragLeave={() => setDragging(false)}
          onDrop={onDrop}
          onClick={() => inputRef.current?.click()}
          role="button"
          tabIndex={0}
          onKeyDown={(e) => e.key === "Enter" && inputRef.current?.click()}
        >
          <div className="dropzone-icon">⬆</div>
          {file ? (
            <>
              <div className="dropzone-file">{file.name}</div>
              <div className="dropzone-hint">
                {(file.size / 1024).toFixed(1)} KB — ready to analyze
              </div>
            </>
          ) : (
            <>
              <div className="dropzone-title">Drag &amp; drop your workflow file</div>
              <div className="dropzone-hint">or click to browse — PDF, TXT</div>
            </>
          )}
          <input
            ref={inputRef}
            type="file"
            accept=".pdf,.txt"
            hidden
            onChange={(e) => accept(e.target.files?.[0])}
          />
        </div>

        {localError && <p className="error-text">{localError}</p>}

        <div className="upload-actions">
          <button
            className="btn btn-primary"
            disabled={!file || running}
            onClick={() => onRun(file)}
          >
            {running ? "Analyzing…" : hasResults ? "Analyze Again" : "Analyze Workflow"}
          </button>
          {file && !running && (
            <button className="btn btn-ghost" onClick={() => setFile(null)}>
              Clear
            </button>
          )}
        </div>

        {running && (
          <div className="notice notice-info">
            <span className="spinner" />
            Running the seven-stage pipeline. This can take a few minutes.
          </div>
        )}
      </section>

      {runError && (
        <section className={`card ${quotaError ? "card-quota" : ""}`}>
          <h3 className="card-title">Pipeline failed</h3>
          {quotaError ? (
            <p className="error-text quota-text">
              LLM provider quota exceeded. Please try again when the provider quota resets or
              switch provider.
            </p>
          ) : (
            <p className="error-text">{runError}</p>
          )}
        </section>
      )}
    </div>
  );
}
