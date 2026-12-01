import { lazy, Suspense, useState, type FormEvent } from "react";
import type { EChartsOption } from "echarts";

const Chart = lazy(() => import("./ResultsChart"));
const MAX_SOURCE_BYTES = 24 * 1024 ** 2;
const RUN_ID = /^[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}$/;
const SHA256 = /^[0-9a-f]{64}$/;

const labels: Record<string, string> = {
  peak_force_n: "Observed peak force",
  peak_moment_n_mm: "Observed peak moment",
  peak_nominal_stress_mpa: "Observed peak nominal stress",
  break_force_n: "Force at documented break",
  break_moment_n_mm: "Moment at documented break",
  break_stress_mpa: "Nominal stress at break",
  conventional_force_n: "Force at conventional deflection",
  conventional_moment_n_mm: "Moment at conventional deflection",
  conventional_stress_mpa: "Nominal stress at conventional deflection",
  flexural_strength_mpa: "Qualified flexural strength (nominal)",
  slope_n_per_mm: "Chord stiffness",
  rigidity_n_mm2: "Apparent bending rigidity",
  modulus_mpa: "Apparent flexural modulus",
};

interface Point {
  row: number;
  time_s: number | null;
  force_n: number | null;
  deflection_mm: number | null;
}
interface Metric {
  value: number | null;
  unit: string;
  reason: string | null;
  rows: number[];
}
interface FlexureResult {
  schema_version: 1;
  operation: "flexural";
  processing_id: string;
  raw_sha256: string;
  metadata: { specimen_id: string; source_origin: string; protocol_id: string; protocol_version: string };
  metrics: Record<string, Metric>;
  trace: Point[];
  quality_flags: string[];
}

interface RunEnvelope {
  run?: { id?: unknown };
  result?: Record<string, unknown>;
  error?: unknown;
}

function validateRun(payload: RunEnvelope): { id: string; result: FlexureResult } {
  const id = payload.run?.id;
  const result = payload.result;
  if (typeof id !== "string" || !RUN_ID.test(id) || !result ||
      result.operation !== "flexural" || result.schema_version !== 1 ||
      typeof result.raw_sha256 !== "string" || !SHA256.test(result.raw_sha256) ||
      typeof result.processing_id !== "string" || !SHA256.test(result.processing_id) ||
      !result.metadata || !result.metrics || !Array.isArray(result.trace) ||
      !Array.isArray(result.quality_flags)) {
    throw new Error("The run is missing a valid flexural result.");
  }
  return { id, result: result as unknown as FlexureResult };
}

export function plotOption(result: FlexureResult): EChartsOption {
  const hasDeflection = result.trace.some((point) => point.deflection_mm !== null);
  const stride = Math.max(1, Math.ceil(result.trace.length / 4000));
  const evidence = new Set(Object.values(result.metrics).flatMap((metric) => metric.rows));
  const coordinate = (point: Point) => hasDeflection ? point.deflection_mm : point.time_s;
  const isGap = (point: Point) => coordinate(point) === null || point.force_n === null;
  const rows = result.trace.filter((point, index) =>
    index % stride === 0 || evidence.has(point.row) || index === result.trace.length - 1 ||
    (isGap(point) && !isGap(result.trace[index - 1])));
  return {
    tooltip: { trigger: "axis" },
    grid: { left: 65, right: 20, top: 18, bottom: 52 },
    xAxis: { type: "value", name: hasDeflection ? "Deflection (mm)" : "Time (s)", nameLocation: "middle", nameGap: 32 },
    yAxis: { type: "value", name: "Force (N)", nameLocation: "middle", nameGap: 48 },
    series: [{
      type: "line", showSymbol: false, connectNulls: false,
      data: rows.map((point) => [coordinate(point), point.force_n]),
    }],
  };
}

interface Props {
  apiReady: boolean;
  submit: (request: object, fallback: string) => Promise<RunEnvelope>;
  hash: (buffer: ArrayBuffer) => Promise<string>;
  base64: (buffer: ArrayBuffer) => string;
  download: (name: string, body: string, mime: string) => void;
}

