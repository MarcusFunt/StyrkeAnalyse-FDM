import { useEffect, useRef, useState, type FormEvent } from "react";
import FlexureLibrary from "./FlexureLibrary";
import FlexureResults from "./FlexureResults";
import FlexureSourcePreview from "./FlexureSourcePreview";
import FlexureSetup, { canonicalizeDraft, EvidenceReview, fieldId, GeometryReview } from "./FlexureSetup";
import {
  decodeRun, draftValue, editDraft, explainReason, MAX_METADATA_BYTES, MAX_SOURCE_BYTES, newMetadata, numberLabel,
  parseMetadata, sourceLabel, sourceTone, syntheticExample, type Draft, type FlexureRun, type Preflight,
} from "./lib/flexure";
import {
  exportFlexureMapping, flexureHasAcquisitionEvidence, MAX_MAPPING_BYTES, parseFlexureMapping, withFreshFlexureEvidence,
} from "./lib/flexureMapping";
import { AttemptCancelled, fetchJson, postJson, RequestError, submitRunAndWait, waitForRun, type FieldIssue, type RunnerJobEnvelope, type RunJob } from "./lib/runnerClient";

type Submission = {
  operation: "flexural";
  input_file: { filename: string; media_type: "text/csv"; sha256: string; content_base64: string };
  parameters: Draft;
};

