import { init, use } from "echarts/core";
import { LineChart, ScatterChart } from "echarts/charts";
import { GridComponent, LegendComponent, TitleComponent } from "echarts/components";
import { SVGRenderer } from "echarts/renderers";
import { displacementNames, sourceLabel, type FlexureRun } from "./flexure";
import { type buildFlexurePlot } from "./flexurePlot";

use([LineChart, ScatterChart, GridComponent, TitleComponent, LegendComponent, SVGRenderer]);

export function buildFlexureFigure(run: FlexureRun, plot: ReturnType<typeof buildFlexurePlot>, fullTrace: boolean) {
  const { metadata } = run.result;
  const { loading_start_row: start, loading_end_row: end, max_gap_s: maxGap } = metadata.window;
  const bounded = (value: string, maximum: number) => {
    const clean = value.replace(/[\u0000-\u001f\u007f\ufffe\uffff]/g, " ").trim();
    return clean.length <= maximum ? clean : clean.slice(0, maximum - 1) + "…";
  };
  const connected = Number.isFinite(maxGap) && maxGap > 0;
  const window = fullTrace
    ? (connected ? "Full trace · solid: loading · dashed: outside loading" : "Full trace · teal: loading · grey: outside loading")
    : "Loading window · source rows " + start + "–" + end;
  const channel = plot.axis === "deflection_mm"
    ? " · " + (displacementNames[metadata.machine.displacement_method] ?? "Deflection") : "";
  const sampling = plot.displayedCount < plot.points.length
    ? "Display samples: " + plot.displayedCount + " of " + plot.points.length + " rows"
    : "Displayed trace rows: " + plot.points.length;
  const caveats = [
    sampling,
    connected ? undefined : "No recorded gap limit; points are not connected",
    run.result.exclusion_reason ? "Excluded from analysis" : undefined,
  ].filter(Boolean).join("  ·  ");
  const series = Array.isArray(plot.option.series) ? plot.option.series : [];
  const evidence = series.flatMap((entry) => {
    if (entry.type !== "scatter" || entry.symbol !== "diamond" || typeof entry.name !== "string"
      || !Array.isArray(entry.data)
      || !entry.data.some((point) => Array.isArray(point) && typeof point[0] === "number" && typeof point[1] === "number")) return [];
    return [entry.name];
  });
  const doc = init(null, null, { renderer: "svg", ssr: true, width: 940, height: 500, locale: "EN" });
  try {
    doc.setOption({
      backgroundColor: "#ffffff",
      animation: false,
      title: [
        { text: bounded(metadata.specimen_id, 56) + " · " + sourceLabel(metadata.source_origin), subtext: window + channel,
          left: "center", top: 14, textStyle: { fontSize: 20, color: "#162d37" },
          subtextStyle: { fontSize: 13, color: "#435961" } },
        { text: caveats, subtext: "Run " + bounded(run.id, 54) + "  ·  Raw SHA-256 " + bounded(run.result.raw_sha256 || "not recorded", 64),
          left: 24, bottom: 8, itemGap: 5, textStyle: { fontSize: 12, fontWeight: "normal", color: "#435961" },
          subtextStyle: { fontSize: 11, color: "#435961" } },
      ],
      legend: evidence.length ? { data: evidence, bottom: 57, left: "center", selectedMode: false,
        itemWidth: 13, textStyle: { fontSize: 12 } } : undefined,
      grid: { left: 96, right: 38, top: 79, bottom: evidence.length ? 128 : 105 },
      xAxis: { type: "value", scale: true, name: plot.axis === "deflection_mm" ? "Deflection (mm)" : "Time (s)",
        nameLocation: "middle", nameGap: 31, nameTextStyle: { fontSize: 14, fontWeight: "bold" } },
      yAxis: { type: "value", scale: true, name: "Force (N)", nameLocation: "middle", nameGap: 59,
        nameTextStyle: { fontSize: 14, fontWeight: "bold" } },
      series,
    });
    return doc.renderToSVGString();
  } finally {
    doc.dispose();
  }
}
