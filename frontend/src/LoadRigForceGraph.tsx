import { useId, useMemo } from "react";
import { MAX_PAIR_SKEW_MS, alignedForceTrend, pairedForces, type Channel, type DeviceSample, type Profile } from "./flexureDeviceModel";

export const FORCE_PLOT_MS = 30_000;
export const FORCE_PLOT_LIMIT = 1800;
export type ForcePlotFrame = { elapsedMs:number; sample:DeviceSample; breakBefore:boolean };
const series = [
  { key:"left", label:"Left support", color:"#235aa6", dash:"" },
  { key:"right", label:"Right support", color:"#9a4119", dash:"7 4" },
  { key:"total", label:"Total (left + right)", color:"#146451", dash:"" },
] as const;
const format = (value: number) => value.toLocaleString("en-GB",{maximumSignificantDigits:3});

export default function LoadRigForceGraph({frames, calibrations, zero, fresh}: {
  frames: ForcePlotFrame[]; calibrations: Profile["calibrations"]; zero: Record<Channel,number|null>; fresh:boolean;
}) {
  const title = useId();
  const points = useMemo(() => frames.map(frame => ({ ...frame,
    ...pairedForces(frame.sample,calibrations,zero,MAX_PAIR_SKEW_MS) })),[frames,calibrations,zero.left,zero.right]);
  const last = points.at(-1);
  const trend = useMemo(() => alignedForceTrend(frames,calibrations,zero),[frames,calibrations,zero.left,zero.right]);
  let min = 0, max = 0, hasForce = false;
  for (const point of points) for (const {key} of series) {
    const n = point[key];
    if (n !== null) { hasForce = true; min = Math.min(min,n); max = Math.max(max,n); }
  }
  for (const p of trend.points) { min=Math.min(min,p.forceN); max=Math.max(max,p.forceN); }
  const pad = Math.max(0.1,(max-min)*.09);
  min -= pad; max += pad;
  const x = (ms: number) => 77 + 427*(1 + (ms - (last?.elapsedMs ?? 0))/FORCE_PLOT_MS);
  const y = (n: number) => 153 - 136*(n-min)/(max-min);
  const trendPath=trend.points.map((p,i) => {
    const before=trend.points[i-1];
    const join=before?.segment===p.segment && ((p.leftIndex-before.leftIndex)>>>0)===1 && p.elapsedMs-before.elapsedMs<=125;
    return (join?"L":"M")+x(p.elapsedMs).toFixed(2)+" "+y(p.forceN).toFixed(2);
  }).join(" ");
  const label = (n:number|null|undefined) => n == null ? "—" : n.toFixed(2) + " N";

  return <section className="loadrig-force-plot" aria-labelledby={title}>
    <h3 id={title}>Live load-cell force</h3>
    <p>Draft force in newtons · last 30 seconds · monitor only</p>
    <ul className="loadrig-force-legend" aria-label="Latest force by trace">
      {series.map(({key,label:name,color,dash}) => <li key={key}>
        <svg aria-hidden="true" width="25" height="10"><line x1="1" x2="24" y1="5" y2="5" stroke={color} strokeWidth={key==="total"?4:3} strokeDasharray={dash}/></svg>
        <span>{name}</span><strong>{label(fresh ? last?.[key] : null)}</strong>
      </li>)}
      <li><svg aria-hidden="true" width="25" height="10"><line x1="1" x2="24" y1="5" y2="5" stroke="#67418d" strokeWidth="3" strokeDasharray="3 4"/></svg>
        <span>Aligned trend</span><strong>{label(fresh ? trend.latest?.forceN : null)}</strong>
      </li>
    </ul>
    {!calibrations.left && !calibrations.right && <p>Confirm both sensor channels and calibrate to plot force in newtons.</p>}
    {!fresh && hasForce && <p>Sensor stream unavailable. The chart shows the last received history, not live force.</p>}
    {hasForce && <svg viewBox="0 0 520 185" className="loadrig-force-svg" role="img"
      aria-label="Rolling force traces for left support, right support their paired total, and a delayed aligned trend">
      {[min,0,max].filter((n,i,a)=>a.findIndex(v=>Math.abs(y(v)-y(n))<15)===i).map(n =>
        <g key={n}><line x1="77" x2="504" y1={y(n)} y2={y(n)}/>
          <text x="66" y={y(n)} textAnchor="end" dominantBaseline="middle">{format(n)}</text></g>)}
      {[0,15,30].map(seconds => {
        const px = x((last?.elapsedMs ?? 0)-(30-seconds)*1000);
        return <g key={seconds}><line x1={px} x2={px} y1="17" y2="153"/>
          <text x={px} y="176" textAnchor={seconds === 30 ? "end" : "middle"}>{seconds === 30 ? "Now" : (seconds-30)+" s"}</text></g>;
      })}
      {series.map(({key,color,dash}) => {
        let open = false;
        const path = points.map(point => {
          const n = point[key];
          if (n === null) { open = false; return ""; }
          const command = open && !point.breakBefore ? "L" : "M";
          open = true;
          return command + x(point.elapsedMs).toFixed(2) + " " + y(n).toFixed(2);
        }).join(" ");
        const end = last?.[key];
        return <g key={key}><path d={path} fill="none" stroke={color} strokeWidth={key==="total"?3.7:2.6} strokeDasharray={dash}/>
          {last && end != null && <circle cx={x(last.elapsedMs)} cy={y(end)} r="3" fill={color}/>}</g>;
      })}
      <path d={trendPath} fill="none" stroke="#67418d" strokeWidth="2.6" strokeDasharray="3 4"/>
      {trend.latest && <circle cx={x(trend.latest.elapsedMs)} cy={y(trend.latest.forceN)} r="3" fill="#67418d"/>}
    </svg>}
    <p>Total is blank if either reading is invalid, the pair is more than {MAX_PAIR_SKEW_MS} ms apart or neither cell has a new reading. The dotted aligned trend is delayed and interpolated across closely spaced readings. Neither trace establishes a true fracture peak.</p>
  </section>;
}
