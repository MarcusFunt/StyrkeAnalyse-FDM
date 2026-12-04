import type { ComparisonSnapshot } from "./flexureComparisonReport";

export function matchedFigureSetups({ report, selection }: ComparisonSnapshot, metric: string) {
  const setupKey = (row: Record<string, unknown>) => JSON.stringify(report.setup_fields.map((field) => row[field] ?? null));
  const setupIds = [...new Set(report.groups.map(setupKey))];
  const seriesKey = (row: Record<string, unknown>) => JSON.stringify([setupKey(row), row.metric, row.unit]);
  return report.contrasts.filter((contrast) => contrast.metric === metric && Number.isFinite(contrast.upright_minus_flat)).flatMap((contrast) => {
    const key = seriesKey(contrast);
    const setup = setupIds.indexOf(setupKey(contrast));
    if (setup < 0) return [];
    function values(orientation: "flat" | "upright") {
      const configuration = selection[orientation];
      const isSeries = (row: Record<string, unknown>) => row.orientation === orientation
        && row.configuration_id === configuration && seriesKey(row) === key;
      const group = report.groups.find(isSeries);
      if (!group || group.mean === null || !Number.isFinite(group.mean)) return;
      const specimens = report.specimen_metrics.flatMap((row) =>
        isSeries(row) && row.eligible && row.value !== null && Number.isFinite(row.value)
          ? [{ id: row.specimen_id, value: row.value }] : []);
      if (!specimens.length || specimens.length !== group.n_valid) return;
      return { mean: group.mean, specimens, withheld: group.n_specimens - group.n_valid };
    }
    const flat = values("flat"), upright = values("upright");
    return flat && upright ? [{ key, id: "S" + (setup + 1), flat, upright, contrast }] : [];
  });
}
