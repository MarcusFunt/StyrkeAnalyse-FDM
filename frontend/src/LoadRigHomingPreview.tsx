import { useEffect, useState } from "react";
import { advanceHoming, insertSpecimen, newHoming, simulateObservation, stageName,
  stopHoming, validClearance, type HomingState, type Scenario } from "./loadRigHomingModel";

const scenarios: Record<Scenario,string> = {
  normal:"Normal workflow", "open-at-start":"Endstop already open", "never-hits":"Endstop never trips",
  "never-releases":"Endstop never releases", "no-specimen":"No specimen/contact", "bad-calibration":"Failed reference load",
  "missing-load":"Stale load cell", overload:"Force overshoot", "wrong-direction":"Wrong travel direction",
  "encoder-lost":"Position lost", "missed-step":"Missed motor step", "encoder-spike":"One bad shaft-angle sample", "unbalanced-contact":"Unbalanced contact",
};

export default function LoadRigHomingPreview() {
  const [clearance,setClearance] = useState("8");
  const [scenario,setScenario] = useState<Scenario>("normal");
  const [model,setModel] = useState<HomingState|null>(null);
  const phase=model?.phase;
  const running=phase!==undefined && phase!=="parked" && phase!=="done" && phase!=="fault";
  const active=running || phase==="parked";
  const mm = clearance.trim() ? Number(clearance) : NaN;
  useEffect(()=>{
    if (!running) return;
    const timer=window.setInterval(()=>{
      setModel(current=>{
        if (!current) return current;
        let next=current;
        for(let i=0;i<8;i++){
          if (next.phase==="done" || next.phase==="fault" || next.phase==="parked") break;
          next=advanceHoming(next,simulateObservation(next,scenario));
        }
        return next;
      });
    },60);
    return ()=>window.clearInterval(timer);
  },[running,scenario]);
  return <div className="loadrig-homing-preview">
    <p className="loadrig-warning">Simulation only. This preview sends nothing to the Black Pill, even if USB is connected. Values are virtual, not machine limits or experiment data.</p>
    <div className="loadrig-control-grid">
      <label className="loadrig-field">Simulated insertion clearance (mm) <input type="number" min="3" max="15" step="0.5" value={clearance}
        disabled={active} onChange={e=>setClearance(e.target.value)}/></label>
      <label className="loadrig-field">Simulation scenario <select value={scenario} disabled={active} onChange={e=>setScenario(e.target.value as Scenario)}>
        {Object.entries(scenarios).map(([key,title])=><option key={key} value={key}>{title}</option>)}
      </select></label>
    </div>
    <div className="loadrig-actions">
      <button type="button" className="button button-primary" disabled={active || !validClearance(mm)}
        onClick={()=>setModel(newHoming(mm,simulateObservation(null,scenario)))}>Run simulated startup and unloaded home</button>
      <button type="button" className="button button-secondary" disabled={phase!=="parked"}
        onClick={()=>setModel(s=>s && insertSpecimen(s))}>Simulate specimen insertion and verify contact</button>
      <button type="button" className="button button-danger" disabled={!active}
        onClick={()=>setModel(s=>s && stopHoming(s))}>Stop simulation</button>
    </div>
    {model && <>
      <p role="status">{stageName[model.phase]}</p>
      {model.reason && <p className="loadrig-error" role="alert">{model.reason}</p>}
      <p>Virtual position {model.previous.pos.toFixed(2)} mm · lower switch {model.previous.limitOpen ? "open" : "closed"}
        {model.force ? ` · reactions ${model.force[0].toFixed(2)} / ${model.force[1].toFixed(2)} N` : ""}</p>
      <ol aria-label="Dry-run stage history">{model.log.map((entry,i)=><li key={i}>{entry}</li>)}</ol>
    </>}
  </div>;
}
