import { useEffect, useMemo, useState } from "react";
import { fetchJson } from "./lib/runnerClient";
import { ConditionalEffectChart, ResponseSurfaceChart, factorLabel, type TrendResult } from "./FlexureTrends";
import "./DataBrowser.css";

type Tab = "runs" | "studies" | "attempts";
type StatusFilter = string;

type CatalogRun = {
  id: string;
  operation: string;
  status: string;
  created_at: string;
  source_origin?: string | null;
  campaign_id?: string | null;
  study_id?: string | null;
  specimen_id?: string | null;
  material_form?: string | null;
  evidence_type?: string | null;
  cohort?: string | null;
  error?: string | null;
  source_filename?: string | null;
  upstream_run_ids?: string[];
  artifact_count?: number;
};

type CatalogJob = {
  id: string;
  operation: string;
  status: string;
  created_at: string;
  updated_at: string;
  run_id?: string | null;
  error?: string | null;
};

type SavedStudy = {
  id: string;
  study_name: string;
  saved_at: string;
  source_file_name: string;
  analysis_time: string;
};

type ArtifactReference = {
  sha256: string;
  size_bytes: number;
  media_type: string;
};

type RunDetail = {
  id: string;
  created_at: string;
  operation: string;
  status: string;
  error?: string | null;
  spec_artifact?: ArtifactReference;
  input_artifacts?: ArtifactReference[];
  output_artifacts?: ArtifactReference[];
  result_artifact?: ArtifactReference | null;
  upstream_run_ids?: string[];
  stages?: Array<{
    stage_id: string;
    operation: string;
    status: string;
    git_commit?: string;
    image_reference?: string | null;
    image_digest?: string;
    started_at?: string;
    completed_at?: string;
  }>;
};

type RunEnvelope = {
  run?: RunDetail;
  result?: unknown;
  source_filename?: string | null;
  error?: string;
};

type RunList = { runs: CatalogRun[]; next_offset: number | null };
type JobList = { jobs: CatalogJob[]; next_offset: number | null };

const OPERATION_OPTIONS = [
  ["", "All operations"],
  ["flexural", "Flexure specimen"],
  ["flexure-trends", "Flexure trend model"],
  ["campaign", "Tensile campaign"],
  ["tensile", "Tensile specimen"],
  ["fdm-l2-isotropic", "Isotropic FEM"],
] as const;
const STATUS_OPTIONS: Array<[StatusFilter, string]> = [
  ["all", "Any status"],
  ["succeeded", "Succeeded"],
  ["failed", "Failed"],
  ["queued", "Queued"],
  ["running", "Running"],
  ["cancelled", "Cancelled"],
];

function formatDate(value?: string | null): string {
  if (!value) return "Date unavailable";
  const parsed = new Date(value);
  return Number.isNaN(parsed.getTime()) ? value : parsed.toLocaleString();
}

function formatNumber(value: number): string {
  return Number.isFinite(value) ? value.toLocaleString("en-GB", { maximumSignificantDigits: 4 }) : "—";
}

