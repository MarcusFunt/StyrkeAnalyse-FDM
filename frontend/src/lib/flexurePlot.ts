import type { EChartsOption } from "echarts";
import { numberLabel, sourceLabel, type FlexurePoint, type FlexureResult } from "./flexure";

type Axis = "deflection_mm" | "time_s";
type RowMark = { label: string; row: number; color: string };
type PlotPoint = [number | null, number | null, number, number | null, number | null, string];

export function evidenceMarks(result: FlexureResult): RowMark[] {
  const marks: RowMark[] = [];
  function add(metric: string, label: string, color: string) {
    for (const row of result.metrics[metric]?.rows ?? []) marks.push({ row, label, color });
  }
  add("peak_force_n", "Observed peak", "#196767");
  add("break_force_n", "Documented break", "#a83330");
  add("conventional_force_n", "Conventional deflection evidence", "#845606");
  add("modulus_mpa", "Modulus chord evidence", "#7056a1");
  if (!result.metrics.modulus_mpa?.rows.length) add("slope_n_per_mm", "Stiffness chord evidence", "#7056a1");
  return marks;
}

export function windowLabel(result: FlexureResult, row: number): string {
  return row >= result.metadata.window.loading_start_row && row <= result.metadata.window.loading_end_row
    ? "Loading window" : "Outside loading window";
}

export function plotAxis(points: FlexurePoint[]): Axis {
  return points.some((point) => point.deflection_mm !== null && point.force_n !== null) ? "deflection_mm" : "time_s";
}

/** Preserve extrema, evidence rows and discontinuities in acquisition order. */
export function sampleTrace(points: FlexurePoint[], axis: Axis, keep: Set<number>, budget: number): FlexurePoint[] {
  if (points.length <= budget) return points;
  const selected = new Set([0, points.length - 1]);
  const stride = Math.ceil(points.length / Math.max(1, Math.floor(budget / 4)));
  const usable = (point: FlexurePoint) => point[axis] !== null && point.force_n !== null;
  for (let begin = 0; begin < points.length; begin += stride) {
    const end = Math.min(points.length, begin + stride);
    let min: number | undefined;
    let max: number | undefined;
    let gap: number | undefined;
    for (let index = begin; index < end; index++) {
      const point = points[index];
      if (keep.has(point.row)) selected.add(index);
      if (!usable(point)) {
        gap ??= index;
        continue;
      }
      if (min === undefined || point.force_n! < points[min].force_n!) min = index;
      if (max === undefined || point.force_n! > points[max].force_n!) max = index;
    }
    if (min !== undefined) selected.add(min);
    if (max !== undefined) selected.add(max);
    if (gap !== undefined) selected.add(gap);
  }

  const sorted = [...selected].sort((a, b) => a - b);
  const sampled: FlexurePoint[] = [];
  let previous = -1;
  for (const index of sorted) {
    // Keep an actual gap row between two retained valid samples, even if a different
    // gap in the same bucket was retained first.
    if (previous >= 0 && usable(points[previous]) && usable(points[index])) {
      for (let between = previous + 1; between < index; between++) {
        if (!usable(points[between])) { sampled.push(points[between]); break; }
      }
    }
    sampled.push(points[index]);
    previous = index;
  }
  return sampled;
}

export function buildFlexurePlot(result: FlexureResult, fullTrace: boolean) {
  const { loading_start_row: start, loading_end_row: end } = result.metadata.window;
  const partitions = {
    before: fullTrace ? result.trace.filter((point) => point.row < start) : [],
    loading: result.trace.filter((point) => point.row >= start && point.row <= end),
    after: fullTrace ? result.trace.filter((point) => point.row > end) : [],
  };
  const points = fullTrace ? result.trace : partitions.loading;
  const axis = plotAxis(partitions.loading);
  const marks = evidenceMarks(result);
  const keep = new Set(marks.map((mark) => mark.row));
  const sampled = {
    before: sampleTrace(partitions.before, axis, keep, 500),
    loading: sampleTrace(partitions.loading, axis, keep, 2200),
    after: sampleTrace(partitions.after, axis, keep, 500),
  };
  const displayedCount = sampled.before.length + sampled.loading.length + sampled.after.length;
  const rowMap = new Map<number, FlexurePoint>();
  for (const point of points) if (keep.has(point.row)) rowMap.set(point.row, point);
  const pointValue = (point: FlexurePoint): PlotPoint =>
    [point[axis], point.force_n, point.row, point.time_s, point.deflection_mm, windowLabel(result, point.row)];
  const line = (name: string, section: FlexurePoint[], color: string, outside: boolean) => ({
    type: "line" as const, name, data: section.map(pointValue), encode: { x: 0, y: 1 },
    itemStyle: { color },
    lineStyle: { color, type: outside ? "dashed" as const : "solid" as const, width: 2 },
    showSymbol: outside || section.length <= 20, symbolSize: outside ? 5 : 3, connectNulls: false,
  });
  const option: EChartsOption = {
    animation: false,
    title: {
      text: result.metadata.specimen_id + " · " + sourceLabel(result.metadata.source_origin),
      subtext: fullTrace ? "Full trace · solid: loading window · dashed: outside" : "Loading window · source rows " + start + "–" + end,
      left: "center", top: 3, textStyle: { fontSize: 13 }, subtextStyle: { fontSize: 11 },
    },
    tooltip: {
      trigger: "item", renderMode: "richText",
      formatter: (entry) => {
        const item = Array.isArray(entry) ? entry[0] : entry;
        const value = item?.value as PlotPoint | undefined;
        if (!value) return "";
        return [
          item.seriesName, "Source row " + value[2] + " · " + value[5],
          "Force " + numberLabel(value[1]) + " N · Time " + numberLabel(value[3]) + " s",
          "Deflection " + numberLabel(value[4]) + " mm",
        ].join("\n");
      },
    },
    grid: { left: 67, right: 24, top: 57, bottom: 62 },
    dataZoom: [{ type: "inside", filterMode: "none" }, { type: "slider", bottom: 3, height: 14, filterMode: "none" }],
    xAxis: { type: "value", scale: true, name: axis === "deflection_mm" ? "Deflection (mm)" : "Time (s)", nameLocation: "middle", nameGap: 26 },
    yAxis: { type: "value", scale: true, name: "Force (N)", nameLocation: "middle", nameGap: 49 },
    series: [
      line("Loading window", sampled.loading, "#196767", false),
      line("Before loading", sampled.before, "#647681", true),
      line("After loading", sampled.after, "#647681", true),
      ...[...new Set(marks.map((mark) => mark.label))].map((label) => {
        const relevant = marks.filter((mark) => mark.label === label);
        const data = relevant.flatMap((mark) => {
          const point = rowMap.get(mark.row);
          return point ? [pointValue(point)] : [];
        });
        return {
          type: "scatter" as const, name: label, data, encode: { x: 0, y: 1 },
          symbol: "diamond", symbolSize: 10, itemStyle: { color: relevant[0].color },
        };
      }),
    ],
  };
  return { option, points, axis, displayedCount, marks, hasPlottablePoints: points.some((point) => point[axis] !== null && point.force_n !== null) };
}
