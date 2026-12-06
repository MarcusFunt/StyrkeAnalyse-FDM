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
