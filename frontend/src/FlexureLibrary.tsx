import { useEffect, useRef, useState, type FormEvent } from "react";
import { explainReason, formatDate, metricLabels, numberLabel, sourceLabel, RUN_ID, type FlexureRunSummary, type Origin } from "./lib/flexure";
import { fetchJson, postJson } from "./lib/runnerClient";
import RunHistory from "./RunHistory";
import FlexureComparisonFigure from "./FlexureComparisonFigure";
import { defaultComparisonMetric, duplicateSpecimenIds } from "./lib/flexureComparison";

import { asComparisonJson, asComparisonMarkdown, type Comparison, type ComparisonSelection, type ComparisonSnapshot } from "./lib/flexureComparisonReport";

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

function CampaignComparison({ runs }: { runs: FlexureRunSummary[] }) {
  const [campaign, setCampaign] = useState("");
  const [origin, setOrigin] = useState<Origin>("laboratory");
  const [flat, setFlat] = useState("");
  const [upright, setUpright] = useState("");
  const [evidence, setEvidence] = useState("");
  const [excluded, setExcluded] = useState<string[]>([]);
  const [snapshot, setSnapshot] = useState<ComparisonSnapshot | null>(null);
  const [copyStatus, setCopyStatus] = useState<"copied" | "manual" | "">("");
  const copyBox = useRef<HTMLTextAreaElement>(null);
  const report = snapshot?.report;
  useEffect(() => {
    if (copyStatus === "manual") { copyBox.current?.focus(); copyBox.current?.select(); }
  }, [copyStatus]);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [metric, setMetric] = useState("flexural_strength_mpa");
  const comparable = runs.filter((run) => run.status === "succeeded" && run.source_origin === origin);
  const campaigns = [...new Set(comparable.map((run) => run.campaign_id).filter(Boolean))] as string[];
  const options = (orientation: "flat" | "upright") =>
    [...new Set(comparable.filter((run) => run.campaign_id === campaign && run.orientation === orientation)
      .map((run) => run.configuration_id).filter(Boolean))] as string[];
  const compareHint = campaigns.length === 0
    ? `No successful ${origin} runs are attached to this study.`
    : !campaign
      ? "Choose a campaign to see its available flat and upright configurations."
      : options("flat").length === 0 || options("upright").length === 0
        ? "This campaign needs a successful flat run and a successful upright run before it can be compared."
        : "";
  const candidateRuns = comparable.filter((run) => run.campaign_id === campaign &&
    (run.orientation === "flat" && run.configuration_id === flat || run.orientation === "upright" && run.configuration_id === upright));
  const selected = candidateRuns.filter((run) => !excluded.includes(run.id));
  const duplicates = duplicateSpecimenIds(selected);
  const activeGroups = report?.groups.filter((group) => group.metric === metric) ?? [];
  const differences = report?.setup_fields.filter((field) => new Set(activeGroups.map((group) => group[field])).size > 1) ?? [];
  const metrics = report ? [...new Set(report.groups.map((group) => group.metric))] : [];
  const currentContrast = report?.contrasts.filter((item) => item.metric === metric) ?? [];

  function resetResults() { setError(""); setSnapshot(null); setCopyStatus(""); }
  async function compare(event: FormEvent) {
    event.preventDefault();
    resetResults();
    if (busy || duplicates.length || !flat || !upright || flat === upright || !evidence.trim()
      || !selected.some((run) => run.orientation === "flat") || !selected.some((run) => run.orientation === "upright")) return;
    const selection: ComparisonSelection = {
      origin, campaign, flat, upright, evidence: evidence.trim(),
      runs: selected.map(({ id, specimen_id, configuration_id }) => ({ id, specimen_id, configuration_id })),
      leftOut: candidateRuns.filter((run) => excluded.includes(run.id))
        .map(({ id, specimen_id, configuration_id }) => ({ id, specimen_id, configuration_id })),
    };
    setBusy(true);
    try {
      const result = await postJson<Comparison>("/api/flexure/compare", {
        run_ids: selection.runs.map((run) => run.id),
        comparison: { campaign_id: selection.campaign, flat_configuration_id: selection.flat, upright_configuration_id: selection.upright, evidence_id: selection.evidence },
      }, "Could not compare the selected bending runs.");
      setMetric(defaultComparisonMetric(result));
      setSnapshot({ selection, report: result });
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Could not compare the selected bending runs.");
    } finally { setBusy(false); }
  }

  function downloadComparison(format: "json" | "md") {
    if (!snapshot) return;
    const markdown = format === "md";
    const content = markdown ? asComparisonMarkdown(snapshot) : asComparisonJson(snapshot);
    const blob = new Blob([content], { type: markdown ? "text/markdown;charset=utf-8" : "application/json" });
    const href = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = href;
    link.download = "flexure-" + (snapshot.selection.campaign.replace(/[^a-zA-Z0-9._-]+/g, "-") || "campaign") + "-comparison." + format;
    link.click();
    window.setTimeout(() => URL.revokeObjectURL(href), 1000);
  }

  async function copyComparison() {
    if (!snapshot) return;
    try {
      if (!navigator.clipboard) throw new Error("Clipboard unavailable");
      await navigator.clipboard.writeText(asComparisonMarkdown(snapshot));
      setCopyStatus("copied");
    } catch { setCopyStatus("manual"); }
  }

  return <details className="flex-section">
    <summary>Compare flat and upright configurations</summary>
    <p>Declare a pair from one campaign and choose one primary run per physical specimen. The reducer's campaign rules require matching test conditions before a contrast can be calculated.</p>
    {compareHint && <p role="status">{compareHint}</p>}
    {duplicates.length > 0 && <p className="flex-notice" role="status">
      Choose one run for each specimen before comparing. Selected twice: {duplicates.join(", ")}.
    </p>}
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
        <label className="field"><span>Declared-pair evidence reference</span><input value={evidence} maxLength={256} onChange={(event) => setEvidence(event.target.value)} />
          <small>Link to the record that says these configurations form a comparable pair, such as a test plan or recipe record.</small></label>
      </fieldset>
      {candidateRuns.length > 0 && <fieldset className="flex-compare-checks" disabled={busy}>
        <legend>Primary specimen runs</legend>{candidateRuns.map((run) => <label key={run.id}>
          <input type="checkbox" checked={!excluded.includes(run.id)} onChange={(event) => setExcluded((current) =>
            event.target.checked ? current.filter((id) => id !== run.id) : [...current, run.id])} />
          {run.specimen_id} · {run.orientation} · {formatDate(run.created_at)}
        </label>)}
      </fieldset>}
      <button className="button button-primary" disabled={busy || duplicates.length > 0 || !flat || !upright || flat === upright || !evidence.trim() ||
        !selected.some((run) => run.orientation === "flat") || !selected.some((run) => run.orientation === "upright")}>
        {busy ? "Comparing…" : "Compare declared pair"}
      </button>
    </form>
    {error && <p role="alert">{error}</p>}
    {snapshot && report && <div className="flex-section">
      <div className="flex-inline-heading">
        <p className="origin-label">{sourceLabel(snapshot.selection.origin)}</p>
        <div className="flex-actions">
          <button className="button button-secondary" onClick={() => downloadComparison("md")}>Download comparison report</button>
          <button className="button button-secondary" onClick={() => void copyComparison()}>Copy report Markdown</button>
          <button className="button button-secondary" onClick={() => downloadComparison("json")}>Download comparison JSON</button>
        </div>
      </div>
      {copyStatus === "copied" && <p role="status">Comparison Markdown copied.</p>}
      {copyStatus === "manual" && <label className="field">
        <span>Copy the selected report Markdown manually</span>
        <textarea readOnly rows={6} ref={copyBox} value={asComparisonMarkdown(snapshot)} />
      </label>}
      <label className="field"><span>Comparison metric</span><select value={metric} onChange={(event) => setMetric(event.target.value)}>
        {metrics.map((key) => <option key={key} value={key}>{metricLabels[key] ?? key}</option>)}
      </select></label>
      <div className="flex-summary">
        {activeGroups.map((group, index) => <article className="flex-metric" key={group.configuration_id + index}>
          <h4>{group.configuration_id} · {group.orientation}</h4>
          <p>Mean {numberLabel(group.mean)} {group.unit} · SD {numberLabel(group.sample_sd)} {group.unit}</p>
          <p>{group.n_valid} valid for this metric · {group.n_specimens - group.n_valid} withheld · {snapshot.selection.leftOut.filter((item) => item.configuration_id === group.configuration_id).length} left out of this comparison</p>
          {differences.map((field) => <p key={field}>{field.replaceAll("_", " ")} · {String(group[field])}</p>)}
        </article>)}
      </div>
      {differences.length > 0 && <p>Different recorded conditions are listed with each group. Contrasts apply within matched conditions only.</p>}
      {report.unmatched_comparisons.length > 0 && <p role="status">The declared pair has different measurement conditions, different reducer versions, or is missing a matching group. There is no eligible matched contrast.</p>}
      {currentContrast.map((item, index) => <p key={index}><strong>Upright minus flat</strong> {numberLabel(item.upright_minus_flat)} {item.unit}</p>)}
      {!currentContrast.length && !report.unmatched_comparisons.length && <p>No contrast is available for this metric. Review the specimen eligibility below.</p>}
      <FlexureComparisonFigure key={metric} snapshot={snapshot} metric={metric} />
      <div className="table-scroll flex-scroller" tabIndex={0} role="region" aria-label="Individual specimen comparison values">
        <table><thead><tr>{["Specimen", "Configuration", "Value", "Eligibility"].map((cell) => <th scope="col" key={cell}>{cell}</th>)}</tr></thead>
          <tbody>{report.specimen_metrics.filter((row) => row.metric === metric).map((row) => <tr key={row.processing_id}>
            <th scope="row">{row.specimen_id}</th><td>{row.configuration_id}</td>
            <td>{numberLabel(row.value)} {row.unit}</td><td>{row.eligible ? "Available" : explainReason(row.exclusion_reason || row.reason)}</td>
          </tr>)}</tbody>
        </table>
      </div>
    </div>}
  </details>;
}

export default function FlexureLibrary({ attachedIds, open, detach, follow, replay, retry, busy, version }: {
  attachedIds: string[]; open: (id: string) => void; detach: (id: string) => void;
  follow: (id: string) => void; replay: (id: string) => void; retry: (id: string) => void; busy: boolean; version: string;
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
        {linked.value.runs.length > 0 && <CampaignComparison key={ids} runs={linked.value.runs} />}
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
    <RunHistory operation="flexural" busy={busy} onOpen={open} onFollow={follow} onReplay={replay} onRetry={retry} refreshKey={version} />
  </section>;
}