interface Props {
  apiReady: boolean;
  runnerDetail: string;
  visible: boolean;
  library: boolean;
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
  const [syntheticSource, setSyntheticSource] = useState(false);
  const [metadataName, setMetadataName] = useState("");
  const [metadataError, setMetadataError] = useState("");
  const [sourceError, setSourceError] = useState("");
  const [mappingNotice, setMappingNotice] = useState("");
  const [mappingError, setMappingError] = useState("");
  const [checkEvidence, setCheckEvidence] = useState(false);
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
  const sourceInput = useRef<HTMLInputElement>(null);
  const metadataInput = useRef<HTMLInputElement>(null);
  const reviewTitle = useRef<HTMLHeadingElement>(null);
  const issueNotice = useRef<HTMLDivElement>(null);
  const currentSource = useRef<{ file: File; input: Submission["input_file"] }>();
  const inFlight = useRef(false);
  const visible = useRef(props.visible);
  const runOnScreen = useRef(run);
  visible.current = props.visible;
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
    if (!focusResult || !props.visible || props.library || !run) return;
    showResult();
    setFocusResult(false);
  }, [props.visible, props.library, focusResult, run]);

  useEffect(() => {
    if (!props.visible || props.library) return;
    if (inputs) reviewTitle.current?.focus();
    else if (issues.length) issueNotice.current?.focus();
  }, [inputs, issues, props.visible, props.library]);

  function invalidateDraft() {
    setInputs(undefined);
    setStale(true);
    setError("");
    setIssues([]);
    setProgress("");
  }

  function setNative(file?: File, synthetic = false) {
    invalidateDraft();
    currentSource.current = undefined;
    setSource(file);
    setCheckEvidence(Boolean(file) && !synthetic && (Boolean(source) || flexureHasAcquisitionEvidence(draft)));
    setSyntheticSource(Boolean(file) && synthetic);
    setSourceError(file && (!file.size || file.size > MAX_SOURCE_BYTES)
      ? "Choose a non-empty delimited source file up to 24 MiB." : "");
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
      setDraft(parseMetadata(await file.text()));
      setCheckEvidence(false);
    } catch (cause) {
      setMetadataError(cause instanceof Error ? cause.message : "Could not read the metadata file.");
    } finally { setBusy(false); setProgress(""); }
  }

  function freshEvidence() {
    invalidateDraft();
    setDraft(withFreshFlexureEvidence);
    setMetadataName("");
    setMetadataError("");
    setCheckEvidence(false);
    if (source && source.size > 0 && source.size <= MAX_SOURCE_BYTES) setSourceError("");
    if (metadataInput.current) metadataInput.current.value = "";
  }

  function downloadMapping() {
    setMappingError("");
    setMappingNotice("");
    try {
      props.download("flexure-csv-mapping-v1.json", exportFlexureMapping(draft), "application/json");
      setMappingNotice("CSV mapping preset downloaded.");
    } catch (cause) {
      setMappingError(cause instanceof Error ? cause.message : "Could not download the CSV mapping.");
    }
  }

  async function importMapping(file?: File) {
    if (!file) return;
    setMappingError("");
    setMappingNotice("");
    setBusy(true);
    try {
      if (!file.size || file.size > MAX_MAPPING_BYTES) throw new Error("Choose a non-empty CSV mapping preset up to 16 KiB.");
      const csv = parseFlexureMapping(await file.text());
      invalidateDraft();
      setDraft((current) => ({ ...current, csv }));
      if (flexureHasAcquisitionEvidence(draft)) setCheckEvidence(true);
      if (source && source.size > 0 && source.size <= MAX_SOURCE_BYTES) setSourceError("");
      setMappingNotice("CSV mapping applied. Review the channels against the selected file.");
    } catch (cause) {
      setMappingError(cause instanceof Error ? cause.message : "Could not read the CSV mapping preset.");
    } finally { setBusy(false); }
  }

  function editMetadata(path: string, value: unknown) {
    invalidateDraft();
    setMetadataError("");
    if (source && source.size > 0 && source.size <= MAX_SOURCE_BYTES) setSourceError("");
    setDraft((current) => {
      const updated = editDraft(current, path, value);
      return path === "source_origin" && value !== "published"
        ? editDraft(updated, "csv.allow_exact_time_duplicates", undefined)
        : updated;
    });
  }

  function loadExample() {
    const fixture = syntheticExample();
    setNative(fixture.source, true);
    setDraft(fixture.metadata);
    setMetadataName(fixture.metadataName);
    setMetadataError("");
    setMappingError("");
    setMappingNotice("");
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
    if (!source || inFlight.current || metadataError || sourceError || checkEvidence || !props.apiReady) return;
    const canonical = canonicalizeDraft(draft);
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
    if (checkEvidence) return;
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
      <button className="button button-secondary" aria-pressed={!props.library} onClick={props.openEditor}>New or current test</button>
      <button className="button button-secondary" aria-pressed={props.library} onClick={props.openLibrary}>Open a saved run</button>
      {run && !props.library && <button className="button button-secondary" onClick={showResult}>View result</button>}
    </div>
    {!props.apiReady && <p className="flex-notice">{props.runnerDetail}</p>}
    {progress && <p role="status" className="flex-progress">{progressLabels[progress]} {jobId && <small>Attempt {jobId}</small>}</p>}
    {error && <div role="alert" className="flex-notice flex-validation"><strong>{error}</strong>
      {props.requestedRun && !opening && <button className="text-button" onClick={() => setOpenSequence(openSequence + 1)}>Retry opening this run</button>}
    </div>}
    {props.library && <FlexureLibrary attachedIds={props.attachedIds} open={props.openRun} detach={props.onDetach}
      busy={busy || opening} version={(run?.id ?? jobId) + progress}
      follow={(id) => void resolveAttempt(() => waitForRun(id, "Could not follow this attempt.", setProgress, trackJob))}
      replay={(id) => void resolveAttempt(() => submitRunAndWait({}, "Could not replay this run.", setProgress, trackJob, "/api/runs/" + id + "/replay"))}
      retry={(id) => void resolveAttempt(() => submitRunAndWait({}, "Could not retry this run.", setProgress, trackJob, "/api/runs/" + id + "/retry"))} />}
    <section className="panel flexure-panel" hidden={props.library} aria-labelledby="flex-setup-heading">
      <div className="flex-inline-heading"><div><h2 id="flex-setup-heading">Analyze a three-point bending test</h2>
        <p>Use the original test-data file. Configure the measurement and review the declared loading rows before analysis.</p></div>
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
      <details className="flex-section flex-pilot-guide">
        <summary>First real rig export: what to check</summary>
        <ol>
          <li>Keep the file exported by the instrument unchanged. In <strong>Inspect original file lines</strong>,
            find the header and any separate units row.</li>
          <li>Choose <strong>Laboratory data</strong>. Enter the specimen ID, orientation,
            measured dimensions and support span. Verify units and signs against the instrument.</li>
          <li>Record the installed calibration and displacement reference. If evidence is missing,
            leave it blank instead of choosing a plausible value.</li>
          <li>Mark contact, origin and the valid loading interval using source row numbers.
            Check <strong>Review inputs</strong> against the raw file and the instrument readout before running analysis.</li>
        </ol>
        <p>Preflight verifies the import, not the equipment. A run can still show observed values
          while withholding an unqualified modulus or strength.</p>
      </details>
      <form className="flex-section" onSubmit={onSubmit}>
        <div className="flex-field-grid flex-file-grid">
          <label className="field"><span>Raw data file</span>
            <input id="flex-native" ref={sourceInput} type="file" accept=".csv,.tsv,.txt" disabled={busy}
              aria-invalid={Boolean(sourceError)} aria-describedby="flex-native-help"
              onChange={(event) => setNative(event.target.files?.[0])} />
            <small id="flex-native-help">CSV, TSV or delimited text · up to 24 MiB. {source && (syntheticSource ? "Built-in example loaded: " + source.name + " (no local file selected)." : "Selected: " + source.name)}</small>
            {sourceError && <small role="alert" className="flex-field-error">{sourceError}</small>}
          </label>
          <label className="field"><span>Flexure metadata JSON</span>
            <input id="flex-metadata" ref={metadataInput} type="file" accept=".json,application/json" disabled={busy}
              aria-invalid={Boolean(metadataError)} aria-describedby="flex-metadata-help"
              onChange={(event) => void pickMetadata(event.target.files?.[0])} />
            <small id="flex-metadata-help">Optional v1 JSON import · up to 128 KiB. Imported locally; original JSON bytes are not uploaded or retained. Validated parameters are sent canonically. {metadataName && "Source filename: " + metadataName}</small>
            {metadataError && <small role="alert" className="flex-field-error">{metadataError}</small>}
          </label>
        </div>
        {source && <FlexureSourcePreview source={source} encoding={String(draftValue(draft, "csv.encoding") ?? "utf-8-sig")} />}
        {checkEvidence && <section className="flex-notice" aria-label="Confirm evidence for this file">
          <h3>Check that the metadata still applies</h3>
          <p>The source file or CSV mapping changed. Start fresh for a new test, or review the existing identifiers, geometry, calibration and source rows before using them again.</p>
          <div className="flex-actions">
            <button type="button" className="button button-secondary" disabled={busy} onClick={freshEvidence}>Keep mapping and start fresh</button>
            <button type="button" className="text-button" disabled={busy} onClick={() => setCheckEvidence(false)}>Use current metadata for this file</button>
          </div>
        </section>}
        {issues.length > 0 && <div ref={issueNotice} tabIndex={-1} role="alert" className="flex-notice flex-validation">
          <strong>Review these inputs</strong>
          <ul>{issues.map((issue, index) => <li key={issue.field + index}>
            <a href={"#" + fieldId(issue.field)} onClick={(event) => {
              event.preventDefault();
              const target = document.getElementById(fieldId(issue.field));
              for (let details = target?.closest("details"); details; details = details.parentElement?.closest("details")) {
                details.open = true;
              }
              if (target) target.focus();
              else document.getElementById("flex-setup-fields")?.focus();
            }}>{issue.message}</a>
          </li>)}</ul>
        </div>}
        <FlexureSetup draft={draft} issues={issues} disabled={busy} onEdit={editMetadata} mappingTools={<div>
          <p>Save the format and channel names for the next export from the same instrument. This does not save raw data, test or specimen details, evidence, or loading rows.</p>
          <div className="flex-actions">
            <button type="button" className="button button-secondary" disabled={busy} onClick={downloadMapping}>Download CSV mapping preset</button>
            <label className="field"><span>Import CSV mapping preset</span>
              <input type="file" accept=".json,application/json" disabled={busy} aria-invalid={Boolean(mappingError)}
                onChange={(event) => {
                  const input = event.currentTarget;
                  void importMapping(input.files?.[0]);
                  input.value = "";
                }} />
            </label>
          </div>
          {mappingNotice && <p role="status">{mappingNotice}</p>}
          {mappingError && <p role="alert" className="flex-field-error">{mappingError}</p>}
        </div>} />
        {review && <section className="flex-notice flex-preflight" aria-label="Verified import preview">
          <h3 ref={reviewTitle} tabIndex={-1}>File checks passed</h3>
          <p>{numberLabel(review.sample_count)} samples · {numberLabel(review.loading_samples)} loading samples · loading rows {String(range?.loading_start_row)}–{String(range?.loading_end_row)}.</p>
          <p>File: <strong>{inputs.submission.input_file.filename}</strong> · Contact row {numberLabel(review.zero.contact_row)} · Origin row {numberLabel(review.zero.origin_row)}.</p>
          <p>Preflight confirms that the file and row mapping are readable. It does not validate the machine or calibrations; missing evidence can leave results unavailable or unqualified.</p>
          {review.displacement_reason && <p>{explainReason(review.displacement_reason)}</p>}
          {(review.exact_time_duplicate_count ?? 0) > 0 && <p role="status">
            Exact repeated timestamp rows kept in acquisition order: {review.exact_time_duplicate_count}.
          </p>}
          {review.loading_review && <details>
            <summary>Check the mapped loading window</summary>
            <ul>{([
              ["First", review.loading_review.first],
              ["Last", review.loading_review.last],
              ["Largest mapped load (before eligibility checks)", review.loading_review.largest_mapped_force],
            ] as const).map(([label, point]) => <li key={label}>{label}: {point
              ? "row " + point.row + " · " + numberLabel(point.time_s) + " s · " + numberLabel(point.force_n) + " N"
              : "Unavailable"}</li>)}</ul>
            <p>{numberLabel(review.loading_review.rows_without_force)} rows missing force · {numberLabel(review.loading_review.rows_without_time)} missing time · {numberLabel(review.loading_review.time_gaps_above_limit)} gaps above the declared limit.</p>
          </details>}
          <GeometryReview draft={inputs.submission.parameters} />
          <EvidenceReview draft={inputs.submission.parameters} />
          <details><summary>Preview the first normalized rows</summary>
            <ul>{review.preview.map((point) => <li key={point.row}>Row {point.row} · {numberLabel(point.time_s)} s · {numberLabel(point.force_n)} N · {numberLabel(point.deflection_mm)} mm</li>)}</ul>
          </details>
        </section>}
        <div className="flex-actions flex-section">
          <button className="button button-primary" disabled={busy || !props.apiReady || !source || checkEvidence || Boolean(sourceError || metadataError)}>
            {inputs ? "Analyze flexure" : "Review inputs"}
          </button>
          {!source && <span>Choose a source data file or load the synthetic example to begin.</span>}
        </div>
      </form>
    </section>
    {run && !props.library && <FlexureResults key={run.id} run={run} previous={stale}
      attached={props.attachedIds.includes(run.id)} attach={() => props.onAttach(run.id)} download={props.download} visible={props.visible} />}
  </div>;
}
