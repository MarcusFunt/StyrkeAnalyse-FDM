import { useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import { fetchJson } from "./lib/runnerClient";
import { TrendReportView, type TrendResult } from "./FlexureTrends";
import "./DataBrowser.css";

type Tab = "runs" | "studies" | "attempts";
type Cohort = { source_origin: string; material_form: string; evidence_type: string; campaign_id: string };
const EMPTY_COHORT: Cohort = { source_origin: "", material_form: "", evidence_type: "", campaign_id: "" };

type CatalogRun = {
  id: string;
  operation: string;
  status: string;
  created_at: string;
  source_origin?: string | null;
  campaign_id?: string | null;
  study_id?: string | null;
  specimen_id?: string | null;
  title?: string | null;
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

type RunList = { runs: CatalogRun[]; next_cursor: string | null };
type JobList = { jobs: CatalogJob[]; next_cursor: string | null };

const OPERATION_OPTIONS = [
  ["", "All operations"],
  ["flexural", "Flexure specimen"],
  ["flexure-trends", "Flexure trend model"],
  ["campaign", "Tensile campaign"],
  ["tensile", "Tensile specimen"],
  ["fdm-l2-isotropic", "Isotropic FEM"],
] as const;
const STATUS_OPTIONS: Array<[string, string]> = [
  ["", "Any status"],
  ["succeeded", "Succeeded"],
  ["failed", "Failed"],
  ["queued", "Queued"],
  ["running", "Running"],
  ["cancelled", "Cancelled"],
];
const TABS: Array<[Tab, string]> = [["runs", "Analysis runs"], ["studies", "Saved studies"], ["attempts", "Attempts"]];
const COHORT_FIELDS: Array<[Exclude<keyof Cohort, "campaign_id">, string, string, Array<[string, string]>]> = [
  ["source_origin", "Cohort origin", "Any origin", [
    ["laboratory", "Laboratory"], ["published", "Published"], ["synthetic", "Synthetic"],
  ]],
  ["material_form", "Material / structure form", "Any material form", [
    ["solid_fdm", "Solid FDM"], ["modified_pla", "Modified PLA"], ["injection_moulded", "Injection moulded"],
    ["lattice", "Lattice"], ["other", "Other"], ["unknown", "Unclassified"],
  ]],
  ["evidence_type", "Evidence type", "Any evidence type", [
    ["raw_measurement", "Raw measurement"], ["digitized_trace", "Digitized specimen trace"],
  ]],
];

function formatDate(value?: string | null): string {
  if (!value) return "Date unavailable";
  const parsed = new Date(value);
  return Number.isNaN(parsed.getTime()) ? value : parsed.toLocaleString();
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

function responseQuery(query: string, operation: string, status: string, cursor: string, cohort?: Cohort): string {
  const params = new URLSearchParams();
  if (query) params.set("q", query);
  if (operation) params.set("operation", operation);
  if (status) params.set("status", status);
  if (cursor) params.set("before", cursor);
  for (const [field, value] of Object.entries(cohort ?? {})) {
    if (value) params.set(field, value);
  }
  return params.toString();
}

function artifactExtension(mediaType: string): string {
  const type = mediaType.split(";")[0].trim().toLowerCase();
  if (type === "application/json" || type.endsWith("+json")) return ".json";
  if (type === "text/csv") return ".csv";
  if (type === "text/tab-separated-values") return ".tsv";
  if (type === "text/plain") return ".txt";
  if (type === "application/vnd.gmsh.msh") return ".msh";
  if (type === "application/vnd.xdmf+xml") return ".xdmf";
  if (type === "application/x-hdf5") return ".h5";
  return ".bin";
}

function artifactReferences(run: RunDetail, sourceFilename?: string | null): Array<{ name: string; filename: string; artifact: ArtifactReference }> {
  const all: Array<{ name: string; artifact?: ArtifactReference | null; nativeName?: string | null }> = [
    { name: "Run specification", artifact: run.spec_artifact },
    { name: "Result", artifact: run.result_artifact },
    ...(run.input_artifacts ?? []).map((artifact, index) => ({
      name: index === 0 && sourceFilename ? "Original input" : `Input ${index + 1}`,
      artifact,
      nativeName: index === 0 ? sourceFilename : null,
    })),
    ...(run.output_artifacts ?? []).map((artifact, index) => ({ name: `Output ${index + 1}`, artifact })),
  ];
  const seen = new Set<string>();
  return all.flatMap(({ name, artifact, nativeName }) => {
    if (!artifact || seen.has(artifact.sha256)) return [];
    seen.add(artifact.sha256);
    // Keep an original TXT/CSV/TSV/JSON basename when the source has one.
    const basename = nativeName?.split(/[/\\]/).pop();
    const safeBasename = basename && /^[a-z0-9 _().,+-]+\.(csv|tsv|txt|json)$/i.test(basename) ? basename : null;
    const filename = safeBasename ?? `${name.toLowerCase().replaceAll(" ", "-")}-${artifact.sha256.slice(0, 8)}${artifactExtension(artifact.media_type)}`;
    return [{ name, filename, artifact }];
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
  const [status, setStatus] = useState("");
  const [cohort, setCohort] = useState<Cohort>(EMPTY_COHORT);
  const [campaignInput, setCampaignInput] = useState("");
  const [cursor, setCursor] = useState("");
  const [previousCursors, setPreviousCursors] = useState<string[]>([]);
  const [refreshVersion, setRefreshVersion] = useState(0);
  const [runs, setRuns] = useState<CatalogRun[]>([]);
  const [jobs, setJobs] = useState<CatalogJob[]>([]);
  const [studies, setStudies] = useState<SavedStudy[]>([]);
  const [nextCursor, setNextCursor] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [selectedRunId, setSelectedRunId] = useState("");
  const [visiblePageKey, setVisiblePageKey] = useState("");
  const pageKey = JSON.stringify([tab, query, operation, status, cohort, cursor, refreshVersion]);
  const pageLoading = busy || (tab !== "studies" && visiblePageKey !== pageKey);
  const [detailState, setDetailState] = useState<{ id: string; payload?: RunEnvelope; error?: string } | null>(null);
  const launcher = useRef<HTMLElement | null>(null);
  const closeButton = useRef<HTMLButtonElement>(null);
  const catalogueHeading = useRef<HTMLHeadingElement>(null);

  function resetPage() {
    setCursor("");
    setPreviousCursors([]);
  }

  useEffect(() => {
    const timer = window.setTimeout(() => {
      setQuery(queryInput.trim());
      setCohort((current) => ({ ...current, campaign_id: campaignInput.trim() }));
      resetPage();
    }, queryInput || campaignInput ? 250 : 0);
    return () => window.clearTimeout(timer);
  }, [queryInput, campaignInput]);

  useLayoutEffect(() => {
    if (selectedRunId) closeButton.current?.focus();
  }, [selectedRunId]);

  useEffect(() => {
    if (!selectedRunId) return;
    const controller = new AbortController();
    setDetailState(null);
    const id = selectedRunId;
    fetchJson<RunEnvelope>(`/api/runs/${encodeURIComponent(id)}`, "Could not load the saved analysis.", { signal: controller.signal })
      .then((payload) => {
        if (controller.signal.aborted) return;
        if (payload.run?.id !== id) {
          setDetailState({ id, error: "The server returned a different analysis record." });
          return;
        }
        setDetailState({ id, payload });
      })
      .catch((cause) => { if (!controller.signal.aborted) setDetailState({ id, error: cause.message }); });
    return () => controller.abort();
  }, [selectedRunId, refreshVersion]);

  useEffect(() => {
    if (tab === "studies") return;
    const controller = new AbortController();
    setError("");
    setBusy(true);
    const endpoint = tab === "runs" ? "/api/catalog/runs" : "/api/catalog/jobs";
    const fallback = tab === "runs" ? "Could not load analysis runs." : "Could not load analysis attempts.";
    const request = endpoint + "?" + responseQuery(query, operation, status, cursor, tab === "runs" ? cohort : undefined);
    const loadPage = tab === "runs"
      ? fetchJson<RunList>(request, fallback, { signal: controller.signal }).then((payload) => {
        if (controller.signal.aborted) return;
        setRuns(payload.runs ?? []);
        setNextCursor(typeof payload.next_cursor === "string" ? payload.next_cursor : null);
      })
      : fetchJson<JobList>(request, fallback, { signal: controller.signal }).then((payload) => {
        if (controller.signal.aborted) return;
        setJobs(payload.jobs ?? []);
        setNextCursor(typeof payload.next_cursor === "string" ? payload.next_cursor : null);
      });
    loadPage
      .catch((cause) => { if (!controller.signal.aborted) setError(cause.message); })
      .finally(() => {
        if (controller.signal.aborted) return;
        setVisiblePageKey(pageKey);
        setBusy(false);
      });
    return () => controller.abort();
  }, [tab, query, operation, status, cohort, cursor, refreshVersion, pageKey]);

  useEffect(() => {
    if (tab !== "studies") return;
    const controller = new AbortController();
    setBusy(true);
    setError("");
    fetchJson<{ studies: SavedStudy[] }>("/api/studies", "Could not load saved studies.", { signal: controller.signal })
      .then((payload) => { if (!controller.signal.aborted) setStudies(payload.studies ?? []); })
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
  const currentDetail = detailState?.id === selectedRunId ? detailState : null;
  const detail = currentDetail?.payload;
  const detailError = currentDetail?.error;
  const detailBusy = Boolean(selectedRunId && !currentDetail);
  const trendReport = isTrendResult(detail?.result) ? detail.result : null;

  const filteredStudies = useMemo(() => {
    const needle = query.toLocaleLowerCase();
    return studies.filter((study) => !needle || [
      study.study_name, study.source_file_name, study.analysis_time, study.id,
    ].some((value) => value?.toLocaleLowerCase().includes(needle)));
  }, [studies, query]);

  function changeTab(next: Tab) {
    setTab(next);
    resetPage();
    setStatus("");
    setOperation("");
    setCohort(EMPTY_COHORT);
    setCampaignInput("");
    setError("");
  }

  function showDetails(id: string) {
    if (id === selectedRunId) return;
    if (!selectedRunId && document.activeElement instanceof HTMLElement) {
      launcher.current = document.activeElement;
    }
    setDetailState(null);
    setSelectedRunId(id);
  }

  function closeDetails() {
    setSelectedRunId("");
    setDetailState(null);
    requestAnimationFrame(() => {
      if (launcher.current?.isConnected) launcher.current.focus();
      else catalogueHeading.current?.focus();
      launcher.current = null;
    });
  }

  function openRun(runId: string, operationName: string): void {
    if (operationName === "flexural" || operationName === "fdm-l2-isotropic") {
      onOpenRun(runId, operationName);
    } else {
      showDetails(runId);
    }
  }

  return <section className="panel data-browser" aria-labelledby="data-browser-heading">
    <div className="db-heading">
      <div>
        <h2 id="data-browser-heading" ref={catalogueHeading} tabIndex={-1}>Analysis catalogue</h2>
        <p>Find saved specimen runs, trend analyses, study workspaces and execution attempts.</p>
      </div>
      <button className="button button-secondary" onClick={() => { resetPage(); setRefreshVersion((value) => value + 1); }}>Refresh catalogue</button>
    </div>

    <div className="db-tabs" role="tablist" aria-label="Analysis catalogue">
      {TABS.map(([id, label], index) =>
        <button key={id} type="button" role="tab" aria-selected={tab === id}
          aria-controls={tab === id ? `db-panel-${id}` : undefined} id={`db-tab-${id}`}
          tabIndex={tab === id ? 0 : -1}
          className={tab === id ? "db-tab active" : "db-tab"} onClick={() => changeTab(id)}
          onKeyDown={(event) => {
            const count = TABS.length;
            const next = event.key === "ArrowRight" ? (index + 1) % count
              : event.key === "ArrowLeft" ? (index + count - 1) % count
                : event.key === "Home" ? 0 : event.key === "End" ? count - 1 : -1;
            if (next === -1) return;
            event.preventDefault();
            const nextId = TABS[next][0];
            changeTab(nextId);
            document.getElementById(`db-tab-${nextId}`)?.focus();
          }}>
          {label}
        </button>,
      )}
    </div>

    <div className={tab === "runs" ? "db-controls db-cohort-controls" : "db-controls"}>
      <label className="field">
        <span>Search this catalogue</span>
        <input type="search" value={queryInput} onChange={(event) => setQueryInput(event.target.value)}
          placeholder={tab === "studies" ? "Study name, file or ID" : "ID, specimen, campaign, source or status"} />
      </label>
      {tab !== "studies" && <>
        <label className="field">
          <span>Analysis operation</span>
          <select value={operation} onChange={(event) => { setOperation(event.target.value); resetPage(); }}>
            {operationOptions.map(([value, label]) => <option key={value || "all"} value={value}>{label}</option>)}
          </select>
        </label>
        <label className="field">
          <span>Status</span>
          <select aria-label="Status" value={status} onChange={(event) => { setStatus(event.target.value); resetPage(); }}>
            {STATUS_OPTIONS.filter(([value]) => tab === "attempts" || ["", "succeeded", "failed"].includes(value))
              .map(([value, label]) => <option key={value || "any"} value={value}>{label}</option>)}
          </select>
        </label>
      </>}
      {tab === "runs" && <>
        {COHORT_FIELDS.map(([key, label, any, options]) => <label className="field" key={key}>
          <span>{label}</span>
          <select aria-label={label} value={cohort[key]} onChange={(event) => {
            setCohort((current) => ({ ...current, [key]: event.target.value }));
            resetPage();
          }}>
            <option value="">{any}</option>
            {options.map(([value, name]) => <option value={value} key={value}>{name}</option>)}
          </select>
        </label>)}
        <label className="field">
          <span>Exact campaign ID</span>
          <input type="search" maxLength={256} placeholder="Case-sensitive ID" value={campaignInput} onChange={(event) => setCampaignInput(event.target.value)} />
        </label>
      </>}
    </div>

    {error && <p className="db-alert" role="alert">{error}</p>}
    {pageLoading && !error && <p className="db-loading" role="status">Loading catalogue…</p>}

    <div id={`db-panel-${tab}`} role="tabpanel" aria-labelledby={`db-tab-${tab}`}>
      {tab === "runs" && !pageLoading && !error && <>
        <div className="db-results-caption">
          <span>{runs.length} run{runs.length === 1 ? "" : "s"} on this page</span>
          <span>Trend analyses are saved as immutable runs with links to their source specimens.</span>
        </div>
        {runs.length ? <div className="db-table-wrap" role="region" aria-label="Analysis runs" tabIndex={0}>
          <table className="db-table">
            <thead><tr>
              <th scope="col">Created</th><th scope="col">Analysis / sample</th><th scope="col">Campaign / cohort</th>
              <th scope="col">Origin</th><th scope="col">Status</th><th scope="col">Open</th>
            </tr></thead>
            <tbody>{runs.map((run) => <tr key={run.id} className={selectedRunId === run.id ? "selected" : undefined}>
              <td>{formatDate(run.created_at)}</td>
              <td><strong>{run.operation}</strong><small>{run.specimen_id || run.title || run.source_filename || run.id}</small></td>
              <td>{run.campaign_id || "—"}<small>{run.study_id || "Study not recorded"}</small><small>{run.material_form || run.cohort || "Cohort not set"} · {run.evidence_type || "Evidence type unknown"}</small></td>
              <td>{run.source_origin || "Not recorded"}</td>
              <td><span className={`db-status ${run.status}`}>{statusLabel(run.status)}</span></td>
              <td className="db-row-actions">
                <button className="text-button" onClick={() => showDetails(run.id)}>Details</button>
                <button className="text-button" onClick={() => openRun(run.id, run.operation)}>Open</button>
              </td>
            </tr>)}</tbody>
          </table>
        </div> : <p className="db-empty">{cursor ? "No analysis runs remain on this page. Refresh to see the latest results." : "No analysis runs match the current filters."}</p>}
      </>}

      {tab === "studies" && !pageLoading && !error && <>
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

      {tab === "attempts" && !pageLoading && !error && <>
        {jobs.length ? <div className="db-table-wrap" role="region" aria-label="Analysis attempts" tabIndex={0}>
          <table className="db-table">
            <thead><tr><th scope="col">Updated</th><th scope="col">Operation</th><th scope="col">Attempt ID</th><th scope="col">Status</th><th scope="col">Result</th></tr></thead>
            <tbody>{jobs.map((job) => <tr key={job.id}>
              <td>{formatDate(job.updated_at || job.created_at)}</td>
              <td>{job.operation}</td>
              <td><code>{job.id}</code>{job.error && <small className="db-error-text">{job.error}</small>}</td>
              <td><span className={`db-status ${job.status}`}>{statusLabel(job.status)}</span></td>
              <td>{job.run_id
                ? <button className="text-button" onClick={() => openRun(job.run_id!, job.operation)}>Open result</button>
                : <span>Not yet saved</span>}</td>
            </tr>)}</tbody>
          </table>
        </div> : <p className="db-empty">{cursor ? "No attempts remain on this page. Refresh to see the latest results." : "No attempts match the current filters."}</p>}
      </>}
    </div>

    {tab !== "studies" && !error && (previousCursors.length > 0 || nextCursor !== null) && <div className="db-pagination">
      <button className="button button-secondary" disabled={pageLoading || previousCursors.length === 0}
        onClick={() => {
          const priorCursor = previousCursors[previousCursors.length - 1];
          setCursor(priorCursor);
          setPreviousCursors((previous) => previous.slice(0, -1));
        }}>Previous page</button>
      <span>Page {previousCursors.length + 1}</span>
      <button className="button button-secondary" disabled={pageLoading || nextCursor === null}
        onClick={() => {
          if (nextCursor === null) return;
          setPreviousCursors((previous) => [...previous, cursor]);
          setCursor(nextCursor);
        }}>Next page</button>
    </div>}

    {selectedRunId && <div className="db-detail-backdrop" role="presentation" onMouseDown={(event) => {
      if (event.target === event.currentTarget) closeDetails();
    }}>
      <section className="db-detail" role="dialog" aria-modal="true" aria-labelledby="db-detail-title"
        tabIndex={-1} onKeyDown={(event) => {
          if (event.key === "Escape") {
            event.stopPropagation();
            closeDetails();
            return;
          }
          if (event.key !== "Tab") return;
          const controls = Array.from(event.currentTarget.querySelectorAll<HTMLElement>(
            'button:not([disabled]), a[href], summary, input:not([disabled]), select:not([disabled]), [tabindex]:not([tabindex="-1"])',
          )).filter((control) => control.getClientRects().length > 0);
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
          <button type="button" ref={closeButton} className="button button-secondary" onClick={closeDetails}>Close</button>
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
            <TrendReportView result={trendReport} runId={detail.run.id} historical />
          </section>}
          <div className="db-detail-actions">
            {["flexural", "fdm-l2-isotropic"].includes(detail.run.operation) &&
              <button className="button button-primary" onClick={() => openRun(detail.run!.id, detail.run!.operation)}>Open analysis</button>}
            {detail.run.upstream_run_ids?.map((id) =>
              <button key={id} className="text-button" onClick={() => showDetails(id)}>
                Source run {id.slice(0, 8)}
              </button>)}
          </div>
          <h4>Artifacts</h4>
          <ul className="db-artifacts">
            {artifactReferences(detail.run, detail.source_filename).map(({ name, filename, artifact }) => <li key={artifact.sha256}>
              <span><strong>{name}</strong><small>{artifact.media_type} · {formatSize(artifact.size_bytes)}</small></span>
              <a className="button button-secondary" href={`/api/artifacts/${artifact.sha256}`} download={filename}>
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
