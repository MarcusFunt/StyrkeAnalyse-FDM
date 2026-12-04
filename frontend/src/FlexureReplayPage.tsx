import { lazy, Suspense, useEffect, useMemo, useRef, useState } from "react";
import { ILLUSTRATIVE_LAYER_SPACING_MM, MAX_REPLAY_BYTES, deformationRatio, directions, nominalReplayChord, parseFlexureReplay, replayForce, sharedForceLimit, sharedStressLimit, type Direction, type FlexureReplay, type ReplayControl } from "./lib/flexureReplay";
import ToolpathSolvePanel from "./ToolpathSolvePanel";
import "./flexure-replay.css";

const FlexureReplayScene = lazy(() => import("./FlexureReplayScene"));
const REPLAY_DURATION_MS = 3000;
const labels = { flat: "Printed flat", upright: "Printed upright" };
const number = new Intl.NumberFormat("en-GB", { maximumFractionDigits: 3 });

function ForceChart({ replay, ratio, control }: { replay: FlexureReplay; ratio: number; control: ReplayControl }) {
  const max = Math.max(replay.cases.flat.reference_force_n, replay.cases.upright.reference_force_n);
  const limitN = max * 1.1;
  const y = (force: number) => 169 - force / limitN * 134;
  return <figure className="flex-replay-force">
    <figcaption><strong>Predicted force–deflection</strong><br />Straight lines represent the elastic model, not measured curves.</figcaption>
    <svg viewBox="0 0 400 216" role="img" aria-label="Linear predicted force against deflection, comparing the flat and upright specimens">
      <path d="M56 34 V169 H368" fill="none" stroke="currentColor" />
      <text x="54" y="21">Force (N)</text>
      <text x="50" y="172" textAnchor="end">0</text>
      <text x="50" y={y(max)} textAnchor="end">{number.format(max)}</text>
      <text x="368" y="188" textAnchor="end">{number.format(replay.reference_deflection_mm)}</text>
      <text x="212" y="208" textAnchor="middle">Nose displacement (mm)</text>
      {[...directions].map((dir) => {
        const force = replay.cases[dir].reference_force_n;
        const frame = deformationRatio(replay, dir, ratio, control);
        const color = dir === "flat" ? "#076d6c" : "#8a4823";
        return <g key={dir}>
          <line x1="56" y1="169" x2="368" y2={y(force)} stroke={color} strokeWidth="2.5" strokeDasharray={dir === "upright" ? "6 5" : undefined} />
          <circle cx={56 + 312 * frame} cy={y(force * frame)} r="4" fill="white" stroke={color} strokeWidth="2" />
        </g>;
      })}
    </svg>
    <div className="flex-replay-series" aria-hidden="true"><span>━ Flat</span><span>┄ Upright</span></div>
  </figure>;
}

