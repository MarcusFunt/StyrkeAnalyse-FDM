import exampleCard from "../../examples/calculix-flexure/synthetic.json?raw";
import { useRef, useState, type FormEvent } from "react";
import { submitRunAndWait, waitForRun, type RunnerJobEnvelope, type RunJob } from "./lib/runnerClient";
import { sha256Hex } from "./lib/sha256";
import { MAX_REPLAY_BYTES, parseFlexureReplay, type FlexureReplay } from "./lib/flexureReplay";

const OPERATION = "flexure-toolpath-elastic";
const MEDIA = "application/vnd.styrkeanalyse.toolpath-flexure-request+json";
const MAX_GCODE = 2 * 1024 * 1024;
const ATTEMPT = /^[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}$/;
const LAST_ATTEMPT = "fdm-toolpath-last-attempt-v1";
const isotropicSettings = JSON.parse(exampleCard);
isotropicSettings.material.e3_mpa = isotropicSettings.material.e1_mpa;
isotropicSettings.material_source = "Isotropic 3.5 GPa synthetic control; not measured";
const isotropicCard = JSON.stringify(isotropicSettings, null, 2);

function encode(bytes: Uint8Array): string {
  let binary = "";
  for (let offset = 0; offset < bytes.length; offset += 16384) {
    binary += String.fromCharCode(...bytes.subarray(offset, offset + 16384));
  }
  return window.btoa(binary);
}

async function seal(file: File) {
  const bytes = new Uint8Array(await file.arrayBuffer());
  return { filename: file.name, sha256: await sha256Hex(bytes), content_base64: encode(bytes) };
}

async function readReplayedArtifact(sha: string): Promise<FlexureReplay> {
  const response = await fetch("/api/artifacts/" + sha);
  if (!response.ok) throw new Error("The solver finished but its replay file could not be opened.");
  const bytes = new Uint8Array(await response.arrayBuffer());
  if (!bytes.length || bytes.length > MAX_REPLAY_BYTES || await sha256Hex(bytes) !== sha) {
    throw new Error("The downloaded replay did not pass size and digest checks.");
  }
  const replay = parseFlexureReplay(JSON.parse(new TextDecoder().decode(bytes)));
  if (replay.geometry_mode !== "toolpath_occupancy") throw new Error("The result is not a toolpath replay.");
  return replay;
}

