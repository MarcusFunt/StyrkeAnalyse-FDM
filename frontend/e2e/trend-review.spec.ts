import { expect, test } from "@playwright/test";

const trendRun = (i: number, evidence = "raw_measurement", origin = "synthetic") => ({
  id: "71aaaaaa-0000-4000-8000-" + String(i).padStart(12, "0"),
  created_at: "2026-12-06T00:00:00Z",
  status: "succeeded",
  specimen_id: "SPEC-" + i,
  campaign_id: "PAGINATION",
  source_origin: origin,
  material_form: "solid_fdm",
  evidence_type: evidence,
  print_run_id: "B1",
  configuration_id: "TEST",
  orientation: "flat",
  operation: "flexural",
});

test("trend selection persists across page, search and refresh, including off-page removal", async ({ page }) => {
  await page.route(/\/api\/flexure\/runs\?/, async (route) => {
    const query = new URL(route.request().url()).searchParams;
    if (query.get("q")) return route.fulfill({ json: { runs: [], next_offset: null } });
    if (query.get("offset") === "40") return route.fulfill({
      json: { runs: [trendRun(40), trendRun(41)], next_offset: null },
    });
    return route.fulfill({ json: { runs: Array.from({ length: 40 }, (_, i) => trendRun(i)), next_offset: 40 } });
  });
  await page.goto("/#/flexure/library");
  const controls = page.locator(".flexure-trends");
  await page.getByText("Conditional response and factor influence", { exact: true }).click();
  await controls.getByRole("combobox", { name: "Origin", exact: true }).selectOption("synthetic");
  await controls.getByRole("combobox", { name: "Campaign", exact: true }).selectOption("PAGINATION");
  await controls.getByRole("combobox", { name: "Material / structure form", exact: true }).selectOption("solid_fdm");
  await controls.getByRole("button", { name: "Select visible cohort" }).click();
  await expect(controls).toContainText("40 selected across pages");
  await page.getByRole("button", { name: "More runs", exact: true }).click();
  await expect(page.getByRole("button", { name: "Open SPEC-40", exact: true })).toBeVisible();
  await expect(controls).toContainText("40 selected across pages");
  await controls.getByRole("checkbox", { name: /^SPEC-40 ·/ }).check();
  await expect(controls).toContainText("41 selected across pages");
  await controls.getByText("Review or remove selected runs (41)", { exact: true }).click();
  await controls.getByRole("button", { name: "Remove SPEC-0 from selection", exact: true }).click();
  await expect(controls).toContainText("40 selected across pages");
  await page.getByRole("searchbox", { name: "Search by specimen, orientation, origin or run ID" }).fill("no hits");
  await expect(page.getByText("No bending runs match this view.")).toBeVisible();
  await expect(controls.getByRole("combobox", { name: "Campaign", exact: true })).toHaveValue("PAGINATION");
  await page.getByRole("button", { name: "Refresh runs", exact: true }).click();
  await expect(controls).toContainText("40 selected across pages");
});

test("a digitized-only cohort automatically selects its available evidence type", async ({ page }) => {
  await page.route(/\/api\/flexure\/runs\?/, (route) => route.fulfill({
    json: { runs: Array.from({ length: 12 }, (_, i) => trendRun(i, "digitized_trace", "published")), next_offset: null },
  }));
  await page.goto("/#/flexure/library");
  const controls = page.locator(".flexure-trends");
  await page.getByText("Conditional response and factor influence", { exact: true }).click();
  await controls.getByRole("combobox", { name: "Origin", exact: true }).selectOption("published");
  await controls.getByRole("combobox", { name: "Campaign", exact: true }).selectOption("PAGINATION");
  await controls.getByRole("combobox", { name: "Material / structure form", exact: true }).selectOption("solid_fdm");
  await expect(controls.getByRole("combobox", { name: "Evidence type", exact: true })).toHaveValue("digitized_trace");
  await expect(controls.getByRole("combobox", { name: "Outcome", exact: true })).toHaveValue("peak_force_n");
  await expect(controls.getByText(/12 successful specimen runs on this library page/)).toBeVisible();
  await controls.getByRole("button", { name: "Select visible cohort" }).click();
  await expect(controls).toContainText("12 selected across pages");
});
