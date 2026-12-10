import { useEffect, useState, type FormEvent } from "react";
import { explainReason, formatDate, metricLabels, numberLabel, sourceLabel, RUN_ID, type FlexureRunSummary, type Origin } from "./lib/flexure";
import { fetchJson, postJson } from "./lib/runnerClient";
import RunHistory from "./RunHistory";
import FlexureTrends from "./FlexureTrends";
import { makeComparisonExport, makeComparisonPng, type Comparison, type ComparisonSelection } from "./lib/flexureComparisonExport";

type RunList = { runs: FlexureRunSummary[]; next_offset: number | null; missing?: string[] };

function useRuns(ids: string[] | null, query: string, offset: number, version: string) {
  const [value, setValue] = useState<RunList | null>(null);
  const [error, setError] = useState("");
  const idQuery = ids?.join(",") ?? null;
  useEffect(() => {
    setError("");
    setValue(null);
    if (idQuery === "") return;
    const controller = new AbortController();
    const search = idQuery === null ? new URLSearchParams({ q: query, offset: String(offset) }) : new URLSearchParams({ ids: idQuery });
    const timer = window.setTimeout(() => {
      fetchJson<RunList>("/api/flexure/runs?" + search, "Could not read saved bending runs.", { signal: controller.signal })
        .then(setValue)
        .catch((cause) => { if (!controller.signal.aborted) setError(cause.message); });
    }, query ? 250 : 0);
    return () => { window.clearTimeout(timer); controller.abort(); };
  }, [idQuery, query, offset, version]);
  return { value, error };
}

function RunsTable({ runs, open, onDetach, busy }: {
  runs: FlexureRunSummary[]; open: (id: string) => void; onDetach?: (id: string) => void; busy: boolean;
}) {
  return <ul className="flex-run-list">{runs.map((run) => <li key={run.id}>
    <div><strong>{run.specimen_id || "Unnamed specimen"}</strong>
      <p>{run.configuration_id || "Configuration unavailable"} · {run.orientation || "Orientation unavailable"} · {sourceLabel(run.source_origin)}</p>
      <p>{formatDate(run.created_at)} · {run.status} · {run.source_filename || "Filename unavailable"}</p>
      {run.error && <p>{run.error}</p>}
    </div>
    <div className="flex-actions">
      {run.status === "succeeded" && <button className="button button-secondary" disabled={busy} onClick={() => open(run.id)}>Open {run.specimen_id || "run"}</button>}
      {onDetach && <button className="text-button" disabled={busy} onClick={() => onDetach(run.id)}>Detach from study</button>}
    </div>
  </li>)}</ul>;
}

