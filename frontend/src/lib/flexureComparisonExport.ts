import { explainReason, metricLabels, numberLabel, sourceLabel, type FlexureRunSummary, type Origin } from "./flexure";

export type ComparisonSpecimen = Record<string, unknown> & {
  specimen_id: string; configuration_id: string; processing_id: string; metric: string;
  value: number | null; unit: string; eligible: boolean; reason: string | null; exclusion_reason: string | null;
  raw_sha256?: string; raw_run_id?: string; reducer_version?: string; source_rows?: number[];
};

export type ComparisonGroup = Record<string, unknown> & {
  configuration_id: string; orientation: string; metric: string; n_specimens: number; n_valid: number;
  mean: number | null; sample_sd: number | null; unit: string;
};

export type ComparisonSource = { run_id: string; spec_sha256: string; result_sha256: string };
export interface Comparison {
  setup_fields: string[];
  specimen_metrics: ComparisonSpecimen[];
  groups: ComparisonGroup[];
  contrasts: Array<Record<string, unknown> & { metric: string; upright_minus_flat: number; unit: string }>;
  unmatched_comparisons: Array<Record<string, unknown> & { reason: string }>;
  run_sources?: Record<string, ComparisonSource>;
}

export type ComparisonSelection = {
  campaign_id: string; flat_configuration_id: string; upright_configuration_id: string;
  evidence_id: string; source_origin: Origin; included: FlexureRunSummary[]; excluded: FlexureRunSummary[];
};

const escape = (value: unknown) => String(value ?? "Not recorded")
  .replace(/[\x00-\x08\x0B\x0C\x0E-\x1F]/g, "")
  .replace(/[&<>"']/g, (character) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
  })[character]!);
const finite = (n: unknown): n is number => typeof n === "number" && Number.isFinite(n);
const unitNames: Record<string, string> = { rate_mm_min: "Test rate (mm/min)", span_mm: "Support span (mm)" };
const fieldName = (field: string) => unitNames[field] ?? field.replaceAll("_", " ");
const conditions = (fields: string[], entry: Record<string, unknown>) =>
  fields.map((field) => `${fieldName(field)}: ${String(entry[field] ?? "not recorded")}`).join(" · ");