function formatSize(bytes: number): string {
  if (!Number.isFinite(bytes) || bytes < 0) return "Size unavailable";
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

function statusLabel(status: string): string {
  return status.replaceAll("_", " ");
}

function isTrendResult(value: unknown): value is TrendResult {
  return typeof value === "object" && value !== null &&
    (value as { analysis_type?: unknown }).analysis_type === "conditional_response_surface" &&
    Array.isArray((value as { conditional_effects?: unknown }).conditional_effects) &&
    Array.isArray((value as { prediction_grid?: unknown }).prediction_grid);
}

function responseQuery(query: string, operation: string, offset: number): string {
  const params = new URLSearchParams({ q: query, offset: String(offset) });
  if (operation) params.set("operation", operation);
  return params.toString();
}

function artifactReferences(run: RunDetail): Array<{ name: string; artifact: ArtifactReference }> {
  const all: Array<{ name: string; artifact?: ArtifactReference | null }> = [
    { name: "Run specification", artifact: run.spec_artifact },
    ...(run.input_artifacts ?? []).map((artifact, index) => ({ name: `Input ${index + 1}`, artifact })),
    ...(run.output_artifacts ?? []).map((artifact, index) => ({ name: `Output ${index + 1}`, artifact })),
    { name: "Result", artifact: run.result_artifact },
  ];
  const seen = new Set<string>();
  return all.flatMap(({ name, artifact }) => {
    if (!artifact || seen.has(artifact.sha256)) return [];
    seen.add(artifact.sha256);
    return [{ name, artifact }];
  });
}

function resultPreview(result: unknown): string {
  if (result === undefined || result === null) return "No result payload was returned.";
  const serialized = JSON.stringify(result, null, 2);
  if (!serialized) return "No result payload was returned.";
  return serialized.length > 10_000 ? serialized.slice(0, 10_000) + "\n… preview shortened" : serialized;
}

export default function DataBrowser({ onOpenStudy, onOpenRun }: {
  onOpenStudy: (id: string) => void;
  onOpenRun: (id: string, operation: string) => void;
}) {
  const [tab, setTab] = useState<Tab>("runs");
  const [queryInput, setQueryInput] = useState("");
  const [query, setQuery] = useState("");
  const [operation, setOperation] = useState("");
  const [status, setStatus] = useState<StatusFilter>("all");
  const [offset, setOffset] = useState(0);
  const [previousOffsets, setPreviousOffsets] = useState<number[]>([]);
  const [refreshVersion, setRefreshVersion] = useState(0);
  const [runs, setRuns] = useState<CatalogRun[]>([]);
  const [jobs, setJobs] = useState<CatalogJob[]>([]);
  const [studies, setStudies] = useState<SavedStudy[]>([]);
  const [nextOffset, setNextOffset] = useState<number | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [selectedRunId, setSelectedRunId] = useState("");
  const [detail, setDetail] = useState<RunEnvelope | null>(null);
  const [detailError, setDetailError] = useState("");
  const [detailBusy, setDetailBusy] = useState(false);

  useEffect(() => {
    const timer = window.setTimeout(() => {
      setQuery(queryInput.trim());
      setOffset(0);
      setPreviousOffsets([]);
    }, queryInput ? 250 : 0);
    return () => window.clearTimeout(timer);
  }, [queryInput]);

  useEffect(() => {
    if (!selectedRunId) {
      setDetail(null);
      setDetailError("");
      return;
    }
    const controller = new AbortController();
    setDetailBusy(true);
    setDetailError("");
    fetchJson<RunEnvelope>(`/api/runs/${encodeURIComponent(selectedRunId)}`, "Could not load the saved analysis.", { signal: controller.signal })
      .then(setDetail)
      .catch((cause) => { if (!controller.signal.aborted) setDetailError(cause.message); })
      .finally(() => { if (!controller.signal.aborted) setDetailBusy(false); });
    return () => controller.abort();
  }, [selectedRunId, refreshVersion]);

  useEffect(() => {
    if (tab === "studies") return;
    const controller = new AbortController();
    setError("");
    setBusy(true);
    const endpoint = tab === "runs" ? "/api/catalog/runs" : "/api/catalog/jobs";
    const fallback = tab === "runs" ? "Could not load analysis runs." : "Could not load analysis attempts.";
    const request = endpoint + "?" + responseQuery(query, operation, offset);
    const loadPage = tab === "runs"
      ? fetchJson<RunList>(request, fallback, { signal: controller.signal }).then((payload) => {
        setRuns(payload.runs ?? []);
        setNextOffset(typeof payload.next_offset === "number" ? payload.next_offset : null);
      })
      : fetchJson<JobList>(request, fallback, { signal: controller.signal }).then((payload) => {
        setJobs(payload.jobs ?? []);
        setNextOffset(typeof payload.next_offset === "number" ? payload.next_offset : null);
      });
    loadPage
      .catch((cause) => { if (!controller.signal.aborted) setError(cause.message); })
      .finally(() => { if (!controller.signal.aborted) setBusy(false); });
    return () => controller.abort();
  }, [tab, query, operation, offset, refreshVersion]);

  useEffect(() => {
    if (tab !== "studies") return;
    const controller = new AbortController();
    setBusy(true);
    setError("");
    fetchJson<{ studies: SavedStudy[] }>("/api/studies", "Could not load saved studies.", { signal: controller.signal })
      .then((payload) => setStudies(payload.studies ?? []))
      .catch((cause) => { if (!controller.signal.aborted) setError(cause.message); })
      .finally(() => { if (!controller.signal.aborted) setBusy(false); });
    return () => controller.abort();
  }, [tab, refreshVersion]);

  const operationOptions: Array<[string, string]> = OPERATION_OPTIONS.map(
    ([value, label]): [string, string] => [value, label],
  );
  for (const value of [...runs.map((run) => run.operation), ...jobs.map((job) => job.operation)]) {
    if (value && !operationOptions.some(([known]) => known === value)) operationOptions.push([value, value]);
  }
  const statusOptions: Array<[string, string]> = [...STATUS_OPTIONS];
  for (const value of [...runs.map((run) => run.status), ...jobs.map((job) => job.status)]) {
    if (value && !statusOptions.some(([known]) => known === value)) statusOptions.push([value, statusLabel(value)]);
  }

  const trendReport = isTrendResult(detail?.result) ? detail.result : null;

  const filteredRuns = useMemo(
    () => status === "all" ? runs : runs.filter((run) => run.status === status),
    [runs, status],
  );
  const filteredJobs = useMemo(
    () => status === "all" ? jobs : jobs.filter((job) => job.status === status),
    [jobs, status],
  );
  const filteredStudies = useMemo(() => {
    const needle = query.toLocaleLowerCase();
    return studies.filter((study) => !needle || [
      study.study_name, study.source_file_name, study.analysis_time, study.id,
    ].some((value) => value?.toLocaleLowerCase().includes(needle)));
  }, [studies, query]);

  function changeTab(next: Tab) {
    setTab(next);
    setOffset(0);
    setPreviousOffsets([]);
    setStatus("all");
    setOperation("");
    setError("");
  }

  function openRun(runId: string, operationName: string): void {
    if (operationName === "flexural" || operationName === "fdm-l2-isotropic") {
      onOpenRun(runId, operationName);
    } else {
      setSelectedRunId(runId);
    }
  }

  return <section className="panel data-browser" aria-labelledby="data-browser-heading">
    <div className="db-heading">
      <div>
        <h2 id="data-browser-heading">Analysis catalogue</h2>
        <p>Find saved specimen runs, trend analyses, study workspaces and execution attempts.</p>
      </div>
      <button className="button button-secondary" onClick={() => setRefreshVersion((value) => value + 1)}>Refresh catalogue</button>
    </div>

    <div className="db-tabs" role="tablist" aria-label="Analysis catalogue">
      {([
        ["runs", "Analysis runs"],
        ["studies", "Saved studies"],
        ["attempts", "Attempts"],
      ] as Array<[Tab, string]>).map(([id, label]) =>
        <button key={id} type="button" role="tab" aria-selected={tab === id}
          aria-controls={`db-panel-${id}`} id={`db-tab-${id}`}
          className={tab === id ? "db-tab active" : "db-tab"} onClick={() => changeTab(id)}>
          {label}
        </button>,
      )}
    </div>

    <div className="db-controls">
      <label className="field">
        <span>Search this catalogue</span>
        <input type="search" value={queryInput} onChange={(event) => setQueryInput(event.target.value)}
          placeholder={tab === "studies" ? "Study name, file or ID" : "ID, specimen, campaign, source or status"} />
      </label>
      {tab !== "studies" && <>
        <label className="field">
          <span>Analysis operation</span>
          <select value={operation} onChange={(event) => { setOperation(event.target.value); setOffset(0); setPreviousOffsets([]); }}>
            {operationOptions.map(([value, label]) => <option key={value || "all"} value={value}>{label}</option>)}
          </select>
        </label>
        <label className="field">
          <span>Status</span>
          <select value={status} onChange={(event) => { setStatus(event.target.value as StatusFilter); setOffset(0); setPreviousOffsets([]); }}>
            {statusOptions.map(([value, label]) => <option key={value} value={value}>{label}</option>)}
          </select>
        </label>
      </>}
    </div>

    {error && <p className="db-alert" role="alert">{error}</p>}
    {busy && !error && <p className="db-loading" role="status">Loading catalogue…</p>}

    <div id={`db-panel-${tab}`} role="tabpanel" aria-labelledby={`db-tab-${tab}`}>
      {tab === "runs" && !busy && !error && <>
        <div className="db-results-caption">
          <span>{filteredRuns.length} run{filteredRuns.length === 1 ? "" : "s"} on this page</span>
          <span>Trend analyses are saved as immutable runs with links to their source specimens.</span>
        </div>
        {filteredRuns.length ? <div className="db-table-wrap" role="region" aria-label="Analysis runs" tabIndex={0}>
          <table className="db-table">
            <thead><tr>
              <th scope="col">Created</th><th scope="col">Analysis / sample</th><th scope="col">Campaign / cohort</th>
              <th scope="col">Origin</th><th scope="col">Status</th><th scope="col">Open</th>
            </tr></thead>
            <tbody>{filteredRuns.map((run) => <tr key={run.id} className={selectedRunId === run.id ? "selected" : undefined}>
              <td>{formatDate(run.created_at)}</td>
              <td><strong>{run.operation}</strong><small>{run.specimen_id || run.source_filename || run.id}</small></td>
              <td>{run.campaign_id || "—"}<small>{run.study_id || "Study not recorded"}</small><small>{run.material_form || run.cohort || "Cohort not set"} · {run.evidence_type || "Evidence type unknown"}</small></td>
              <td>{run.source_origin || "Not recorded"}</td>
              <td><span className={`db-status ${run.status}`}>{statusLabel(run.status)}</span></td>
              <td className="db-row-actions">
                <button className="text-button" onClick={() => setSelectedRunId(run.id)}>Details</button>
                <button className="text-button" onClick={() => openRun(run.id, run.operation)}>Open</button>
              </td>
            </tr>)}</tbody>
          </table>
        </div> : <p className="db-empty">No analysis runs match the current filters.</p>}
      </>}

      {tab === "studies" && !busy && !error && <>
        {filteredStudies.length ? <div className="db-table-wrap" role="region" aria-label="Saved studies" tabIndex={0}>
          <table className="db-table">
            <thead><tr><th scope="col">Study</th><th scope="col">Source file</th><th scope="col">Last analysis</th><th scope="col">Saved</th><th scope="col">Open</th></tr></thead>
            <tbody>{filteredStudies.map((study) => <tr key={study.id}>
              <td><strong>{study.study_name}</strong><small>{study.id}</small></td>
              <td>{study.source_file_name || "No source file recorded"}</td>
              <td>{study.analysis_time ? formatDate(study.analysis_time) : "No analysis time recorded"}</td>
              <td>{formatDate(study.saved_at)}</td>
              <td><button className="text-button" onClick={() => onOpenStudy(study.id)}>Open study</button></td>
            </tr>)}</tbody>
          </table>
        </div> : <p className="db-empty">No saved studies match this search.</p>}
      </>}

      {tab === "attempts" && !busy && !error && <>
        {filteredJobs.length ? <div className="db-table-wrap" role="region" aria-label="Analysis attempts" tabIndex={0}>
          <table className="db-table">
            <thead><tr><th scope="col">Updated</th><th scope="col">Operation</th><th scope="col">Attempt ID</th><th scope="col">Status</th><th scope="col">Result</th></tr></thead>
            <tbody>{filteredJobs.map((job) => <tr key={job.id}>
              <td>{formatDate(job.updated_at || job.created_at)}</td>
              <td>{job.operation}</td>
              <td><code>{job.id}</code>{job.error && <small className="db-error-text">{job.error}</small>}</td>
              <td><span className={`db-status ${job.status}`}>{statusLabel(job.status)}</span></td>
              <td>{job.run_id
                ? <button className="text-button" onClick={() => openRun(job.run_id!, job.operation)}>Open result</button>
                : <span>Not yet saved</span>}</td>
            </tr>)}</tbody>
          </table>
        </div> : <p className="db-empty">No attempts match the current filters.</p>}
      </>}
    </div>

    {tab !== "studies" && (previousOffsets.length > 0 || nextOffset !== null) && <div className="db-pagination">
      <button className="button button-secondary" disabled={busy || previousOffsets.length === 0}
        onClick={() => {
          const priorOffset = previousOffsets[previousOffsets.length - 1];
          setOffset(priorOffset);
          setPreviousOffsets((previous) => previous.slice(0, -1));
        }}>Previous page</button>
      <span>Page {previousOffsets.length + 1}</span>
      <button className="button button-secondary" disabled={busy || nextOffset === null}
        onClick={() => {
          if (nextOffset === null) return;
          setPreviousOffsets((previous) => [...previous, offset]);
          setOffset(nextOffset);
        }}>Next page</button>
    </div>}

    {selectedRunId && <div className="db-detail-backdrop" role="presentation" onMouseDown={(event) => {
      if (event.target === event.currentTarget) setSelectedRunId("");
    }}>
      <section className="db-detail" role="dialog" aria-modal="true" aria-labelledby="db-detail-title"
        tabIndex={-1} onKeyDown={(event) => {
          if (event.key === "Escape") {
            event.stopPropagation();
            setSelectedRunId("");
            return;
          }
          if (event.key !== "Tab") return;
          const controls = event.currentTarget.querySelectorAll<HTMLElement>(
            'button:not([disabled]), a[href], input:not([disabled]), select:not([disabled]), [tabindex]:not([tabindex="-1"])',
          );
          if (!controls.length) {
            event.preventDefault();
            return;
          }
          const first = controls[0];
          const last = controls[controls.length - 1];
          if (event.shiftKey && document.activeElement === first) {
            event.preventDefault();
            last.focus();
          } else if (!event.shiftKey && document.activeElement === last) {
            event.preventDefault();
            first.focus();
          }
        }}>
        <div className="db-detail-heading">
          <div><h3 id="db-detail-title">Analysis details</h3><code>{selectedRunId}</code></div>
          <button type="button" autoFocus className="button button-secondary" onClick={() => setSelectedRunId("")}>Close</button>
        </div>
        {detailBusy && <p role="status">Loading run record and results…</p>}
        {detailError && <p className="db-alert" role="alert">{detailError}</p>}
        {detail?.run && <>
          <dl className="db-detail-grid">
            <div><dt>Operation</dt><dd>{detail.run.operation}</dd></div>
            <div><dt>Status</dt><dd>{statusLabel(detail.run.status)}</dd></div>
            <div><dt>Created</dt><dd>{formatDate(detail.run.created_at)}</dd></div>
            <div><dt>Source file</dt><dd>{detail.source_filename || "No source filename recorded"}</dd></div>
            <div><dt>Linked specimen runs</dt><dd>{detail.run.upstream_run_ids?.length ?? 0}</dd></div>
          </dl>
          {detail.run.error && <p className="db-alert" role="alert">{detail.run.error}</p>}
          {trendReport && <section className="db-trend-preview">
            <h4>Conditional response results</h4>
            <p>{trendReport.specimen_count} specimens · {trendReport.print_batch_count} production batches · {trendReport.outcome} ({trendReport.unit})</p>
            <p>Each effect is the estimated change per {formatNumber(trendReport.effect_step)} {factorLabel(trendReport.focal_factor)}, conditional on {factorLabel(trendReport.moderator_factor)}. These are association estimates, not causal effects.</p>
            <ConditionalEffectChart result={trendReport} />
            <ResponseSurfaceChart result={trendReport} />
          </section>}
          <div className="db-detail-actions">
            <button className="button button-primary" onClick={() => openRun(selectedRunId, detail.run!.operation)}>Open analysis</button>
            {detail.run.upstream_run_ids?.map((id) =>
              <button key={id} className="text-button" onClick={() => { setSelectedRunId(id); }}>
                Source run {id.slice(0, 8)}
              </button>)}
          </div>
          <h4>Artifacts</h4>
          <ul className="db-artifacts">
            {artifactReferences(detail.run).map(({ name, artifact }) => <li key={artifact.sha256}>
              <span><strong>{name}</strong><small>{artifact.media_type} · {formatSize(artifact.size_bytes)}</small></span>
              <a className="button button-secondary" href={`/api/artifacts/${artifact.sha256}`} download={`${name.toLowerCase().replaceAll(" ", "-")}-${artifact.sha256.slice(0, 8)}`}>
                Download
              </a>
            </li>)}
          </ul>
          {detail.result !== undefined && <details className="db-result-json">
            <summary>Inspect result JSON</summary><pre>{resultPreview(detail.result)}</pre>
          </details>}
        </>}
      </section>
    </div>}
  </section>;
}