export default function FlexurePage({ apiReady, submit, hash, base64, download }: Props) {
  const [source, setSource] = useState<File>();
  const [parameters, setParameters] = useState<File>();
  const [savedId, setSavedId] = useState("");
  const [run, setRun] = useState<ReturnType<typeof validateRun>>();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function perform(action: () => Promise<RunEnvelope>) {
    setBusy(true);
    setError("");
    setRun(undefined);
    try {
      setRun(validateRun(await action()));
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Could not load the flexure result.");
    } finally {
      setBusy(false);
    }
  }

  async function runAnalysis(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!source || !parameters || busy) return;
    await perform(async () => {
      if (source.size > MAX_SOURCE_BYTES) throw new Error("Native CSV exceeds 24 MiB.");
      if (parameters.size > 128 * 1024) throw new Error("Run metadata exceeds 128 KiB.");
      const settings: unknown = JSON.parse(await parameters.text());
      if (!settings || typeof settings !== "object" || !("test_type" in settings) ||
          settings.test_type !== "flexural") {
        throw new Error("The metadata must declare a flexural test.");
      }
      const bytes = await source.arrayBuffer();
      return submit({
        operation: "flexural",
        input_file: {
          filename: source.name, media_type: "text/csv",
          sha256: await hash(bytes), content_base64: base64(bytes),
        },
        parameters: settings,
      }, "Flexural reduction failed. Check the metadata and declared source rows.");
    });
  }

  async function openRun(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const id = savedId.trim();
    if (!RUN_ID.test(id)) {
      setError("Enter a valid flexural run ID.");
      return;
    }
    await perform(async () => {
      const response = await fetch("/api/runs/" + id);
      const result = await response.json() as RunEnvelope;
      if (!response.ok) throw new Error(typeof result.error === "string" ? result.error : "Run unavailable.");
      return result;
    });
  }

  const result = run?.result;
  return <>
    <section className="panel flexure-panel">
      <h2>Analyze a three-point bending test</h2>
      <p>Use the original machine export and the matching flexure metadata JSON. Column mapping and units are read from the JSON.</p>
      <form onSubmit={runAnalysis}>
        <label className="field"><span>Native CSV</span>
          <input type="file" accept=".csv,.tsv,.txt" required disabled={busy}
            onChange={(event) => setSource(event.target.files?.[0])} />
        </label>
        <label className="field"><span>Flexure metadata JSON</span>
          <input type="file" accept=".json,application/json" required disabled={busy}
            onChange={(event) => setParameters(event.target.files?.[0])} />
        </label>
        <button className="button button-primary" disabled={!apiReady || busy || !source || !parameters}>
          Analyze flexure
        </button>
      </form>
      <form onSubmit={openRun}>
        <label className="field"><span>Saved run ID</span>
          <input value={savedId} onChange={(event) => setSavedId(event.target.value)} disabled={busy} />
        </label>
        <button className="button button-secondary" disabled={!apiReady || busy || !savedId.trim()}>Open run</button>
      </form>
      {busy && <p role="status">Processing flexure run</p>}
      {error && <p role="alert">{error}</p>}
    </section>
    {result && <section className="panel flexure-panel">
      <h2>Flexure results for {result.metadata.specimen_id}</h2>
      <p>{result.metadata.source_origin} · {result.metadata.protocol_id} v{result.metadata.protocol_version}
        {" · "}{result.trace.length.toLocaleString()} samples</p>
      <p>Run ID <code>{run.id}</code></p>
      <p>Processing ID <code>{result.processing_id}</code></p>
      <div>
        <a className="button button-secondary" href={"/api/artifacts/" + result.raw_sha256} download="source.csv">Download native CSV</a>
        <button className="button button-secondary" onClick={() => download("flexure-parameters.json", JSON.stringify(result.metadata, null, 2), "application/json")}>
          Download canonical metadata
        </button>
        <button className="button button-secondary" onClick={() => download("flexure-result.json", JSON.stringify(result, null, 2), "application/json")}>
          Download result and full trace
        </button>
      </div>
      {result.quality_flags.length > 0 && <ul>{result.quality_flags.map((item) => <li key={item}>{item.replaceAll("_", " ")}</li>)}</ul>}
      <Suspense fallback={<p>Loading force trace</p>}>
        <Chart option={plotOption(result)} label="Normalized flexural force trace. The result download contains all original row references." />
      </Suspense>
      <div className="measurement-table">
        <table>
          <thead><tr><th scope="col">Metric</th><th scope="col">Value</th><th scope="col">Source rows</th><th scope="col">Status</th></tr></thead>
          <tbody>{Object.entries(result.metrics).map(([key, metric]) => <tr key={key}>
            <th scope="row">{labels[key] ?? key}</th>
            <td>{metric.value === null ? "Unavailable" : metric.value.toLocaleString(undefined, { maximumSignificantDigits: 6 }) + " " + metric.unit}</td>
            <td>{metric.rows.join(", ") || "—"}</td>
            <td>{metric.reason?.replaceAll("_", " ") ?? "Available"}</td>
          </tr>)}</tbody>
        </table>
      </div>
    </section>}
  </>;
}