export default function ToolpathSolvePanel({ available, onResult }: {
  available: boolean;
  onResult: (replay: FlexureReplay, name: string) => void;
}) {
  const [flat, setFlat] = useState<File>();
  const [upright, setUpright] = useState<File>();
  const [model, setModel] = useState<File>();
  const modelInput = useRef<HTMLInputElement>(null);
  const [example, setExample] = useState<"ortho" | "iso" | null>(null);
  const [voxelPitch, setVoxelPitch] = useState<0.05 | 0.1>(0.05);
  const [fePitch, setFePitch] = useState<0.4 | 0.5>(0.4);
  const [busy, setBusy] = useState(false);
  const [job, setJob] = useState<RunJob>();
  const [error, setError] = useState("");
  const [downloadSha, setDownloadSha] = useState("");
  const [attempt, setAttempt] = useState(() => {
    try { return window.localStorage.getItem(LAST_ATTEMPT) ?? ""; } catch { return ""; }
  });

  function pickCard(card: "ortho" | "iso") {
    if (modelInput.current) modelInput.current.value = "";
    setModel(new File(
      [card === "iso" ? isotropicCard : exampleCard],
      card === "iso" ? "isotropic-control-card.json" : "illustrative-material-card.json",
      { type: "application/json" },
    ));
    setExample(card);
  }

  function track(next: RunJob) {
    setJob(next);
    setAttempt(next.id);
    try { window.localStorage.setItem(LAST_ATTEMPT, next.id); } catch { /* Optional recovery. */ }
  }

  async function showResult(accepted: RunnerJobEnvelope) {
    if (accepted.run?.operation !== OPERATION) throw new Error("This is not a toolpath simulation attempt.");
    const digest = accepted.result?.replay_sha256;
    if (typeof digest !== "string" || !/^[a-f0-9]{64}$/.test(digest)) {
      throw new Error("The solver did not return a sealed replay file.");
    }
    const replay = await readReplayedArtifact(digest);
    setDownloadSha(digest);
    onResult(replay, "Toolpath run " + accepted.run.id.slice(0, 8));
  }

  async function follow(event: FormEvent) {
    event.preventDefault();
    const id = attempt.trim();
    if (busy || !ATTEMPT.test(id)) return;
    setError("");
    setBusy(true);
    setDownloadSha("");
    try {
      await showResult(await waitForRun(id, "Could not open this simulation attempt.", undefined, track));
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not follow this simulation attempt.");
    } finally { setBusy(false); }
  }

  async function solve(event: FormEvent) {
    event.preventDefault();
    if (!available || busy || !flat || !upright || !model) return;
    setError("");
    setJob(undefined);
    setDownloadSha("");
    setBusy(true);
    try {
      if ([flat, upright].some((file) => !file.size || file.size > MAX_GCODE)) {
        throw new Error("Choose two non-empty G-code files, each up to 2 MiB.");
      }
      if (!model.size || model.size > 16 * 1024) throw new Error("Choose a material request JSON up to 16 KiB.");
      const [a, b, material_request_json] = await Promise.all([seal(flat), seal(upright), model.text()]);
      if (a.sha256 === b.sha256) throw new Error("Choose different flat and upright files.");
      try { JSON.parse(material_request_json); } catch { throw new Error("The material request is not valid JSON."); }
      const payload = new TextEncoder().encode(JSON.stringify({
        schema_version: 1, flat: a, upright: b, material_request_json,
        voxel_pitch_mm: voxelPitch, fe_pitch_mm: fePitch,
      }));
      const accepted = await submitRunAndWait({
        operation: OPERATION,
        input_file: {
          filename: "paired-toolpath-request.json", media_type: MEDIA,
          sha256: await sha256Hex(payload), content_base64: encode(payload),
        },
        parameters: {},
      }, "The paired toolpath solve failed.", undefined, track);
      await showResult(accepted);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "The toolpath solve could not finish.");
    } finally {
      setBusy(false);
    }
  }

  return <details className="flex-replay-solve">
    <summary>Run a new toolpath simulation</summary>
    <p>Research mode for single 80 × 10 × 4 mm Orca coupons at 0.20 mm print layers. It reconstructs
      both G-codes and estimates elastic deflection. It does not predict break load. Inputs are saved with this project’s run.</p>
    {!available && <p role="status">The optional toolpath solver is not installed or ready. You can still open a replay below.</p>}
    <form onSubmit={solve}>
      <fieldset disabled={busy || !available}>
        <legend>Paired inputs</legend>
        <label className="field">Flat G-code<input type="file" accept=".gcode,.gco" onChange={(e) => setFlat(e.currentTarget.files?.[0])} /></label>
        <label className="field">Upright G-code<input type="file" accept=".gcode,.gco" onChange={(e) => setUpright(e.currentTarget.files?.[0])} /></label>
        <label className="field">Material and fixture request JSON<input ref={modelInput} type="file" accept=".json,application/json" onChange={(e) => { setModel(e.currentTarget.files?.[0]); setExample(null); }} /></label>
        <div className="flex-replay-model-cards">
          <button type="button" className="button button-secondary" onClick={() => pickCard("ortho")}>Use illustrative material card</button>
          <button type="button" className="button button-secondary" onClick={() => pickCard("iso")}>Use isotropic control card</button>
          {example && <small role="status">{example === "ortho"
            ? "Illustrative directional material: E₁ = E₂ = 3.5 GPa, E₃ = 1.75 GPa. Not measured PLA."
            : "Isotropic material control: E = 3.5 GPa in every direction. Not measured PLA."}</small>}
          {!example && model && <small role="status">Material request selected: {model.name}</small>}
        </div>
        <label className="field">Reconstruction voxel size
          <select value={voxelPitch} onChange={(e) => setVoxelPitch(e.currentTarget.value === "0.1" ? 0.1 : 0.05)}>
            <option value="0.05">0.05 mm (default)</option><option value="0.1">0.10 mm (coarser)</option>
          </select>
        </label>
        <label className="field">Finite-element cell size
          <select value={fePitch} onChange={(e) => setFePitch(e.currentTarget.value === "0.5" ? 0.5 : 0.4)}>
            <option value="0.4">0.40 mm (default)</option><option value="0.5">0.50 mm (coarser)</option>
          </select>
        </label>
        <button type="submit" className="button button-primary" disabled={!flat || !upright || !model}>Solve paired bending</button>
      </fieldset>
    </form>
    {busy && <p role="status">{job?.status === "running" ? "Reconstructing and solving… This can take several minutes." : "Preparing or waiting in the simulation queue…"}</p>}
    {job && <p>Simulation attempt: <code>{job.id}</code></p>}
    <form onSubmit={follow} className="flex-replay-follow">
      <label className="field">Existing attempt ID<input value={attempt} onChange={(e) => setAttempt(e.currentTarget.value)} disabled={busy} /></label>
      <button type="submit" className="button button-secondary" disabled={busy || !ATTEMPT.test(attempt.trim())}>Follow attempt</button>
    </form>
    {error && <p role="alert" className="flex-replay-error">{error}</p>}
    {downloadSha && <p><a download="replay.json" href={"/api/artifacts/" + downloadSha}>Download verified replay JSON</a></p>}
  </details>;
}
