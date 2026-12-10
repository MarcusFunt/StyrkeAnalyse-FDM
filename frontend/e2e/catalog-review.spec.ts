import { expect, test } from "@playwright/test";

const id = (sequence: number) => `71cccccc-0000-4000-8000-${String(sequence).padStart(12, "0")}`;
const run = (sequence: number) => ({
  id: id(sequence),
  operation: "flexural",
  created_at: "2026-12-06T00:00:00Z",
  status: "succeeded",
  specimen_id: `SPEC-${sequence}`,
  campaign_id: "PAGING",
  source_origin: "published",
  material_form: "solid_fdm",
  evidence_type: "raw_measurement",
});
const cursor = `2026-12-06T00:00:00+00:00|${id(4)}`;

test("catalogue transmits exact status and cohort filters and uses server cursors", async ({ page }) => {
  const requestFilters: URLSearchParams[] = [];
  await page.route(/\/api\/catalog\/runs\?/, async (route) => {
    const params = new URL(route.request().url()).searchParams;
    requestFilters.push(params);
    const filters = {
      status: params.get("status"),
      origin: params.get("source_origin"),
      material: params.get("material_form"),
      evidence: params.get("evidence_type"),
      campaign: params.get("campaign_id"),
    };
    if (JSON.stringify(filters) === JSON.stringify({
      status: "failed", origin: "published", material: "solid_fdm",
      evidence: "digitized_trace", campaign: "PAGING",
    })) {
      return route.fulfill({ json: { runs: [{ ...run(99), status: "failed", evidence_type: "digitized_trace" }], next_cursor: null } });
    }
    if (params.get("before") === cursor) {
      return route.fulfill({ json: { runs: [run(1)], next_cursor: null } });
    }
    return route.fulfill({ json: { runs: Array.from({ length: 40 }, (_, i) => run(i + 4)), next_cursor: cursor } });
  });

  await page.goto("/#/catalog");
  await expect(page.getByText("40 runs on this page")).toBeVisible();
  await page.getByRole("button", { name: "Next page" }).click();
  await expect(page.getByText("SPEC-1", { exact: true })).toBeVisible();
  expect(requestFilters.at(-1)?.get("before")).toBe(cursor);
  await page.getByLabel("Status", { exact: true }).selectOption("failed");
  await page.getByLabel("Cohort origin").selectOption("published");
  await page.getByLabel("Material / structure form").selectOption("solid_fdm");
  await page.getByLabel("Evidence type").selectOption("digitized_trace");
  await page.getByLabel("Exact campaign ID").fill("PAGING");
  await expect(page.getByText("SPEC-99", { exact: true })).toBeVisible();
  await expect(page.getByRole("button", { name: "Next page" })).toHaveCount(0);
  expect(requestFilters.at(-1)?.has("before")).toBe(false);
  expect(requestFilters.at(-1)?.get("status")).toBe("failed");
});

test("catalogue never displays another run's detail and restores keyboard focus", async ({ page }) => {
  const spec = { sha256: "a".repeat(64), size_bytes: 20, media_type: "application/vnd.styrkeanalyse.stage-contract+json" };
  const raw = { sha256: "b".repeat(64), size_bytes: 53, media_type: "text/tab-separated-values" };
  const result = { sha256: "c".repeat(64), size_bytes: 32, media_type: "application/vnd.styrkeanalyse.experimental-reduction+json" };
  await page.route(/\/api\/catalog\/runs\?/, (route) => route.fulfill({ json: { runs: [run(1)], next_cursor: null } }));
  await page.route(`**/api/runs/${id(1)}`, (route) => route.fulfill({
    json: { run: { ...run(1), upstream_run_ids: [id(2)], spec_artifact: spec, input_artifacts: [raw], output_artifacts: [result], result_artifact: result }, source_filename: "native-data.TXT", result: { outcome: "first" } },
  }));
  let release: () => void = () => undefined;
  const wait = new Promise<void>((resolve) => { release = resolve; });
  await page.route(`**/api/runs/${id(2)}`, async (route) => {
    await wait;
    return route.fulfill({ status: 404, json: { error: "Source run no longer exists" } });
  });

  await page.goto("/#/catalog");
  const opener = page.getByRole("button", { name: "Details", exact: true });
  await opener.click();
  const dialog = page.getByRole("dialog", { name: "Analysis details" });
  await expect(dialog.getByRole("button", { name: "Close" })).toBeFocused();
  await expect(dialog.getByRole("link", { name: "Download" }).nth(0)).toHaveAttribute("download", "run-specification-aaaaaaaa.json");
  await expect(dialog.getByRole("link", { name: "Download" }).nth(1)).toHaveAttribute("download", "result-cccccccc.json");
  await expect(dialog.getByRole("link", { name: "Download" }).nth(2)).toHaveAttribute("download", "native-data.TXT");
  await expect(dialog.getByRole("link", { name: "Download" })).toHaveCount(3);

  await dialog.getByRole("button", { name: "Source run 71cccccc" }).click();
  await expect(dialog.getByRole("status")).toHaveText("Loading run record and results…");
  await expect(dialog.getByRole("link", { name: "Download" })).toHaveCount(0);
  release();
  await expect(dialog.getByRole("alert")).toHaveText("Source run no longer exists");
  await expect(dialog.getByRole("link", { name: "Download" })).toHaveCount(0);
  await page.keyboard.press("Escape");
  await expect(dialog).toHaveCount(0);
  await expect(opener).toBeFocused();

  const active = page.getByRole("tab", { name: "Analysis runs" });
  await active.focus();
  await page.keyboard.press("End");
  await expect(page.getByRole("tab", { name: "Attempts" })).toHaveAttribute("aria-selected", "true");
  await expect(page.getByRole("tab", { name: "Attempts" })).toBeFocused();
});