function CampaignComparison({ runs, download }: {
  runs: FlexureRunSummary[];
  download: (name: string, body: string, mime: string) => void;
}) {
  const [campaign, setCampaign] = useState("");
  const [origin, setOrigin] = useState<Origin>("laboratory");
  const [flat, setFlat] = useState("");
  const [upright, setUpright] = useState("");
  const [evidence, setEvidence] = useState("");
  const [excluded, setExcluded] = useState<string[]>([]);
  const [savedComparison, setSavedComparison] = useState<{ report: Comparison; selection: ComparisonSelection } | null>(null);
  const report = savedComparison?.report;
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [exportError, setExportError] = useState("");
  const [exportingPng, setExportingPng] = useState(false);
  const [metric, setMetric] = useState("flexural_strength_mpa");
  const comparable = runs.filter((run) => run.status === "succeeded" && run.source_origin === origin);
  const campaigns = [...new Set(comparable.map((run) => run.campaign_id).filter(Boolean))] as string[];
  const options = (orientation: "flat" | "upright") =>
    [...new Set(comparable.filter((run) => run.campaign_id === campaign && run.orientation === orientation)
      .map((run) => run.configuration_id).filter(Boolean))] as string[];
  const candidateRuns = comparable.filter((run) => run.campaign_id === campaign &&
    (run.orientation === "flat" && run.configuration_id === flat || run.orientation === "upright" && run.configuration_id === upright));
  const selected = candidateRuns.filter((run) => !excluded.includes(run.id));
  const activeGroups = report?.groups.filter((group) => group.metric === metric) ?? [];
  const differences = report?.setup_fields.filter((field) => new Set(activeGroups.map((group) => group[field])).size > 1) ?? [];
  const metrics = report ? [...new Set(report.groups.map((group) => group.metric))] : [];
  const currentContrast = report?.contrasts.filter((item) => item.metric === metric) ?? [];

  function resetResults() { setError(""); setExportError(""); setSavedComparison(null); }
  async function compare(event: FormEvent) {
    event.preventDefault();
    resetResults();
    setBusy(true);
    try {
      const declaration = { campaign_id: campaign, flat_configuration_id: flat, upright_configuration_id: upright, evidence_id: evidence.trim() };
      const selection = { ...declaration, source_origin: origin, included: selected, excluded: candidateRuns.filter((run) => excluded.includes(run.id)) };
      const response = await postJson<Comparison>("/api/flexure/compare", {
        run_ids: selection.included.map((run) => run.id), comparison: declaration,
      }, "Could not compare the selected bending runs.");
      if (response.groups.length && !response.groups.some((group) => group.metric === metric)) {
        setMetric(response.groups[0].metric);
      }
      setSavedComparison({ report: response, selection });
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Could not compare the selected bending runs.");
    } finally { setBusy(false); }
  }

  async function exportComparison(format: "html" | "svg" | "json" | "png") {
    if (!savedComparison) return;
    const { report, selection } = savedComparison;
    const files = makeComparisonExport(report, selection, metric);
    const stem = `${selection.campaign_id}-orientation-${metric}`.replace(/[^a-zA-Z0-9._-]+/g, "-").slice(0, 100);
    setExportError("");
    if (format === "png") {
      setExportingPng(true);
      try {
        const url = URL.createObjectURL(await makeComparisonPng(files.svg));
        const link = document.createElement("a");
        link.href = url;
        link.download = `${stem}.png`;
        link.click();
        setTimeout(() => URL.revokeObjectURL(url), 1000);
      } catch {
        setExportError("Could not export the PNG. The SVG is still available.");
      } finally {
        setExportingPng(false);
      }
      return;
    }
    const mime = { html: "text/html;charset=utf-8", svg: "image/svg+xml", json: "application/json" };
    download(`${stem}.${format}`, files[format], mime[format]);
  }

  return <details className="flex-section">
    <summary>Compare flat and upright configurations</summary>
    <p>Declare a pair from one campaign and choose one primary run per physical specimen. The reducer's campaign rules require matching test conditions before a contrast can be calculated.</p>
    <form onSubmit={compare} onChange={resetResults}>
      <fieldset disabled={busy} className="flex-field-grid">
        <label className="field"><span>Comparison data origin</span><select value={origin} onChange={(event) => {
          setOrigin(event.target.value as Origin); setCampaign(""); setFlat(""); setUpright(""); setExcluded([]);
        }}><option value="laboratory">Laboratory data</option><option value="synthetic">Synthetic test data</option></select></label>
        <label className="field"><span>Comparison campaign</span><select value={campaign} onChange={(event) => {
          setCampaign(event.target.value); setFlat(""); setUpright(""); setExcluded([]);
        }}><option value="">Select a campaign</option>{campaigns.map((id) => <option key={id}>{id}</option>)}</select></label>
        <label className="field"><span>Flat configuration</span><select value={flat} onChange={(event) => setFlat(event.target.value)}>
          <option value="">Select flat configuration</option>{options("flat").map((id) => <option key={id}>{id}</option>)}</select></label>
        <label className="field"><span>Upright configuration</span><select value={upright} onChange={(event) => setUpright(event.target.value)}>
          <option value="">Select upright configuration</option>{options("upright").map((id) => <option key={id}>{id}</option>)}</select></label>
        <label className="field"><span>Declared-pair evidence reference</span><input value={evidence} maxLength={256} onChange={(event) => setEvidence(event.target.value)} /></label>
      </fieldset>
      {candidateRuns.length > 0 && <fieldset className="flex-compare-checks" disabled={busy}>
        <legend>Primary specimen runs</legend>{candidateRuns.map((run) => <label key={run.id}>
          <input type="checkbox" checked={!excluded.includes(run.id)} onChange={(event) => setExcluded((current) =>
            event.target.checked ? current.filter((id) => id !== run.id) : [...current, run.id])} />
          {run.specimen_id} · {run.orientation} · {formatDate(run.created_at)}
        </label>)}
      </fieldset>}
      <button className="button button-primary" disabled={busy || !flat || !upright || flat === upright || !evidence.trim() ||
        !selected.some((run) => run.orientation === "flat") || !selected.some((run) => run.orientation === "upright")}>
        {busy ? "Comparing…" : "Compare declared pair"}
      </button>
    </form>
    {error && <p role="alert">{error}</p>}
    {report && <div className="flex-section">
      <p className="origin-label">{sourceLabel(origin)}</p>
      <label className="field"><span>Comparison metric</span><select value={metric} onChange={(event) => setMetric(event.target.value)}>
        {metrics.map((key) => <option key={key} value={key}>{metricLabels[key] ?? key}</option>)}
      </select></label>
      {(["peak_force_n", "peak_moment_n_mm", "peak_nominal_stress_mpa", "flexural_strength_mpa"].includes(metric)) &&
        <p>Unverified peak values are withheld from comparison. A declared validation is operator-attested: independently review the report and whether it applies to this test.</p>}
      <div className="flex-summary">
        {activeGroups.map((group, index) => <article className="flex-metric" key={group.configuration_id + index}>
          <h4>{group.configuration_id} · {group.orientation}</h4>
          <p>Mean {numberLabel(group.mean)} {group.unit} · SD {numberLabel(group.sample_sd)} {group.unit}</p>
          <p>{group.n_valid} valid for this metric · {group.n_specimens - group.n_valid} withheld · {candidateRuns.filter((item) => item.configuration_id === group.configuration_id && excluded.includes(item.id)).length} left out of this comparison</p>
          {differences.map((field) => <p key={field}>{field.replaceAll("_", " ")} · {String(group[field])}</p>)}
        </article>)}
      </div>
      {differences.length > 0 && <p>Different recorded conditions are listed with each group. Contrasts apply within matched conditions only.</p>}
      {report.unmatched_comparisons.length > 0 && <p role="status">The declared pair has different measurement conditions or is missing a matching group. The comparison has no eligible matched contrast.</p>}
      {currentContrast.map((item, index) => <p key={index}><strong>Upright minus flat</strong> {numberLabel(item.upright_minus_flat)} {item.unit}</p>)}
      {!currentContrast.length && !report.unmatched_comparisons.length && <p>No contrast is available for this metric. Review the specimen eligibility below.</p>}
      <div className="table-scroll flex-scroller" tabIndex={0} role="region" aria-label="Individual specimen comparison values">
        <table><thead><tr>{["Specimen", "Configuration", "Value", "Eligibility"].map((cell) => <th scope="col" key={cell}>{cell}</th>)}</tr></thead>
          <tbody>{report.specimen_metrics.filter((row) => row.metric === metric).map((row) => <tr key={row.processing_id}>
            <th scope="row">{row.specimen_id}</th><td>{row.configuration_id}</td>
            <td>{numberLabel(row.value)} {row.unit}</td><td>{row.eligible ? (row.peak_capture_status === "attested" ? "Available · validation attested" : "Available") : explainReason(row.exclusion_reason || row.reason)}</td>
          </tr>)}</tbody>
        </table>
      </div>
      <h4>Export orientation comparison</h4>
      <p>The standalone report includes the figure, matching conditions, specimen eligibility, and an evidence manifest. The figure follows the selected metric.</p>
      <div className="flex-actions">
        <button className="button button-secondary" onClick={() => exportComparison("html")}>Download comparison report (HTML)</button>
        <button className="button button-secondary" onClick={() => exportComparison("svg")}>Download comparison figure (SVG)</button>
        <button className="button button-secondary" disabled={exportingPng} onClick={() => exportComparison("png")}>Download comparison figure (PNG)</button>
        <button className="button button-secondary" onClick={() => exportComparison("json")}>Download comparison evidence (JSON)</button>
        {exportError && <p role="alert">{exportError}</p>}
      </div>
    </div>}
  </details>;
}