export default function FlexureReplayPage({ toolpathReady = false }: { toolpathReady?: boolean }) {
  const [file, setFile] = useState<{ name: string; replay: FlexureReplay }>();
  const [error, setError] = useState("");
  const pickId = useRef(0);
  const [ratio, setRatio] = useState(0);
  const [control, setControl] = useState<ReplayControl>("displacement");
  const ratioRef = useRef(0);
  const [speed, setSpeed] = useState(1);
  const [playing, setPlaying] = useState(false);
  const [showStress, setShowStress] = useState(true);
  const [showLayers, setShowLayers] = useState(true);
  const [resetRevision, setResetRevision] = useState(0);
  const [unavailable, setUnavailable] = useState<Partial<Record<Direction, boolean>>>({});
  const limit = useMemo(() => file ? sharedStressLimit(file.replay) : 0, [file]);

  function updateRatio(next: number) {
    ratioRef.current = next;
    setRatio(next);
  }

  function showReplay(replay: FlexureReplay, name: string) {
    setPlaying(false);
    setError("");
    setFile({ name, replay });
    updateRatio(0);
    setUnavailable({});
  }

  function togglePlayback() {
    if (!playing && ratioRef.current >= 1) updateRatio(0);
    setPlaying(!playing);
  }

  async function pick(input?: File) {
    if (!input) return;
    const id = ++pickId.current;
    setError("");
    setPlaying(false);
    try {
      if (!input.size || input.size > MAX_REPLAY_BYTES) throw new Error("Choose a non-empty replay JSON up to 24 MiB.");
      const replay = parseFlexureReplay(JSON.parse(await input.text()) as unknown);
      if (id !== pickId.current) return;
      showReplay(replay, input.name);
    } catch (reason) {
      if (id !== pickId.current) return;
      setError(reason instanceof SyntaxError ? "This file is not valid JSON." : reason instanceof Error ? reason.message : "Could not open this replay.");
    }
  }

  useEffect(() => {
    if (!playing) return;
    let previous: number | undefined;
    let frame = 0;
    function tick(time: number) {
      const elapsed = time - (previous ?? time);
      previous = time;
      const next = Math.min(1, ratioRef.current + elapsed * speed / REPLAY_DURATION_MS);
      updateRatio(next);
      if (next < 1) frame = requestAnimationFrame(tick);
      else setPlaying(false);
    }
    frame = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(frame);
  }, [playing, speed]);

  const replay = file?.replay;
  const chord = replay && nominalReplayChord(replay);
  const range = replay ? (control === "force" ? sharedForceLimit(replay) : replay.reference_deflection_mm) : 0;
  const unit = control === "force" ? "N" : "mm";
  const label = control === "force" ? "Shared load" : "Displacement";
  return <section className="flex-replay" aria-labelledby="flex-replay-heading">
    <ToolpathSolvePanel available={toolpathReady} onResult={showReplay} />
    <div className="flex-replay-intake">
      <div>
        <h2 id="flex-replay-heading">Open a CalculiX bending replay</h2>
        <p>Compare the two print orientations at equal displacement or equal load. Use the <code>replay.json</code> from the CalculiX orientation-flexure export. This opens a local file; there is no upload or solver job.</p>
      </div>
      <div>
        <label htmlFor="flex-replay-file">Replay JSON</label>
        <input id="flex-replay-file" type="file" accept=".json,application/json" onChange={(event) => {
          void pick(event.currentTarget.files?.[0]);
          event.currentTarget.value = "";
        }} />
        {file && <p role="status">Open: <strong>{file.name}</strong></p>}
        {error && <p role="alert" className="flex-replay-error">{error}</p>}
      </div>
    </div>
    {replay && <>
      {replay.geometry_mode === "toolpath_occupancy" && <p className="flex-replay-model-note">
        <strong>Toolpath-derived FEA.</strong> Reconstructed material changes the stiffness and stress
        calculation. The surface shows the finite-element mesh, not individual extrusion roads.
        The model does not predict a break load.
      </p>}
      <details className="flex-replay-model-note">
        <summary>Simulation inputs and provenance</summary>
        {replay.model_evidence ? <>
          <p>Material source: {replay.model_evidence.source}</p>
          <p>Longitudinal elastic input: flat E₁ = {number.format(replay.model_evidence.elastic_constants.e1_mpa / 1000)} GPa;
            upright E₃ = {number.format(replay.model_evidence.elastic_constants.e3_mpa / 1000)} GPa.
            These are model inputs, not measured flexural modulus.</p>
          <p>CalculiX {replay.model_evidence.calculix_version}
            {replay.model_evidence.voxel_mm !== undefined && <> · voxel size {number.format(replay.model_evidence.voxel_mm)} mm
              · finite-element cell size {number.format(replay.model_evidence.fe_cell_edges_mm!)} mm</>}.</p>
          {replay.model_evidence.gcode_sha256 && <p>Original G-code SHA-256:
            {directions.map((key) => <span key={key} style={{display: "block", overflowWrap: "anywhere"}}>{labels[key]}: <code>{replay.model_evidence?.gcode_sha256?.[key]}</code></span>)}</p>}
        </> : <p>This older replay does not contain its material inputs. Check the original request and simulation summary before comparing it with another run.</p>}
      </details>
      {chord && <p className="flex-replay-model-note"><strong>Nominal SOP chord:</strong>{" "}
        {number.format(chord.lower)} to {number.format(chord.upper)} mm (0.05% to 0.25% nominal strain).{" "}
        {chord.coverage === "full" ? "The solved displacement covers that window." : chord.coverage === "partial"
          ? "This replay ends at " + number.format(replay.reference_deflection_mm) + " mm and only covers part of that window."
          : "This replay does not reach into that window."}{" "}
        Check actual specimen geometry and compatible displacement measurements before comparing to lab data.
      </p>}
      <div className="flex-replay-controls">
        <button type="button" className="button button-primary" onClick={togglePlayback}>
          {playing ? "Pause" : ratio >= 1 ? "Play again" : ratio > 0 ? "Resume" : "Play"}
        </button>
        <label className="flex-replay-speed">Playback speed
          <select value={speed} onChange={(event) => setSpeed(Number(event.currentTarget.value))}>
            <option value="0.5">0.5×</option>
            <option value="1">1×</option>
            <option value="2">2×</option>
          </select>
        </label>
        <label className="flex-replay-speed">Compare at
          <select value={control} onChange={(event) => {
            setPlaying(false);
            setControl(event.currentTarget.value === "force" ? "force" : "displacement");
            updateRatio(0);
          }}>
            <option value="displacement">Equal displacement</option>
            <option value="force">Equal load</option>
          </select>
        </label>
        <label htmlFor="flex-replay-displacement">{label}</label>
        <input id="flex-replay-displacement" type="range" min="0" max={control === "force" ? 1000 : range} step={control === "force" ? 1 : range / 1000}
          value={control === "force" ? Math.round(ratio * 1000) : ratio * range}
          aria-valuetext={number.format(ratio * range) + " " + unit}
          onChange={(event) => {
            setPlaying(false);
            updateRatio(Number(event.currentTarget.value) / (control === "force" ? 1000 : range));
          }} />
        <output htmlFor="flex-replay-displacement">{number.format(ratio * range)} {unit}</output>
        <button type="button" className="button button-secondary" onClick={() => setResetRevision((previous) => previous + 1)}>Reset cameras</button>
      </div>
      <fieldset className="flex-replay-overlays">
        <legend>Surface overlays</legend>
        <label><input type="checkbox" checked={showStress} onChange={(event) => setShowStress(event.currentTarget.checked)} /> Stress map</label>
        <label><input type="checkbox" checked={showLayers} onChange={(event) => setShowLayers(event.currentTarget.checked)} /> Layer guides</label>
      </fieldset>
      <div className="flex-replay-pair">
        {directions.map((direction) => {
          const entry = replay.cases[direction];
          const frame = deformationRatio(replay, direction, ratio, control);
          return <article className="flex-replay-card" key={direction}>
            <h3>{labels[direction]}</h3>
            {unavailable[direction] ? <p className="flex-replay-fallback" role="status">WebGL2 is unavailable. The predicted force and stiffness are still shown.</p> :
              <Suspense fallback={<p className="flex-replay-fallback" role="status">Preparing the model…</p>}>
                <FlexureReplayScene entry={entry} geometry={replay.geometry} deflection={replay.reference_deflection_mm} ratio={frame}
                  resetRevision={resetRevision} label={labels[direction]} limit={limit}
                  direction={direction} showStress={showStress} showLayers={showLayers}
                  onUnavailable={() => setUnavailable((previous) => ({ ...previous, [direction]: true }))} />
              </Suspense>}
            <dl>
              <div><dt>Predicted reaction</dt><dd>{number.format(replayForce(entry, frame))} N</dd></div>
              <div><dt>Nose deflection</dt><dd>{number.format(frame * replay.reference_deflection_mm)} mm</dd></div>
              <div><dt>Elastic stiffness</dt><dd>{number.format(entry.reference_force_n / replay.reference_deflection_mm)} N/mm</dd></div>
            </dl>
          </article>;
        })}
      </div>
      <div className="flex-replay-details">
        <div>
          {showStress ? <><p>Signed longitudinal stress <strong>σₓₓ (MPa)</strong>, on one fixed scale for both specimens and all frames.</p>
          <div className="flex-replay-scale" aria-hidden="true" />
          <div className="flex-replay-scale-labels"><span>−{number.format(limit)} compression</span><span>0</span><span>+{number.format(limit)} tension</span></div></> : <p>Stress map off. Teal is flat; amber is upright. Motion and predicted reactions are unchanged.</p>}
          {showLayers && <p>Illustrative layer lines at {number.format(ILLUSTRATIVE_LAYER_SPACING_MM)} mm spacing, not actual layer height or G-code: stacked through the thickness for flat, and along the length for upright.</p>}
          <p>Support span: {number.format(replay.geometry.span_mm)} mm. Rotate and zoom each model to inspect it. The rollers are placeholders; the geometry is shown at actual displacement scale. Playback speed is for inspection and does not represent test speed.</p>
          {control === "force" && <p>Shared load stops at the smaller of the two modeled loads. Neither specimen is extrapolated.</p>}
          <p><strong>Model boundary:</strong> This is a linear-elastic simulation, not a measurement, strength qualification, contact-stress calculation, or fracture prediction.</p>
        </div>
        <ForceChart replay={replay} ratio={ratio} control={control} />
      </div>
    </>}
  </section>;
}
