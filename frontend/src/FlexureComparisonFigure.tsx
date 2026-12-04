import { useId, useRef, useState } from "react";
import { metricLabels, numberLabel, sourceLabel } from "./lib/flexure";
import { matchedFigureSetups } from "./lib/flexureComparisonFigure";
import type { ComparisonSnapshot } from "./lib/flexureComparisonReport";

const orientations = ["flat", "upright"] as const;
const axisFormatter = new Intl.NumberFormat("en-GB", { maximumSignificantDigits: 9 });

export default function FlexureComparisonFigure({ snapshot, metric }: { snapshot: ComparisonSnapshot; metric: string }) {
  const heading = useId();
  const description = useId();
  const svgRef = useRef<SVGSVGElement>(null);
  const [picked, setPicked] = useState("");
  const setups = matchedFigureSetups(snapshot, metric);
  const current = setups.find(({ key }) => key === picked) ?? setups[0];
  if (!current) return null;
  const { selection } = snapshot;
  const { unit, upright_minus_flat: difference } = current.contrast;
  const label = metricLabels[metric] ?? metric.replaceAll("_", " ");
  const safe = (value: string, limit: number) => value.length > limit ? value.slice(0, limit - 1) + "…" : value;
  const numericValues = orientations.flatMap((orientation) => current[orientation].specimens.map(({ value }) => value));
  const min = Math.min(...numericValues);
  const max = Math.max(...numericValues);
  const range = max - min;
  // When specimens all coincide, centre them in a nonzero, unit-preserving interval.
  const pad = range > 0 ? Math.max(range * 0.14, Math.abs(min) * 1e-12) : Math.max(Math.abs(min) * 0.06, 0.001);
  const lower = min - pad, upper = max + pad;
  const rawStep = (upper - lower) / 5;
  const magnitude = 10 ** Math.floor(Math.log10(rawStep));
  const step = ([1, 2, 2.5, 5, 10].find((candidate) => candidate * magnitude >= rawStep) ?? 10) * magnitude;
  const first = Math.floor(lower / step), last = Math.ceil(upper / step);
  const x = (n: number) => 144 + (n / step - first) / (last - first) * 548;
  const sign = difference > 0 ? "+" : "";
  const axis = Array.from({ length: last - first + 1 }, (_, i) => (first + i) * step);
  function download() {
    if (!svgRef.current) return;
    const source = new XMLSerializer().serializeToString(svgRef.current);
    const href = URL.createObjectURL(new Blob([source], { type: "image/svg+xml" }));
    const anchor = document.createElement("a");
    anchor.download = ("flexure-" + selection.campaign + "-" + metric + "-" + current.id).replace(/[^a-zA-Z0-9._-]+/g, "-") + ".svg";
    anchor.href = href;
    anchor.click();
    window.setTimeout(() => URL.revokeObjectURL(href), 1000);
  }
  return <section className="flex-section" aria-label="Matched specimen plot">
    {setups.length > 1 && <label className="field"><span>Plot recorded setup</span>
      <select value={current.key} onChange={(event) => setPicked(event.currentTarget.value)}>
        {setups.map((setup) => <option key={setup.key} value={setup.key}>{setup.id} · {String(setup.contrast.span_mm ?? "—")} mm span · {String(setup.contrast.fixture_id ?? "fixture unrecorded")}</option>)}
      </select>
    </label>}
    <div className="flex-comparison-figure flex-scroller" role="region" aria-label="Specimen plot, scroll if needed" tabIndex={0}>
      <svg ref={svgRef} xmlns="http://www.w3.org/2000/svg" width="760" height="340" viewBox="0 0 760 340" role="img" aria-labelledby={heading + " " + description} fontFamily="system-ui, sans-serif">
        <title id={heading}>{label}: flat and upright specimens</title>
        <desc id={description}>Eligible specimen values and group means in {current.id}. Upright mean less flat mean: {sign}{numberLabel(difference)} {unit}. Exact values follow in the table.</desc>
        <rect width="760" height="340" fill="#ffffff" />
        <text x="24" y="33" fontWeight="700" fontSize="20" fill="#14333d">{safe(label, 60)} · {current.id}</text>
        <text x="24" y="57" fontSize="12" fill="#40545e">{sourceLabel(selection.origin)} · campaign {safe(selection.campaign, 62)}</text>
        <text x="736" y="33" textAnchor="end" fontSize="13" fill="#254652">{sign}{numberLabel(difference)} {unit} (upright − flat)</text>
        {axis.map((value, i) => <g key={i}>
          <line x1={x(value)} x2={x(value)} y1="75" y2="240" stroke="#d4dfe2" />
          <text x={x(value)} y="259" textAnchor="middle" fontSize="11" fill="#324852">{axisFormatter.format(value)}</text>
        </g>)}
        <line x1="144" x2="692" y1="240" y2="240" stroke="#61757e" />
        {orientations.map((orientation, i) => {
          const y = 110 + i * 87;
          const color = i === 0 ? "#176d68" : "#965019";
          const entry = current[orientation];
          const lanes = new Map<number, number>();
          const mx = x(entry.mean), my = y + 33;
          return <g key={orientation}>
            <text x="24" y={y + 3} fontSize="15" fontWeight="700" fill={color}>{i === 0 ? "Flat" : "Upright"}</text>
            <text x="24" y={y + 23} fontSize="11" fill="#40545e">{entry.specimens.length} shown · {entry.withheld} withheld</text>
            <line x1="144" x2="692" y1={y} y2={y} stroke="#d4dfe2" />
            {entry.specimens.map(({ id, value }) => {
              const px = x(value);
              const bin = Math.floor(px / 12);
              const slot = lanes.get(bin) ?? 0;
              lanes.set(bin, slot + 1);
              return <circle key={id} cx={px} cy={y + [0, -10, 10, -20, 20][slot % 5]} r="4.3" fill={color} fillOpacity=".87">
                <title>{id}: {axisFormatter.format(value)} {unit}</title>
              </circle>;
            })}
            <path d={`M${mx} ${my - 6} l6 6 -6 6 -6 -6 Z`} fill="#fff" strokeWidth="2" stroke={color}>
              <title>Mean: {axisFormatter.format(entry.mean)} {unit}</title>
            </path>
          </g>;
        })}
        <text x="418" y="281" textAnchor="middle" fontSize="13" fontWeight="700" fill="#254652">{unit}</text>
        <circle cx="29" cy="298" r="4" fill="#40545e" /><text x="42" y="302" fontSize="11" fill="#40545e">Eligible specimen (nearby points can overlap)</text>
        <path d="M288 292 l6 6 -6 6 -6 -6 Z" fill="white" stroke="#40545e" /><text x="302" y="302" fontSize="11" fill="#40545e">Group mean</text>
        <text x="24" y="324" fontSize="11" fill="#40545e">Pair evidence: {safe(selection.evidence, 70)} · see the comparison report for record details</text>
      </svg>
    </div>
    <p>One recorded setup only. Withheld specimens are listed below, not plotted. The comparison report records the full setup and run provenance.</p>
    <button className="button button-secondary" onClick={download}>Download matched figure (SVG)</button>
  </section>;
}
