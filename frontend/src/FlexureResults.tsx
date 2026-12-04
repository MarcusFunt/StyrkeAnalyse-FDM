import { Component, lazy, Suspense, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import type { EChartsType } from "echarts";
import { EvidenceReview, GeometryReview } from "./FlexureSetup";
import {
  csvCell, displacementNames, explainReason, formatDate, isRecord, numberLabel, sourceLabel, sourceTone,
  type FlexureMetric, type FlexureRun,
} from "./lib/flexure";
import { buildFlexurePlot, windowLabel, type FlexurePlotAxis } from "./lib/flexurePlot";
import { buildFlexureRunReport, flexureMetricLabel } from "./lib/flexureReport";

const Chart = lazy(() => import("./ResultsChart"));
const TRACE_PAGE = 30;
type Download = (name: string, body: string, type: string) => void;

const endpointGroups = [
  { title: "Observed peak", keys: ["peak_force_n", "peak_moment_n_mm", "peak_nominal_stress_mpa"] },
  { title: "Documented break", keys: ["break_force_n", "break_moment_n_mm", "break_stress_mpa"] },
  { title: "Conventional deflection", keys: ["conventional_force_n", "conventional_moment_n_mm", "conventional_stress_mpa"] },
  { title: "Strength and chord", keys: ["flexural_strength_mpa", "slope_n_per_mm", "rigidity_n_mm2", "modulus_mpa"] },
  { title: "Work over the loading window", keys: ["loading_net_work_j"] },
];

function metricMethod(key: string) {
  if (key === "loading_net_work_j") return "Signed trapezoidal sum of force × change in deflection, in acquisition order. It includes reversals and is not fracture energy.";
  if (key === "slope_n_per_mm") return "Chord stiffness = change in force ÷ change in deflection.";
  if (key === "modulus_mpa") return "Apparent flexural modulus = chord stiffness × span³ ÷ (4 × width × depth³).";
  if (key === "rigidity_n_mm2") return "Apparent bending rigidity = chord stiffness × span³ ÷ 48.";
  if (key.includes("moment")) return "Midspan moment = force × support span ÷ 4.";
  if (key.includes("stress") || key === "flexural_strength_mpa") {
    return "Nominal stress = 3 × force × support span ÷ (2 × width × depth²).";
  }
  if (key === "conventional_force_n") return "Force is interpolated at 1.5 times the measured specimen depth when the crossing is supported.";
  if (key === "break_force_n") return "Force comes from the source row declared in the documented break.";
  return "Force comes from the maximum usable sample inside the declared loading window.";
}

class PlotErrorBoundary extends Component<{ children: ReactNode }, { failed: boolean }> {
  state = { failed: false };
  static getDerivedStateFromError() { return { failed: true }; }
  render() {
    return this.state.failed
      ? <p role="alert">The chart could not render. Inspect the trace table or download the data. Reload the run to try the chart again.</p>
      : this.props.children;
  }
}

function metricValue(metric: FlexureMetric) {
  return metric.value === null ? "Unavailable" : numberLabel(metric.value) + " " + metric.unit;
}

function provenanceCopy(text: string, notify: (message: string) => void) {
  if (!navigator.clipboard) { notify("Select and copy the value shown here."); return; }
  void navigator.clipboard.writeText(text).then(
    () => notify("Copied to clipboard."),
    () => notify("Select and copy the value shown here."),
  );
}

export default function FlexureResults({ run, previous, attached, attach, download, visible }: {
  run: FlexureRun; previous: boolean; attached: boolean; attach: () => void; download: Download; visible: boolean;
}) {
  const { result } = run;
  const { metadata } = result;
  const isSynthetic = metadata.source_origin === "synthetic";
  const isPublished = metadata.source_origin === "published";
  const publishedSource = isRecord(metadata.published_source) ? metadata.published_source : {};
  const datasetUri = typeof publishedSource.dataset_uri === "string" ? publishedSource.dataset_uri : "";
  const [fullTrace, setFullTrace] = useState(false);
  const [axis, setAxis] = useState<FlexurePlotAxis | undefined>();
  const [tracePage, setTracePage] = useState(0);
  const [focusRow, setFocusRow] = useState("");
  const [inspectMessage, setInspectMessage] = useState("");
  const [copyMessage, setCopyMessage] = useState("");
  const [plotReady, setPlotReady] = useState(false);
  const traceDetails = useRef<HTMLDetailsElement>(null);
  const chartRef = useRef<EChartsType | null>(null);
  const plot = useMemo(() => buildFlexurePlot(result, fullTrace, axis), [result, fullTrace, axis]);
  const pageCount = Math.max(1, Math.ceil(plot.points.length / TRACE_PAGE));
  const marksByRow = useMemo(() => {
    const groups = new Map<number, string[]>();
    for (const mark of plot.marks) groups.set(mark.row, [...(groups.get(mark.row) ?? []), mark.label]);
    return groups;
  }, [plot.marks]);
  const fileStem = metadata.specimen_id.replace(/[^a-zA-Z0-9._-]+/g, "-") || "flexure";
  const nativeArtifact = "/api/artifacts/" + result.raw_sha256;
  const mainMetrics = ["peak_force_n", isPublished ? "peak_nominal_stress_mpa" : "flexural_strength_mpa", "modulus_mpa"];
  const resultMetricLabel = (key: string) => flexureMetricLabel(key, metadata.source_origin);
  const samplingNote = result.quality_flags.includes("peak_capture_unverified");
  const qualifiers = metadata.machine.sampling_evidence_id ? "Sampling reference supplied." : "Sampling reference missing.";

  useEffect(() => {
    if (!visible) setPlotReady(false);
  }, [visible]);

  function chooseView(full: boolean) {
    setFullTrace(full);
    setTracePage(0);
    setInspectMessage("");
  }

  function inspectRow(row: number) {
    const index = plot.points.findIndex((point) => point.row === row);
    if (index < 0) {
      setInspectMessage("This source row is outside the current view or absent. Choose Full trace to inspect outside rows.");
      return;
    }
    if (traceDetails.current) traceDetails.current.open = true;
    setTracePage(Math.floor(index / TRACE_PAGE));
    setInspectMessage("Showing source row " + row + ".");
    requestAnimationFrame(() => document.getElementById("flex-trace-row-" + row)?.focus());
  }

  function downloadReducedCsv() {
    const rows = [
      ["source_row", "time_s", "force_n", "deflection_mm", "window_membership", "data_origin", "excluded_reason"],
      ...result.trace.map((point) => [
        point.row, point.time_s, point.force_n, point.deflection_mm,
        windowLabel(result, point.row), metadata.source_origin,
        result.exclusion_reason && /^[=+@\-\t\r]/.test(result.exclusion_reason) ? "'" + result.exclusion_reason : result.exclusion_reason,
      ]),
    ];
    download(fileStem + "-reduced-trace.csv", rows.map((row) => row.map(csvCell).join(",")).join("\n") + "\n", "text/csv");
  }

  function exportFigure() {
    try {
      const url = chartRef.current?.getDataURL({ type: "png", pixelRatio: 2, backgroundColor: "#fff" });
      if (!url) throw new Error();
      const link = document.createElement("a");
      link.href = url;
      link.download = fileStem + (fullTrace ? "-full-trace" : "-loading-window") + (plot.axis === "time_s" ? "-force-time.png" : "-force-deflection.png");
      link.click();
    } catch {
      setCopyMessage("Figure export failed. Try resetting the chart or export the normalized trace CSV.");
    }
  }

  async function exportReportFigure() {
    // Capture the sealed run and currently selected axis/window, not pan/zoom state.
    try {
      const { buildFlexureFigure } = await import("./lib/flexureFigure");
      const suffix = (fullTrace ? "-full-trace" : "-loading-window") + (plot.axis === "time_s" ? "-force-time" : "-force-deflection");
      download(fileStem + suffix + ".svg", buildFlexureFigure(run, plot, fullTrace), "image/svg+xml");
      setCopyMessage("Report figure downloaded.");
    } catch {
      setCopyMessage("Report figure export failed. Try the PNG or download the normalized trace CSV.");
    }
  }

  const provenance = [
    ["Run ID", run.id], ["Job ID", run.jobId],
    ["Processing ID", result.processing_id], ["Raw data SHA-256", result.raw_sha256],
    ["Reducer version", result.reducer_version], ["Source revision", run.gitCommit], ["Stage image", run.imageDigest],
  ];

  return <section className="panel flexure-result" aria-labelledby="flexure-result-title">
    <header className="flex-result-header">
      <div>
        <p className={"origin-label " + sourceTone(metadata.source_origin)}>{sourceLabel(metadata.source_origin)}</p>
        <h2 id="flexure-result-title" tabIndex={-1}>Flexure results for {metadata.specimen_id}</h2>
        <p>{metadata.configuration_id} · {metadata.orientation} · {metadata.protocol_id} v{metadata.protocol_version}</p>
        <p>{run.sourceName || "Source filename unavailable"} · {formatDate(run.createdAt)}</p>
      </div>
      <div className="flex-actions">
        <button className="button button-secondary" onClick={attach} disabled={attached}>{attached ? "Attached to this study" : "Attach run to study"}</button>
        <button className="button button-secondary" onClick={() => provenanceCopy(window.location.origin + window.location.pathname + "#/flexure/run/" + run.id, setCopyMessage)}>Copy run link</button>
      </div>
    </header>
    {previous && <div className="flex-notice" role="status"><strong>Previous run</strong><p>The draft has changed. These values still belong to {run.sourceName || "the original source data file"} and its sealed metadata.</p></div>}
    {isSynthetic && <p className="flex-notice">Synthetic example for software verification. A computed strength here exercises the reducer rule. It has no laboratory qualification.</p>}
    {isPublished && <div className="flex-notice" role="note">
      <strong>Published reference data</strong>
      <p>These external measurements can exercise file mapping and reduction. They are not project laboratory data or validation of the project's material or machine.</p>
      <p>{typeof publishedSource.citation === "string" ? publishedSource.citation : "Citation unavailable"} · {typeof publishedSource.record_id === "string" ? publishedSource.record_id : "Source record unavailable"}</p>
      <p>Dataset license status: {typeof publishedSource.license_status === "string" ? publishedSource.license_status : "unrecorded"}.
        {datasetUri && <> <a href={datasetUri} target="_blank" rel="noreferrer">Open dataset record</a>.</>}</p>
      {result.quality_flags.some((flag) => flag.startsWith("published_")) &&
        <ul>{result.quality_flags.filter((flag) => flag.startsWith("published_")).map((flag) => <li key={flag}>{explainReason(flag)}</li>)}</ul>}
    </div>}
    {result.exclusion_reason && <p className="flex-notice"><strong>Run excluded.</strong> {explainReason(result.exclusion_reason)}</p>}

    <div className="flex-summary">
      {mainMetrics.flatMap((key) => {
        const metric = result.metrics[key];
        if (!metric) return [];
        return [<article key={key} className="flex-metric">
          <h3>{resultMetricLabel(key)}</h3>
          <strong>{metricValue(metric)}</strong>
          <span>{sourceLabel(metadata.source_origin)}</span>
          <small>{key === "flexural_strength_mpa" && isSynthetic && metric.value !== null ? "Reducer rule outcome for the synthetic fixture." :
            metric.reason ? explainReason(metric.reason) : "Source rows " + metric.rows.join(", ")}</small>
          {key === "flexural_strength_mpa" && !isSynthetic && <small>{qualifiers}</small>}
        </article>];
      })}
    </div>
    {samplingNote && <p>{explainReason("peak_capture_unverified")}</p>}

    <section className="flex-section" aria-labelledby="flexure-trace-title">
      <div className="flex-inline-heading"><h3 id="flexure-trace-title">Force trace</h3>
        <div className="flex-actions" aria-label="Trace window">
          <button className="button button-secondary" aria-pressed={!fullTrace} onClick={() => chooseView(false)}>Loading window</button>
          <button className="button button-secondary" aria-pressed={fullTrace} onClick={() => chooseView(true)}>Full trace</button>
          <button className="button button-secondary" disabled={!plotReady} onClick={() => chartRef.current?.dispatchAction({ type: "dataZoom", start: 0, end: 100 })}>Reset zoom</button>
        </div>
      </div>
      {plot.hasDeflection && <div className="flex-actions flex-plot-axis" role="group" aria-label="Force trace horizontal axis">
        <button className="button button-secondary" aria-pressed={plot.axis === "deflection_mm"} onClick={() => setAxis("deflection_mm")}>Force vs deflection</button>
        <button className="button button-secondary" aria-pressed={plot.axis === "time_s"} onClick={() => setAxis("time_s")}>Force vs time</button>
      </div>}
      <p>{displacementNames[metadata.machine.displacement_method]} · {metadata.machine.displacement_reference}.
        {result.zero ? " Contact row " + result.zero.contact_row + " · displacement origin row " + result.zero.origin_row
          + " · " + (result.zero.tare_row === null ? "no electronic tare row." : "force tare row " + result.zero.tare_row + ".") : ""}
        {!plot.hasDeflection ? " The horizontal axis uses time because the loading window has no usable deflection." : ""}
      </p>
      <p>Loading source rows {metadata.window.loading_start_row}–{metadata.window.loading_end_row}. {fullTrace && "Dashed points are outside the declared window. "}
        The plot displays {numberLabel(plot.displayedCount)} of {numberLabel(plot.points.length)} rows in this view.
        {plot.displayedCount < plot.points.length && " Display sampling retains evidence rows, local force extremes and gaps."}
        {" Missing measurements leave gaps. Export the normalized CSV for all rows."}
      </p>
      {plot.marks.length > 0 && <div className="flex-evidence-links" aria-label="Metric evidence in trace">{plot.marks.map((mark) =>
        <button className="text-button" key={mark.label + mark.row} onClick={() => inspectRow(mark.row)}>
          <i style={{ backgroundColor: mark.color }} aria-hidden="true" />{mark.label} · row {mark.row}
        </button>)}</div>}
      {plot.hasPlottablePoints && visible ? <PlotErrorBoundary><Suspense fallback={<p role="status">Loading force trace…</p>}>
        <Chart option={plot.option} label={(plot.axis === "time_s" ? "Force versus time. " : "Force versus deflection. ") +
          (fullTrace ? "Full trace including outside loading rows." : "Declared loading window only.") + " Use the trace table to inspect individual rows."}
          onReady={(chart) => { chartRef.current = chart; setPlotReady(true); }} />
      </Suspense></PlotErrorBoundary> : visible && <p>No plottable force samples are available for this view. Inspect the row table.</p>}
      <p role="status">{inspectMessage}</p>
      <details ref={traceDetails}>
        <summary>Inspect trace rows</summary>
        <form className="flex-actions flex-trace-jump" onSubmit={(event) => {
          event.preventDefault();
          if (/^\d+$/.test(focusRow)) inspectRow(Number(focusRow));
        }}>
          <label className="field"><span>Source row</span><input inputMode="numeric" value={focusRow} onChange={(event) => setFocusRow(event.target.value)} /></label>
          <button className="button button-secondary" disabled={!/^\d+$/.test(focusRow)}>Go to row</button>
        </form>
        <div className="table-scroll flex-scroller" role="region" aria-label="Normalized trace rows, scroll to see all columns" tabIndex={0}>
          <table>
            <thead><tr>{["Source row", "Time (s)", "Force (N)", "Deflection (mm)", "Window and evidence"].map((item) => <th scope="col" key={item}>{item}</th>)}</tr></thead>
            <tbody>{plot.points.slice(tracePage * TRACE_PAGE, (tracePage + 1) * TRACE_PAGE).map((point) => <tr key={point.row} id={"flex-trace-row-" + point.row} tabIndex={-1}>
              <th scope="row">{point.row}</th><td>{numberLabel(point.time_s)}</td><td>{numberLabel(point.force_n)}</td><td>{numberLabel(point.deflection_mm)}</td>
              <td>{[windowLabel(result, point.row), ...(marksByRow.get(point.row) ?? [])].join(" · ")}</td>
            </tr>)}</tbody>
          </table>
        </div>
        <div className="flex-actions flex-pagination">
          <button className="button button-secondary" disabled={tracePage === 0} onClick={() => setTracePage(tracePage - 1)}>Previous rows</button>
          <span aria-live="polite">Page {tracePage + 1} of {pageCount}</span>
          <button className="button button-secondary" disabled={tracePage + 1 >= pageCount} onClick={() => setTracePage(tracePage + 1)}>Next rows</button>
        </div>
      </details>
    </section>

    <section className="flex-section" aria-labelledby="flex-metric-details">
      <h3 id="flex-metric-details">Endpoint and calculation details</h3>
      <div className="flex-endpoints">
        {endpointGroups.map((group) => {
          const metrics = group.keys.flatMap((key) => result.metrics[key] ? [[key, result.metrics[key]] as const] : []);
          if (!metrics.length) return null;
          const available = metrics.filter(([, metric]) => metric.value !== null).length;
          return <details key={group.title}>
            <summary>{group.title} <small>{available} of {metrics.length} available</small></summary>
            {group.title === "Conventional deflection" && result.conventional_target_mm != null && <p>Target deflection {numberLabel(result.conventional_target_mm)} mm.</p>}
            <div className="flex-metric-rows">{metrics.map(([key, metric]) => <details key={key}>
              <summary>{resultMetricLabel(key)} <strong>{metricValue(metric)}</strong></summary>
              <p>{metricMethod(key)} {explainReason(metric.reason)}</p>
              <p>Span {numberLabel(metadata.span_mm)} mm · Width {numberLabel(metadata.width_mm)} mm · Depth {numberLabel(metadata.depth_mm)} mm.</p>
              {key === "modulus_mpa" && result.chord_targets_mm && <p>Chord deflections {result.chord_targets_mm.map(numberLabel).join(" and ")} mm.</p>}
              <div className="flex-actions">{metric.rows.map((row) => <button key={row} className="text-button" onClick={() => inspectRow(row)}>Inspect source row {row}</button>)}</div>
            </details>)}</div>
          </details>;
        })}
      </div>
    </section>

    <details className="flex-section">
      <summary>Run inputs, evidence and provenance</summary>
      <p>Campaign {metadata.campaign_id} · Print batch {metadata.print_run_id} · Native test {metadata.raw_run_id}</p>
      <p>Raw data file: {run.sourceName ?? "Filename not recorded"}</p>
      <p>Metadata source filename: {run.metadataName ?? "Not recorded"} · sealed parameters are canonicalized.</p>
      <GeometryReview draft={metadata} />
      <EvidenceReview draft={metadata} />
      {result.quality_flags.length > 0 && <ul>{result.quality_flags.map((flag) => <li key={flag}>{explainReason(flag)} <code>{flag}</code></li>)}</ul>}
      <dl className="flex-provenance">{provenance.map(([label, value]) => <div key={label}>
        <dt>{label}</dt><dd>{value ? <><code>{value}</code> <button className="text-button" onClick={() => provenanceCopy(value, setCopyMessage)}>Copy {label}</button></> : "Not recorded in this view"}</dd>
      </div>)}</dl>
    </details>

    <section className="flex-section" aria-labelledby="flexure-export-heading">
      <h3 id="flexure-export-heading">Export run evidence</h3>
      <p>The original data file is preserved byte for byte. Metadata and results are the canonical records. The report SVG uses the selected axis and window at full extent, regardless of chart zoom. The PNG captures the on-screen view.</p>
      <div className="flex-actions">
        <a className="button button-secondary" href={nativeArtifact} download={run.sourceName || fileStem + "-source-data.txt"}>Download original data file</a>
        <button className="button button-secondary" onClick={() => download(fileStem + "-metadata.json", JSON.stringify(metadata, null, 2), "application/json")}>Download canonical metadata</button>
        <button className="button button-secondary" onClick={() => download(fileStem + "-result.json", JSON.stringify(result, null, 2), "application/json")}>Download result and full trace</button>
        <button className="button button-secondary" onClick={downloadReducedCsv}>Download normalized CSV</button>
        <button className="button button-secondary" onClick={() => download(fileStem + "-report.md", buildFlexureRunReport(run), "text/markdown")}>Download report summary</button>
        <button className="button button-secondary" disabled={!plot.hasPlottablePoints} onClick={() => void exportReportFigure()}>Download report figure (SVG)</button>
        <button className="button button-secondary" disabled={!plotReady || !plot.hasPlottablePoints} onClick={exportFigure}>Export chart PNG</button>
      </div>
      <p role="status">{copyMessage}</p>
    </section>
  </section>;
}
