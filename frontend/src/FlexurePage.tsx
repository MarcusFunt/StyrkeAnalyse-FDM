import { useEffect, useRef, useState, type FormEvent } from "react";
import FlexureLibrary from "./FlexureLibrary";
import FlexureDevicePanel from "./FlexureDevicePanel";
import { rigHref, type RigPage } from "./loadRigPages";
import { applyRigMetadata, inspectRigCapture, isRigFieldLocked, newRigMetadata, RIG_CAPTURE_MEDIA_TYPE,
  type RigImport } from "./rigCaptureImport";
import FlexureResults from "./FlexureResults";
import FlexureSetup, { canonicalizeDraft, EvidenceReview, fieldId, GeometryReview } from "./FlexureSetup";
import {
  decodeRun, editDraft, explainReason, MAX_METADATA_BYTES, MAX_SOURCE_BYTES, newMetadata, numberLabel,
  parseMetadata, sourceLabel, sourceTone, syntheticExample, type Draft, type FlexureRun, type Preflight,
} from "./lib/flexure";
import { AttemptCancelled, fetchJson, postJson, RequestError, submitRunAndWait, waitForRun, type FieldIssue, type RunnerJobEnvelope, type RunJob } from "./lib/runnerClient";

type Submission = {
  operation: "flexural";
  input_file: { filename: string; media_type: "text/csv"; sha256: string; content_base64: string };
  parameters: Draft;
  rig_capture?: { filename: string; media_type: typeof RIG_CAPTURE_MEDIA_TYPE; sha256: string; content_base64: string };
};

interface Props {
  apiReady: boolean;
  trendApiReady: boolean;
  trendRunnerDetail: string;
  runnerDetail: string;
  visible: boolean;
  library: boolean;
  rig?: RigPage;
  requestedRun: string;
  attachedIds: string[];
  draftScope: string;
  openLibrary: () => void;
  openEditor: () => void;
  openRun: (id: string) => void;
  onAttach: (id: string) => void;
  onDetach: (id: string) => void;
  hash: (buffer: ArrayBuffer) => Promise<string>;
  base64: (buffer: ArrayBuffer) => string;
  download: (name: string, body: string, mime: string) => void;
}

function readDraft(storageKey: string): Draft {
  try {
    const saved = sessionStorage.getItem(storageKey);
    if (saved) return parseMetadata(saved);
  } catch { /* The browser may have storage disabled. */ }
  return newMetadata();
}

const progressLabels: Record<string, string> = {
  reading: "Reading metadata…", preflight: "Checking file and metadata…", upload: "Submitting the sealed inputs…",
  queued: "Queued for analysis…", running: "Analyzing the flexure test…", succeeded: "Analysis complete.",
  failed: "The attempt failed.", opening: "Opening saved run…",
  cancelled: "The queued attempt was cancelled.",
};

function showResult() {
  const heading = document.getElementById("flexure-result-title");
  heading?.focus({ preventScroll: true });
  heading?.closest(".flexure-result")?.scrollIntoView({ block: "start" });
}

