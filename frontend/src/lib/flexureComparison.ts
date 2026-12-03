export function duplicateSpecimenIds(runs: ReadonlyArray<{ specimen_id?: string | null }>): string[] {
  const counts = new Map<string, number>();
  for (const { specimen_id } of runs) {
    if (specimen_id) counts.set(specimen_id, (counts.get(specimen_id) ?? 0) + 1);
  }
  return [...counts].filter(([, count]) => count > 1).map(([id]) => id).sort();
}

export function defaultComparisonMetric(report: {
  contrasts: ReadonlyArray<{ metric: string }>;
  groups: ReadonlyArray<{ metric: string; n_valid: number }>;
}): string {
  const order = ["flexural_strength_mpa", "peak_force_n", "modulus_mpa", "slope_n_per_mm"];
  const matched = new Set(report.contrasts.map(({ metric }) => metric));
  const usable = new Set(report.groups.filter(({ n_valid }) => n_valid > 0).map(({ metric }) => metric));
  return order.find((key) => matched.has(key)) ?? report.contrasts[0]?.metric ??
    order.find((key) => usable.has(key)) ?? [...usable][0] ?? report.groups[0]?.metric ?? "peak_force_n";
}