test("orientation comparison downloads a figure and traceable evidence for the declared selection", async ({ page }) => {
  const sources = [
    { ...run(1), source_origin: "synthetic", orientation: "flat", configuration_id: "FLAT-1" },
    { ...run(2), source_origin: "synthetic", orientation: "upright", configuration_id: "UP-1" },
    { ...run(3), source_origin: "synthetic", orientation: "upright", configuration_id: "UP-1" },
  ];
  const metric = "peak_force_n";
  const digest = (sequence: number) => sequence.toString(16).repeat(64);
  const rows = sources.slice(0, 2).map((source, i) => ({
    ...source, metric, unit: "N", span_mm: 64, eligible: true, reason: null, exclusion_reason: null,
    processing_id: digest(i + 1), value: 20 + i, raw_sha256: digest(i + 3),
  }));
  const mapped = Object.fromEntries(rows.map((item, i) => [
    item.processing_id, { run_id: item.id, spec_sha256: digest(i + 5), result_sha256: digest(i + 7) },
  ]));
  await page.route(/\/api\/flexure\/runs\?/, (route) =>
    route.fulfill({ json: { runs: sources, next_offset: null } }));
  await page.route("**/api/flexure/compare", async (route) => {
    expect(route.request().postDataJSON()).toEqual({
      run_ids: [id(1), id(2)],
      comparison: { campaign_id: "PAGING", flat_configuration_id: "FLAT-1", upright_configuration_id: "UP-1", evidence_id: "mock-pair" },
    });
    await route.fulfill({ json: {
      setup_fields: ["span_mm"], specimen_metrics: rows,
      groups: rows.map((item) => ({
        ...item, mean: item.value, n_specimens: 1, n_valid: 1, sample_sd: null,
      })),
      contrasts: [{ metric, unit: "N", upright_minus_flat: 1, span_mm: 64 }],
      unmatched_comparisons: [], run_sources: mapped,
    } });
  });

  await page.goto("/");
  const file = page.waitForEvent("filechooser");
  await page.getByRole("button", { name: "Import study file" }).click();
  await (await file).setFiles({
    name: "comparison.fdmstudy.json", mimeType: "application/json",
    buffer: Buffer.from(JSON.stringify({
      format: "styrkeanalyse-fdm-study", version: 3, study_name: "Mock comparison study",
      campaign: { id: "c1", name: "Mock comparison", configurations: [{ id: "config", label: "Configuration" }] },
      flexure_run_ids: sources.map((item) => item.id),
      specimens: [{ id: "container", label: "Study container", configuration_id: "config",
        geometry: { width_mm: null, thickness_mm: null, gauge_length_mm: null }, print_metadata: {}, test_runs: [] }],
    })),
  });
  await page.getByText("Compare flat and upright configurations", { exact: true }).click();
  await page.getByLabel("Comparison data origin").selectOption("synthetic");
  await page.getByLabel("Comparison campaign").selectOption("PAGING");
  await page.getByLabel("Flat configuration").selectOption("FLAT-1");
  await page.getByLabel("Upright configuration").selectOption("UP-1");
  await page.getByRole("checkbox", { name: /SPEC-3/ }).uncheck();
  await page.getByLabel("Declared-pair evidence reference").fill("mock-pair");
  await page.getByRole("button", { name: "Compare declared pair" }).click();
  await expect(page.getByText("Upright minus flat", { exact: true })).toBeVisible();

  const { readFile } = await import("node:fs/promises");
  const download = async (label: string, suffix: string) => {
    const pending = page.waitForEvent("download");
    await page.getByRole("button", { name: label }).click();
    const file = await pending;
    expect(file.suggestedFilename()).toBe(`PAGING-orientation-peak_force_n.${suffix}`);
    return readFile((await file.path())!, "utf8");
  };
  const manifest = JSON.parse(await download("Download comparison evidence (JSON)", "json"));
  expect(manifest.selection.evidence_id).toBe("mock-pair");
  expect(manifest.specimen_metrics[0].run).toEqual(mapped[rows[0].processing_id]);
  expect(manifest.excluded_runs[0].run_id).toBe(id(3));
  expect(await download("Download comparison figure (SVG)", "svg")).toContain("SPEC-1: 20 N");
  const png = page.waitForEvent("download");
  await page.getByRole("button", { name: "Download comparison figure (PNG)" }).click();
  const pngFile = await png;
  expect(pngFile.suggestedFilename()).toBe("PAGING-orientation-peak_force_n.png");
  const pngBytes = await readFile((await pngFile.path())!);
  expect(pngBytes.subarray(0, 8).toString("hex")).toBe("89504e470d0a1a0a");
  const html = await download("Download comparison report (HTML)", "html");
  expect(html).toContain("Evidence manifest (JSON, all metrics)");
  expect(html).toContain("Support span (mm): 64");
  expect(html).toContain("SPEC-3");

  // A subsequent form edit invalidates the response and its exports.
  await page.getByLabel("Declared-pair evidence reference").fill("changed");
  await expect(page.getByRole("button", { name: "Download comparison evidence (JSON)" })).toHaveCount(0);
});