export function makeComparisonExport(report: Comparison, selection: ComparisonSelection, metric: string) {
  const sources = report.run_sources ?? {};
  const runById = new Map(selection.included.map((run) => [run.id, run]));
  const specimens: Array<ComparisonSpecimen & { run: ComparisonSource | null; source_filename: string | null }> =
    report.specimen_metrics.map((row) => {
      // The CLI's relative evidence directory does not exist in a browser export.
      const { bundle: _cliPath, ...metrics } = row;
      const source = sources[row.processing_id];
      const verifiedSource = source && runById.has(source.run_id) ? source : null;
      return {
        ...metrics,
        run: verifiedSource,
        source_filename: verifiedSource ? runById.get(verifiedSource.run_id)?.source_filename ?? null : null,
      };
    });
  const selectedSpecimens = specimens.filter((row) => row.metric === metric);
  const groups = report.groups.filter((group) => group.metric === metric);
  const contrasts = report.contrasts.filter((contrast) => contrast.metric === metric);
  const exportWarning = "Descriptive comparison only. Points are eligible individual specimens; diamonds are group means. Withheld values are not plotted. Peak validation records are operator-attested and require independent review.";
  const title = metricLabels[metric] ?? metric;
  const origin = sourceLabel(selection.source_origin);
  // List submitted and omitted run IDs independently of the server's specimen rows.
  const relevantSummary = (run: FlexureRunSummary) => ({
    run_id: run.id, specimen_id: run.specimen_id ?? null, specimen_record_id: run.specimen_record_id ?? null,
    configuration_id: run.configuration_id ?? null, orientation: run.orientation ?? null,
    source_filename: run.source_filename ?? null, source_origin: run.source_origin ?? null,
    campaign_id: run.campaign_id ?? null, print_run_id: run.print_run_id ?? null,
    width_mm: run.width_mm ?? null, depth_mm: run.depth_mm ?? null, span_mm: run.span_mm ?? null,
    rate_mm_min: run.rate_mm_min ?? null, source_record_id: run.source_record_id ?? null,
  });
  const { included, excluded, ...declaration } = selection;
  const manifest = {
    format: "fdm-flexure-orientation-comparison", schema_version: 1, selected_metric: metric, interpretation: exportWarning,
    selection: declaration, included_runs: included.map(relevantSummary),
    excluded_runs: excluded.map((run) => ({ ...relevantSummary(run), reason: "omitted_from_declared_selection" })),
    setup_fields: report.setup_fields, specimen_metrics: specimens, groups: report.groups, contrasts: report.contrasts,
    unmatched_comparisons: report.unmatched_comparisons,
  };
  const json = JSON.stringify(manifest, null, 2) + "\n";
  const plotted = groups.map((group) => ({
    group,
    rows: selectedSpecimens.filter((row) => row.eligible && finite(row.value) &&
      row.orientation === group.orientation && row.configuration_id === group.configuration_id &&
      row.unit === group.unit && report.setup_fields.every((field) => row[field] === group[field])),
  }));
  const units = [...new Set(groups.map((group) => group.unit))];
  const W = 1000, x0 = 410, x1 = 950;
  const chartContent: string[] = [];
  let y = 120;
  for (const unit of units) {
    const panels = plotted.filter((p) => p.group.unit === unit);
    const values = panels.flatMap(({ group, rows }) => [
      ...rows.map((row) => row.value), ...(group.n_valid ? [group.mean] : []),
    ]).filter(finite);
    const scale = values.reduce((max, value) => Math.max(max, Math.abs(value)), 0) || 1;
    const lo = Math.min(0, ...values.map((value) => value / scale));
    const hi = Math.max(0, ...values.map((value) => value / scale));
    const x = (n: number) => x0 + (x1 - x0) * (n / scale - lo) / (hi - lo || 1);
    chartContent.push(`<text x="24" y="${y}" font-weight="bold">${escape(title)} (${escape(unit)})</text>`);
    y += 24;
    for (const [i, panel] of panels.entries()) {
      const { group, rows } = panel;
      const label = `${group.orientation}: ${group.configuration_id}`;
      const shortLabel = label.length > 39 ? label.slice(0, 38) + "…" : label;
      chartContent.push(
        `<line x1="${x0}" x2="${x1}" y1="${y}" y2="${y}" stroke="#cbd5e1"/>`,
        `<text x="24" y="${y - 4}"><title>${escape(conditions(report.setup_fields, group))}</title>#${groups.indexOf(group) + 1} ${escape(shortLabel)}</text>`,
        `<text x="24" y="${y + 15}" font-size="12">${escape(group.n_valid)}/${escape(group.n_specimens)} eligible · ${group.n_valid < 2 ? "sample SD unavailable" : "sample SD " + escape(numberLabel(group.sample_sd))}</text>`,
        ...rows.map((row, j) => `<circle cx="${x(row.value!)}" cy="${y + ((j % 5) - 2) * 3}" r="4" fill="${i % 2 ? "#9a3412" : "#0369a1"}"><title>${escape(row.specimen_id)}: ${escape(numberLabel(row.value))} ${escape(unit)}</title></circle>`),
      );
      if (group.n_valid > 0 && finite(group.mean)) {
        const px = x(group.mean);
        chartContent.push(`<path d="M ${px} ${y - 9} l 8 9 -8 9 -8 -9 Z" fill="#ffffff" stroke="#111827" stroke-width="2"><title>Mean ${escape(numberLabel(group.mean))} ${escape(unit)}</title></path>`);
      } else {
        chartContent.push(`<text x="${x0 + 10}" y="${y - 6}" font-size="12">No eligible values</text>`);
      }
      y += 48;
    }
    if (values.length) {
      chartContent.push(`<line x1="${x0}" x2="${x1}" y1="${y - 17}" y2="${y - 17}" stroke="#64748b"/>`);
      const ticks = lo === hi ? [lo] : [lo, (lo + hi) / 2, hi];
      for (const tick of ticks) {
        const value = tick * scale;
        chartContent.push(`<text x="${x(value)}" y="${y}" text-anchor="middle" font-size="12">${escape(numberLabel(value))}</text>`);
      }
    }
    y += 36;
  }
  if (!units.length) {
    chartContent.push(`<text x="24" y="${y}">No group values available for this metric.</text>`);
    y += 36;
  }
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="${W}" height="${y}" viewBox="0 0 ${W} ${y}" role="img" aria-labelledby="figure-title figure-desc" font-family="system-ui, sans-serif" fill="#0f172a">
<rect width="${W}" height="${y}" fill="#ffffff"/>
<title id="figure-title">${escape(title)} by print orientation</title>
<desc id="figure-desc">${escape(exportWarning)}</desc>
<text x="24" y="33" font-size="24" font-weight="bold">${escape(title)} by print orientation</text>
<text x="24" y="59" font-size="14">${escape(origin)}</text>
<text x="24" y="81" font-size="12">Descriptive comparison; withheld values are not plotted.</text>
<text x="24" y="97" font-size="12">Peak validation is operator-attested and requires independent review.</text>
${chartContent.join("\n")}</svg>`;

  const row = (cells: unknown[], tags: "td" | "th" = "td") =>
    `<tr>${cells.map((cell) => `<${tags}${tags === "th" ? ' scope="col"' : ""}>${escape(cell)}</${tags}>`).join("")}</tr>`;
  const table = (labels: string[], rows: string[], empty: string) =>
    rows.length ? `<table><thead>${row(labels, "th")}</thead><tbody>${rows.join("")}</tbody></table>` : `<p>${escape(empty)}</p>`;
  const html = `<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
<title>Bending orientation comparison</title><style>body{font:15px/1.5 system-ui,sans-serif;color:#0f172a;max-width:1100px;margin:2rem auto;padding:0 1rem}table{border-collapse:collapse;width:100%;margin-bottom:1.5rem}th,td{text-align:left;vertical-align:top;padding:.45rem;border:1px solid #cbd5e1;overflow-wrap:anywhere}th{background:#e2e8f0}svg{max-width:100%;height:auto}pre{white-space:pre-wrap;overflow-wrap:anywhere}h2{margin-top:2rem}@media print{body{margin:0}tr{break-inside:avoid}}</style></head>
<body><h1>Bending orientation comparison</h1>
<p><strong>${escape(origin)}</strong> · Campaign ${escape(selection.campaign_id)} · Declared evidence: ${escape(selection.evidence_id)}</p>
<p>Flat: ${escape(selection.flat_configuration_id)} · Upright: ${escape(selection.upright_configuration_id)}. Contrasts are reported only for matched conditions. Sample SD requires at least two eligible specimens; it is not a confidence interval.</p>
<figure>${svg}<figcaption>${escape(exportWarning)}</figcaption></figure>
<h2>Group summary and matching conditions</h2>
${table(["Figure row", "Configuration", "Orientation", "Eligible / submitted", "Mean", "Sample SD", "Unit", "Conditions"],
    groups.map((g, index) => row([`#${index + 1}`, g.configuration_id, g.orientation, `${g.n_valid} / ${g.n_specimens}`, numberLabel(g.mean), g.n_valid < 2 ? "Unavailable (n < 2)" : numberLabel(g.sample_sd), g.unit, conditions(report.setup_fields, g)])), "No group values available.")}
<h2>Matched contrasts</h2>
${table(["Upright minus flat", "Unit", "Matching conditions"], contrasts.map((c) => row([numberLabel(c.upright_minus_flat), c.unit, conditions(report.setup_fields, c)])), "No eligible matched contrast for this metric.")}
${report.unmatched_comparisons.length ? `<p>Declared pair issue: ${escape(report.unmatched_comparisons.map((c) => explainReason(c.reason)).join("; "))}</p>` : ""}
<h2>Individual specimens</h2>
${table(["Specimen", "Configuration", "Value", "Unit", "Eligibility", "Peak evidence", "Run ID", "Processing ID", "Raw SHA-256"],
    selectedSpecimens.map((s) => row([s.specimen_id, s.configuration_id, numberLabel(s.value), s.unit,
      s.eligible ? "Eligible" : "Withheld: " + explainReason(s.reason || s.exclusion_reason),
      s.peak_capture_status,
      s.run?.run_id ?? "Not returned by runner; do not infer", s.processing_id, s.raw_sha256])), "No specimen values available.")}
<h2>Runs omitted by the reviewer</h2>
${table(["Specimen", "Configuration", "Run ID", "Reason"], excluded.map((s) => row([s.specimen_id, s.configuration_id, s.id, "Not selected as a primary run"])), "No candidate runs were omitted.")}
<details><summary>Evidence manifest (JSON, all metrics)</summary><pre>${escape(json)}</pre></details></body></html>\n`;
  return { html, svg, json };
}

export async function makeComparisonPng(svg: string): Promise<Blob> {
  const url = URL.createObjectURL(new Blob([svg], { type: "image/svg+xml" }));
  try {
    const image = new Image();
    image.src = url;
    await image.decode();
    const area = image.naturalWidth * image.naturalHeight;
    if (!area || Math.max(image.naturalWidth, image.naturalHeight) > 8192 || area > 16_000_000) {
      throw new Error("This figure is too large to rasterize. Download the SVG instead.");
    }
    const scale = Math.min(2, 8192 / Math.max(image.naturalWidth, image.naturalHeight), Math.sqrt(16_000_000 / area));
    const canvas = document.createElement("canvas");
    canvas.width = Math.floor(image.naturalWidth * scale);
    canvas.height = Math.floor(image.naturalHeight * scale);
    const context = canvas.getContext("2d");
    if (!context) throw new Error("PNG export is unavailable. Download the SVG instead.");
    context.scale(scale, scale);
    context.fillStyle = "#fff";
    context.fillRect(0, 0, image.naturalWidth, image.naturalHeight);
    context.drawImage(image, 0, 0);
    return await new Promise((resolve, reject) => canvas.toBlob((blob) => {
      if (blob) resolve(blob);
      else reject(new Error("PNG export failed. Download the SVG instead."));
    }, "image/png"));
  } finally {
    URL.revokeObjectURL(url);
  }
}