export default function FlexureLibrary({ attachedIds, open, detach, follow, replay, retry, busy, version,
  apiReady, trendRunnerDetail, hash, base64, download }: {
  attachedIds: string[]; open: (id: string) => void; detach: (id: string) => void;
  follow: (id: string) => void; replay: (id: string) => void; retry: (id: string) => void;
  busy: boolean; version: string; apiReady: boolean; trendRunnerDetail: string;
  hash: (buffer: ArrayBuffer) => Promise<string>; base64: (buffer: ArrayBuffer) => string;
  download: (name: string, body: string, mime: string) => void;
}) {
  const [search, setSearch] = useState("");
  const [offset, setOffset] = useState(0);
  const [manualId, setManualId] = useState("");
  const [refresh, setRefresh] = useState(0);
  const recent = useRuns(null, search, offset, version + refresh);
  const linked = useRuns(attachedIds, "", 0, version + refresh);
  const ids = linked.value?.runs.map((item) => item.id).join(",") ?? "";

  return <section className="panel flexure-library" aria-labelledby="flex-library-heading">
    <div className="flex-inline-heading"><h2 id="flex-library-heading">Saved bending runs</h2>
      <button className="button button-secondary" onClick={() => setRefresh(refresh + 1)}>Refresh runs</button>
    </div>
    <section className="flex-section" aria-labelledby="flex-study-attachments">
      <h3 id="flex-study-attachments">Attached to this study</h3>
      {attachedIds.length === 0 && <p>Open a run and attach it to the current study to organize it by specimen and configuration.</p>}
      {linked.error && <p role="alert">{linked.error}</p>}
      {linked.value && <>
        <RunsTable runs={linked.value.runs} open={open} onDetach={detach} busy={busy} />
        {linked.value.missing?.map((id) => <p key={id}>Run <code>{id}</code> is unavailable on this host. <button className="text-button" onClick={() => detach(id)}>Detach unavailable run</button></p>)}
        {linked.value.runs.length > 0 && <CampaignComparison key={ids} runs={linked.value.runs} download={download} />}
      </>}
    </section>
    <section className="flex-section" aria-labelledby="flex-recent">
      <h3 id="flex-recent">Run library</h3>
      <label className="field"><span>Search by specimen, orientation, origin or run ID</span><input type="search" value={search}
        onChange={(event) => { setSearch(event.target.value); setOffset(0); }} /></label>
      {recent.error && <p role="alert">{recent.error}</p>}
      {!recent.error && !recent.value && <p role="status">Loading saved runs…</p>}
      {recent.value && (recent.value.runs.length
        ? <RunsTable runs={recent.value.runs} open={open} busy={busy} /> : <p>No bending runs match this view.</p>)}
      {(offset > 0 || recent.value?.next_offset != null) && <div className="flex-actions">
        <button className="button button-secondary" disabled={offset === 0} onClick={() => setOffset(Math.max(0, offset - 40))}>Previous runs</button>
        <button className="button button-secondary" disabled={recent.value?.next_offset == null} onClick={() => setOffset(recent.value!.next_offset!)}>More runs</button>
      </div>}
      <details>
        <summary>Open a run by ID</summary>
        <form className="flex-actions" onSubmit={(event) => { event.preventDefault(); if (RUN_ID.test(manualId.trim())) open(manualId.trim()); }}>
          <label className="field"><span>Saved run ID</span><input value={manualId} onChange={(event) => setManualId(event.target.value)} /></label>
          <button className="button button-secondary" disabled={busy || !RUN_ID.test(manualId.trim())}>Open run</button>
        </form>
      </details>
    </section>
    <FlexureTrends
      runs={recent.value?.runs ?? []}
      pageLoading={!recent.value && !recent.error}
      busy={busy}
      apiReady={apiReady}
      runnerDetail={trendRunnerDetail}
      hash={hash}
      base64={base64}
      download={download}
    />
    <RunHistory operation="flexural" busy={busy} onOpen={open} onFollow={follow} onReplay={replay} onRetry={retry} refreshKey={version} />
  </section>;
}