export default function FlexurePage(props: Props) {
  const storageKey = "styrkeanalyse-flexure-draft:" + props.draftScope;
  const [draft, setDraft] = useState<Draft>(() => readDraft(storageKey));
  const [source, setSource] = useState<File>();
  const [metadataName, setMetadataName] = useState("");
  const [metadataError, setMetadataError] = useState("");
  const [rigCapture, setRigCapture] = useState<RigImport>();
  const [rigImportError, setRigImportError] = useState("");
  const [reviewedRig, setReviewedRig] = useState(false);
  const [sourceError, setSourceError] = useState("");
  const [run, setRun] = useState<FlexureRun>();
  const [stale, setStale] = useState(false);
  const [inputs, setInputs] = useState<{ submission: Submission; review: Preflight }>();
  const [error, setError] = useState("");
  const [issues, setIssues] = useState<FieldIssue[]>([]);
  const [busy, setBusy] = useState(false);
  const [progress, setProgress] = useState("");
  const [jobId, setJobId] = useState("");
  const [openSequence, setOpenSequence] = useState(0);
  const [focusResult, setFocusResult] = useState(false);
  const rigInput = useRef<HTMLInputElement>(null);
  const sourceInput = useRef<HTMLInputElement>(null);
  const metadataInput = useRef<HTMLInputElement>(null);
  const currentSource = useRef<{ file: File; input: Submission["input_file"] }>();
  const inFlight = useRef(false);
  const visible = useRef(props.visible);
  const runOnScreen = useRef(run);
  visible.current = props.visible && !props.rig;
  runOnScreen.current = run;

  useEffect(() => {
    try { sessionStorage.setItem(storageKey, JSON.stringify(draft)); }
    catch { /* Continue with the in-memory draft. */ }
  }, [storageKey, draft]);

  useEffect(() => {
    if (!props.visible || !props.requestedRun) return;
    const id = props.requestedRun;
    if (runOnScreen.current?.id === id) return;
    const controller = new AbortController();
    setError("");
    setProgress("opening");
    fetchJson<RunnerJobEnvelope>("/api/runs/" + id, "Could not open this run. Check the runner and try again.", { signal: controller.signal })
      .then(decodeRun)
      .then((opened) => {
        if (controller.signal.aborted) return;
        setRun(opened);
        setStale(Boolean(source || metadataName));
        setProgress("");
        setFocusResult(true);
      })
      .catch((cause) => {
        if (!controller.signal.aborted) {
          setError(cause.message);
          setProgress("");
        }
      });
    return () => controller.abort();
    // File edits are independent of opening a sealed run. Changing a draft never reloads it.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [props.requestedRun, props.visible, openSequence]);

  useEffect(() => {
    if (!focusResult || !props.visible || props.library || props.rig || !run) return;
    showResult();
    setFocusResult(false);
  }, [props.visible, props.library, props.rig, focusResult, run]);

  function invalidateDraft() {
    setInputs(undefined);
    setStale(true);
    setError("");
    setIssues([]);
    setProgress("");
  }

  function setNative(file?: File) {
    invalidateDraft();
    currentSource.current = undefined;
    if (rigCapture) setDraft(newMetadata());
    setRigCapture(undefined);
    setReviewedRig(false);
    setRigImportError("");
    if (rigInput.current) rigInput.current.value = "";
    setSource(file);
    setSourceError(file && (!file.size || file.size > MAX_SOURCE_BYTES)
      ? "Choose a non-empty native delimited file up to 24 MiB." : "");
  }

  async function prepareRig(name: string, load: ()=>Promise<File>) {
    if (inFlight.current) throw new Error("Wait for the current review or run before replacing the source.");
    inFlight.current = true;
    setBusy(true);
    // A replacement is a new intent, not a fallback to the prior sealed file.
    setNative(undefined);
    try {
      const prepared = await inspectRigCapture(await load(), props.hash);
      setNative(prepared.source);
      setRigCapture(prepared);
      setDraft(newRigMetadata(prepared));
      setMetadataName("");
      setMetadataError("");
      if (sourceInput.current) sourceInput.current.value = "";
      if (metadataInput.current) metadataInput.current.value = "";
      props.openEditor();
    } catch (cause) {
      const detail = cause instanceof Error ? cause.message : "Could not read the rig capture.";
      const message = `Could not prepare ${name}. No capture is selected. ${detail}`;
      setRigImportError(message);
      throw new Error(message);
    } finally { inFlight.current = false; setBusy(false); }
  }

  function downloadOriginalRig() {
    if (!rigCapture) return;
    const url = URL.createObjectURL(rigCapture.original);
    const link = document.createElement("a");
    link.href = url;
    link.download = rigCapture.original.name;
    link.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }

  async function pickMetadata(file?: File) {
    invalidateDraft();
    setMetadataError("");
    if (source && source.size > 0 && source.size <= MAX_SOURCE_BYTES) setSourceError("");
    setMetadataName(file?.name ?? "");
    if (!file) return;
    setBusy(true);
    setProgress("reading");
    try {
      if (file.size > MAX_METADATA_BYTES) throw new Error("Choose metadata JSON up to 128 KiB.");
      const imported = parseMetadata(await file.text());
      setReviewedRig(false);
      setDraft(rigCapture ? applyRigMetadata(imported,rigCapture) : imported);
    } catch (cause) {
      setMetadataError(cause instanceof Error ? cause.message : "Could not read the metadata file.");
    } finally { setBusy(false); setProgress(""); }
  }

  function editMetadata(path: string, value: unknown) {
    if (rigCapture && isRigFieldLocked(rigCapture,path)) return;
    invalidateDraft();
    setReviewedRig(false);
    setMetadataError("");
    if (source && source.size > 0 && source.size <= MAX_SOURCE_BYTES) setSourceError("");
    setDraft((current) => editDraft(current, path, value));
  }

  function loadExample() {
    const fixture = syntheticExample();
    setNative(fixture.source);
    setDraft(fixture.metadata);
    setMetadataName(fixture.metadataName);
    setMetadataError("");
    if (sourceInput.current) sourceInput.current.value = "";
    if (metadataInput.current) metadataInput.current.value = "";
  }

  function collectError(cause: unknown) {
    const message = cause instanceof Error ? cause.message : "Could not complete the flexure request.";
    if (cause instanceof RequestError && cause.issues.length) {
      setIssues(cause.issues.map((item) => ({ ...item, field: item.field.replace(/^parameters\./, "") })));
    } else {
      const field = message.match(/^((?:csv|window|peak_event|break_event)\.[a-z_]+):/i)?.[1];
      if (field) setIssues([{ field, message: message.replace(/^[^:]+:\s*/, "") }]);
      else if (/declared source row|tare has no/i.test(message)) setIssues([{ field: "window.loading_start_row", message }]);
      else if (/^csv |timestamp|header|native csv|decode/i.test(message)) setSourceError(message);
      else setError(message);
    }
  }

  async function reviewInputs() {
    if (!source || inFlight.current || rigImportError || metadataError || sourceError || !props.apiReady) return;
    if (rigCapture && (rigCapture.pairs < 2 || !reviewedRig ||
        (draft.source_origin !== "synthetic" && draft.source_origin !== "laboratory"))) return;
    const canonical = canonicalizeDraft(rigCapture ? applyRigMetadata(draft, rigCapture) : draft);
    setError("");
    setIssues(canonical.issues);
    if (canonical.issues.length) return;
    inFlight.current = true;
    setBusy(true);
    setProgress("preflight");
    try {
      let prepared = currentSource.current;
      if (prepared?.file !== source) {
        const bytes = await source.arrayBuffer();
        prepared = { file: source, input: { filename: source.name, media_type: "text/csv",
          sha256: await props.hash(bytes), content_base64: props.base64(bytes) } };
        currentSource.current = prepared;
      }
      const submission: Submission = { operation: "flexural", input_file: prepared.input, parameters: canonical.metadata };
      if (rigCapture) submission.rig_capture = { filename:rigCapture.original.name, media_type:RIG_CAPTURE_MEDIA_TYPE,
        sha256:rigCapture.sha, content_base64:props.base64(await rigCapture.original.arrayBuffer()) };
      const review = await postJson<Preflight>("/api/flexure/preflight", submission, "Could not check the flexure inputs.");
      setInputs({ review, submission });
      setProgress("");
    } catch (cause) {
      collectError(cause);
      setProgress("");
    } finally { inFlight.current = false; setBusy(false); }
  }

  function trackJob(job: RunJob) { setJobId(job.id); }
  async function resolveAttempt(task: () => Promise<RunnerJobEnvelope>, fromDraft = false) {
    if (inFlight.current) return;
    inFlight.current = true;
    setError("");
    setIssues([]);
    setBusy(true);
    setProgress("upload");
    try {
      const next = decodeRun(await task());
      setRun(fromDraft ? { ...next, metadataName: metadataName || "Edited metadata" } : next);
      setStale(!fromDraft && Boolean(source || metadataName));
      setProgress("succeeded");
      setFocusResult(true);
      if (visible.current) props.openRun(next.id);
    } catch (cause) {
      if (cause instanceof AttemptCancelled) setProgress("cancelled");
      else { collectError(cause); setProgress("failed"); }
    }
    finally { inFlight.current = false; setBusy(false); }
  }

  function onSubmit(event: FormEvent) {
    event.preventDefault();
    if (busy || inFlight.current || rigImportError || !source) return;
    if (!inputs) { void reviewInputs(); return; }
    if (!props.apiReady) return;
    void resolveAttempt(() => submitRunAndWait(inputs.submission, "Flexure analysis failed.", setProgress, trackJob), true);
  }

  const review = inputs?.review;
  const origin = draft.source_origin === "laboratory" || draft.source_origin === "synthetic" || draft.source_origin === "published" ? draft.source_origin : null;
  const opening = progress === "opening";
  const range = review && (inputs.submission.parameters.window as Draft);

  return <div className="flex-workbench">
    <div className="flex-actions flex-workbench-nav" aria-label="Bending workflow">
      <button className="button button-secondary" aria-pressed={!props.library && !props.rig} onClick={props.openEditor}>New or current test</button>
      <button className="button button-secondary" aria-pressed={props.library} onClick={props.openLibrary}>Open a saved run</button>
      <a className="button button-secondary" href={rigHref("setup")} aria-current={props.rig ? "location" : undefined}>Black Pill live device</a>
      {run && !props.library && !props.rig && <button className="button button-secondary" onClick={showResult}>View result</button>}
    </div>
    {props.rig && props.visible && <FlexureDevicePanel download={props.download} page={props.rig} prepareForAnalysis={prepareRig} />}
    <div className="flex-workbench-content" hidden={Boolean(props.rig)}>
    {!props.apiReady && <p className="flex-notice">{props.runnerDetail}</p>}
    {progress && <p role="status" className="flex-progress">{progressLabels[progress]} {jobId && <small>Attempt {jobId}</small>}</p>}
    {error && <div role="alert" className="flex-notice flex-validation"><strong>{error}</strong>
      {props.requestedRun && !opening && <button className="text-button" onClick={() => setOpenSequence(openSequence + 1)}>Retry opening this run</button>}
    </div>}
    {props.library && <FlexureLibrary attachedIds={props.attachedIds} open={props.openRun} detach={props.onDetach}
      busy={busy || opening} version={(run?.id ?? jobId) + progress} apiReady={props.trendApiReady} trendRunnerDetail={props.trendRunnerDetail}
      hash={props.hash} base64={props.base64} download={props.download}
      follow={(id) => void resolveAttempt(() => waitForRun(id, "Could not follow this attempt.", setProgress, trackJob))}
      replay={(id) => void resolveAttempt(() => submitRunAndWait({}, "Could not replay this run.", setProgress, trackJob, "/api/runs/" + id + "/replay"))}
      retry={(id) => void resolveAttempt(() => submitRunAndWait({}, "Could not retry this run.", setProgress, trackJob, "/api/runs/" + id + "/retry"))} />}
    <section className="panel flexure-panel" hidden={props.library} aria-labelledby="flex-setup-heading">
      <div className="flex-inline-heading"><div><h2 id="flex-setup-heading">Analyze a three-point bending test</h2>
        <p>Use the original machine export. Configure the measurement and review the declared loading rows before analysis.</p></div>
        <p className={"origin-label " + sourceTone(origin)}>{sourceLabel(origin)}</p>
      </div>
      <div className="flex-actions">
        <button className="button button-secondary" disabled={busy} onClick={loadExample}>Load synthetic example</button>
        <button className="button button-secondary" disabled={busy} onClick={() => props.download("flexure-template-v1.json", JSON.stringify(newMetadata(), null, 2), "application/json")}>Download metadata template v1</button>
        <button className="button button-secondary" disabled={busy} onClick={() => {
          const sample = syntheticExample();
          props.download("flexure-synthetic-example-v1.json", JSON.stringify(sample.metadata, null, 2), "application/json");
        }}>Download example metadata</button>
      </div>
      <details className="flex-section">
        <summary>About the annotated example</summary>
        <p>The synthetic specimen has a 64 mm support span, 10 mm width and 4 mm depth. The CSV header is row 1. Rows 2–8 define loading. Row 6 is the observed peak. Row 9 is kept in the full trace to exercise outside-window handling.</p>
        <p>The sample deliberately lacks a laboratory sampling reference. Replace each measurement, identifier and evidence reference with an actual recorded value when preparing a laboratory test.</p>
        <button className="button button-secondary" onClick={async () => {
          props.download("flexure-synthetic-example.csv", await syntheticExample().source.text(), "text/csv");
        }}>Download example CSV</button>
      </details>
      <form className="flex-section" onSubmit={onSubmit}>
        <div className="flex-field-grid flex-file-grid">
          <label className="field"><span>Native CSV</span>
            <input id="flex-native" ref={sourceInput} type="file" accept=".csv,.tsv,.txt" disabled={busy}
              aria-invalid={Boolean(sourceError)} aria-describedby="flex-native-help"
              onChange={(event) => setNative(event.target.files?.[0])} />
            <small id="flex-native-help">CSV, TSV or delimited text · up to 24 MiB. For Black Pill recordings, select the capture JSON instead of the standalone strict CSV. {source && "Selected: " + source.name}</small>
            {sourceError && <small role="alert" className="flex-field-error">{sourceError}</small>}
          </label>
          <label className="field"><span>Black Pill rig capture JSON</span>
            <input ref={rigInput} type="file" accept=".json,application/json" disabled={busy}
              onChange={(event) => {
                const file = event.target.files?.[0];
                if (file) void prepareRig(file.name,async ()=>file).catch(() => { /* prepareRig displays the failed selection. */ });
              }} />
            <small>Prepare a strict force-only trace and retain the original bundle · up to 40 MiB.</small>
            {rigImportError && <small role="alert" className="flex-field-error">{rigImportError}</small>}
          </label>
          <label className="field"><span>Flexure metadata JSON</span>
            <input id="flex-metadata" ref={metadataInput} type="file" accept=".json,application/json" disabled={busy}
              aria-invalid={Boolean(metadataError)} aria-describedby="flex-metadata-help"
              onChange={(event) => void pickMetadata(event.target.files?.[0])} />
            <small id="flex-metadata-help">Optional v1 JSON import · up to 128 KiB. Imported locally; original JSON bytes are not uploaded or retained. Validated parameters are sent canonically. {metadataName && "Source filename: " + metadataName}</small>
            {metadataError && <small role="alert" className="flex-field-error">{metadataError}</small>}
          </label>
        </div>
        {rigCapture && <section className="flex-notice" aria-label="Rig capture review">
          <h3>Rig capture review</h3>
          <p>{rigCapture.pairs} strict force pairs from {rigCapture.total} samples. Unpaired force cells remain blank.
            Same-millisecond samples retain their order without invented timing. Shaft travel is not specimen deflection; this is a force-only import.</p>
          <p>Selected capture: {rigCapture.original.name}</p>
          <p>Original SHA-256: <code>{rigCapture.sha}</code></p>
          <p>Raw JSONL SHA-256: <code>{rigCapture.rawSha}</code></p>
          <details>
            <summary>Frozen calibration, tare and capture counters</summary>
            <ul>{rigCapture.frozen.map(cell => <li key={cell.side}>{cell.side}: sensor {cell.sensor || "unidentified"},
              calibration {cell.calibration || "unrecorded"}, {numberLabel(cell.countsPerKg)} counts/kg,
              tare {numberLabel(cell.tare)} counts.</li>)}</ul>
            <p>Reported: {rigCapture.loss.missed ?? "unknown"} missed, {rigCapture.loss.malformed ?? "unknown"} malformed, {rigCapture.loss.tx_drops ?? "unknown"} device drops,
              {" "}{rigCapture.loss.format_faults ?? "unknown"} format faults, {rigCapture.loss.storage_failures ?? "unknown"} storage failures.</p>
          </details>
          <button type="button" className="button button-secondary" onClick={downloadOriginalRig}>Download original rig capture</button>
          {rigCapture.incomplete && <p role="alert">Incomplete capture: retained for diagnostics, excluded from qualified results. {rigCapture.reason}</p>}
          {rigCapture.pairs < 2 && <p role="alert">No usable strict force pairs for analysis (at least two are required). Interpolated trend values are not measurement evidence.</p>}
          <p>Choose laboratory or synthetic explicitly and review the physical geometry, loading rows, and force and sampling evidence. Stored tare and calibration are preserved but not proof of installed verification.</p>
        </section>}
        {issues.length > 0 && <div role="alert" className="flex-notice flex-validation">
          <strong>Review these inputs</strong>
          <ul>{issues.map((issue, index) => <li key={issue.field + index}>
            <a href={"#" + fieldId(issue.field)} onClick={(event) => {
              event.preventDefault();
              const target = document.getElementById(fieldId(issue.field));
              const details = target?.closest("details");
              if (details) details.open = true;
              (target ?? metadataInput.current)?.focus();
            }}>{issue.message}</a>
          </li>)}</ul>
        </div>}
        <FlexureSetup draft={draft} issues={issues} disabled={busy} onEdit={editMetadata} locked={rigCapture ? (key) => isRigFieldLocked(rigCapture,key) : undefined} />
        {rigCapture && <label><input type="checkbox" checked={reviewedRig} disabled={busy || rigCapture.pairs < 2}
          onChange={(event) => { invalidateDraft(); setReviewedRig(event.target.checked); }} />
          {" "}I reviewed the specimen, setup, calibration and source classification.</label>}
        {review && <section className="flex-notice flex-preflight" aria-label="Verified import preview">
          <h3>Ready to analyze the specimen</h3>
          <p>{numberLabel(review.sample_count)} samples · {numberLabel(review.loading_samples)} loading samples · loading rows {String(range?.loading_start_row)}–{String(range?.loading_end_row)}.</p>
          {review.displacement_reason && <p>{explainReason(review.displacement_reason)}</p>}
          <GeometryReview draft={inputs.submission.parameters} />
          <EvidenceReview draft={inputs.submission.parameters} />
          <details><summary>Preview the first normalized rows</summary>
            <ul>{review.preview.map((point) => <li key={point.row}>Row {point.row} · {numberLabel(point.time_s)} s · {numberLabel(point.force_n)} N · {numberLabel(point.deflection_mm)} mm</li>)}</ul>
          </details>
        </section>}
        <div className="flex-actions flex-section">
          <button className="button button-primary" disabled={busy || !props.apiReady || !source || Boolean(sourceError || metadataError || rigImportError || (rigCapture &&
              (!reviewedRig || rigCapture.pairs < 2 || (origin !== "laboratory" && origin !== "synthetic"))))}>
            {inputs ? "Analyze flexure" : "Review inputs"}
          </button>
          {!source && <span>Choose a native data file or load the synthetic example to begin.</span>}
        </div>
      </form>
    </section>
    {run && !props.library && <FlexureResults key={run.id} run={run} previous={stale}
      attached={props.attachedIds.includes(run.id)} attach={() => props.onAttach(run.id)} download={props.download} visible={props.visible && !props.rig} />}
    </div>
  </div>;
}
