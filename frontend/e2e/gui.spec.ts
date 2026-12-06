import { createHash } from "node:crypto";
import { readFile } from "node:fs/promises";
import { basename } from "node:path";
import AxeBuilder from "@axe-core/playwright";
import { expect, test, type APIRequestContext, type Page } from "@playwright/test";
import { clearBrowserTestStudies } from "./helpers";

const modulusCsv = Buffer.from([
  "force_N,displacement_mm",
  "0,0",
  "12,0.0125",
  "24,0.025",
  "36,0.0375",
  "48,0.05",
  "60,0.0625",
  "72,0.075",
].join("\n"));
const browserErrors = new WeakMap<Page, string[]>();

test.beforeEach(async ({ page, request }) => {
  await clearBrowserTestStudies(request);
  const errors: string[] = [];
  browserErrors.set(page, errors);
  page.on("pageerror", (error) => errors.push(error.message));
});

test.afterEach(async ({ page }) => {
  expect(browserErrors.get(page) ?? []).toEqual([]);
});

async function waitForJob(request: APIRequestContext, jobId: string): Promise<any> {
  for (let attempt = 0; attempt < 400; attempt += 1) {
    const response = await request.get(`/api/jobs/${jobId}`);
    const payload = await response.json();
    if (payload.job?.status === "succeeded") return payload;
    if (payload.job?.status === "failed") throw new Error(payload.job?.error ?? "Runner job failed");
    await new Promise((resolve) => setTimeout(resolve, 50));
  }
  throw new Error(`Runner job ${jobId} did not finish`);
}

async function importFixture(page: Page): Promise<void> {
  await page.getByRole("button", { name: "Tensile data and setup", exact: true }).click();
  await page.locator('input[accept=".csv,.tsv,text/csv,text/tab-separated-values"]').setInputFiles({
    name: "modulus.csv",
    mimeType: "text/csv",
    buffer: modulusCsv,
  });
  await expect(page.locator(".loaded-file-row")).toContainText("modulus.csv");
  await page.getByLabel("Width").fill("12");
  await page.getByLabel("Thickness").fill("1");
  await page.getByLabel("Gauge length").fill("25");
  await page.getByText("Campaign, test, and print metadata").click();
  await page.getByLabel("Displacement sensor source").selectOption("extensometer");
}

async function expectNoSeriousA11yViolations(page: Page): Promise<void> {
  await page.mouse.move(0, 0);
  await page.waitForTimeout(200);
  const results = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"]).analyze();
  const serious = results.violations.filter((violation) => ["serious", "critical"].includes(violation.impact ?? ""));
  const summary = serious.map((violation) =>
    `${violation.id} (${violation.nodes.length}): ${violation.nodes.slice(0, 35).map((node) => {
      const contrast = node.any.find((check) => check.id === "color-contrast")?.data as { fgColor?: string; bgColor?: string } | undefined;
      return `${node.target.join(" ")} ${contrast?.fgColor ?? ""}/${contrast?.bgColor ?? ""}`;
    }).join("; ")}${violation.nodes.length > 35 ? "; …" : ""}`,
  );
  expect(summary).toEqual([]);
}

test("bending analysis works when HTTP LAN omits Web Crypto APIs", async ({ page }) => {
  // Plain HTTP on a LAN lacks randomUUID and subtle but retains getRandomValues.
  await page.addInitScript(() => {
    Object.defineProperty(window.crypto, "randomUUID", { value: undefined, configurable: true });
    Object.defineProperty(window.crypto, "subtle", { value: undefined, configurable: true });
  });

  await page.goto("/");
  expect(await page.evaluate(() => [typeof window.crypto.randomUUID, typeof window.crypto.subtle])).toEqual(["undefined", "undefined"]);
  await expect(page.getByRole("heading", { name: "Study overview" })).toBeVisible();
  await page.getByRole("button", { name: "Three-point bending", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Three-point bending", exact: true })).toBeVisible();
  await page.getByRole("button", { name: "Load synthetic example" }).click();
  await page.getByRole("button", { name: "Review inputs" }).click();
  await expect(page.getByRole("heading", { name: "Ready to analyze the specimen" })).toBeVisible();
  await page.getByRole("button", { name: "Analyze flexure" }).click();
  const result = page.getByRole("region", { name: "Flexure results for SYN-001" });
  await expect(result).toBeVisible({ timeout: 30_000 });
  await expect(result.locator(".flex-summary").getByText("120 N", { exact: true })).toBeVisible();
  await expect(result.locator(".flex-summary").getByText("72 MPa", { exact: true })).toBeVisible();
});

test("import, analyse, save, reload, and check accessibility", async ({ page, request }) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { name: "Study overview" })).toBeVisible();
  await expectNoSeriousA11yViolations(page);

  await importFixture(page);
  await expect(page.getByRole("heading", { name: "Ready to analyze" })).toBeVisible();
  await expectNoSeriousA11yViolations(page);

  await page.getByRole("button", { name: "Run tensile baseline" }).click();
  await expect(page.getByRole("heading", { name: "Results explorer" })).toBeVisible();
  await expect(page.getByText("Campaign modulus summary")).toBeVisible();
  await expect(page.getByText("Mean modulus")).toBeVisible({ timeout: 30_000 });
  const tensileRunLink = page.getByRole("link", { name: "Open tensile Run record" });
  const campaignRunLink = page.getByRole("link", { name: "Open campaign Run record" });
  await expect(tensileRunLink).toBeVisible();
  await expect(campaignRunLink).toBeVisible();
  const tensileRunPath = await tensileRunLink.getAttribute("href");
  const campaignRunPath = await campaignRunLink.getAttribute("href");
  expect(tensileRunPath).toMatch(/^\/api\/runs\/[0-9a-f-]{36}$/);
  expect(campaignRunPath).toMatch(/^\/api\/runs\/[0-9a-f-]{36}$/);
  const tensileResponse = await request.get(tensileRunPath!);
  const tensileRun = (await tensileResponse.json()).run;
  const sourceDigest = tensileRun.input_artifacts[0].sha256 as string;
  expect(await (await request.get(`/api/artifacts/${sourceDigest}`)).body()).toEqual(modulusCsv);
  expect(tensileRun.stages[0].output_artifacts).toHaveLength(2);
  const resultResponse = await request.get(`/api/artifacts/${tensileRun.result_artifact.sha256}`);
  const resultArtifact = JSON.parse((await resultResponse.body()).toString());
  const replayResponse = await request.post(`${tensileRunPath}/replay`, { data: {} });
  expect(replayResponse.status()).toBe(202);
  const replayQueued = await replayResponse.json();
  const replay = await waitForJob(request, replayQueued.job.id as string);
  expect(replay.result).toEqual(resultArtifact.result);
  const campaignResponse = await request.get(campaignRunPath!);
  const campaignRun = (await campaignResponse.json()).run;
  expect(campaignRun.upstream_run_ids).toEqual([tensileRun.id]);
  await expectNoSeriousA11yViolations(page);

  await page.getByRole("button", { name: "Save study on host" }).click();
  await page.getByRole("button", { name: "Open saved study" }).click();
  await expect(page.getByRole("region", { name: "Desktop study storage" })).toBeVisible();
  await expectNoSeriousA11yViolations(page);
  const savedStudies = (await (await request.get("/api/studies")).json()).studies as Array<{ id: string }>;
  const savedWorkspace = await (await request.get(`/api/studies/${savedStudies[0].id}`)).json();
  expect(savedWorkspace.specimens[0].test_runs[0].run_id).toBe(tensileRun.id);
  expect(savedWorkspace.campaign.reduction_run_id).toBe(campaignRun.id);
  const savedStudy = page.locator(".desktop-study-open").first();
  await expect(savedStudy).toContainText("modulus.csv");
  await savedStudy.click();
  await page.getByRole("button", { name: "Tensile results", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Results explorer" })).toBeVisible();
});

test("save conflicts preserve the draft and allow a copy", async ({ page, request }) => {
  await page.goto("/");
  await importFixture(page);
  await page.getByRole("button", { name: "Overview" }).click();
  await page.getByLabel("Study name").fill("Conflict baseline");
  await page.getByRole("button", { name: "Save study on host" }).click();
  await expect(page.getByRole("alert").filter({ hasText: "Study saved on the desktop" })).toBeVisible();

  await page.getByRole("button", { name: "Open saved study" }).click();
  await page.locator(".desktop-study-open").filter({ hasText: "Conflict baseline" }).click();
  await page.getByLabel("Study name").fill("Second device draft");
  const indexResponse = await request.get("/api/studies");
  const index = (await indexResponse.json()).studies as Array<{ id: string; revision: number }>;
  const savedStudy = await request.get(`/api/studies/${index[0].id}`);
  const currentWorkspace = await savedStudy.json();
  const competingWrite = await request.put(`/api/studies/${index[0].id}`, {
    headers: { "If-Match": `"${index[0].revision}"` },
    data: {
      ...currentWorkspace,
      study_name: "First device update",
      campaign: { ...currentWorkspace.campaign, name: "First device update" },
    },
  });
  expect(competingWrite.ok()).toBeTruthy();

  await page.getByRole("button", { name: "Save study on host" }).click();
  const dialog = page.getByRole("dialog", { name: "This study changed on another device" });
  await expect(dialog).toBeVisible();
  await expectNoSeriousA11yViolations(page);
  await expect(dialog.getByRole("button", { name: "Reload and discard local draft" })).toBeFocused();
  await page.keyboard.press("Shift+Tab");
  await expect(dialog.getByRole("button", { name: "Keep working on local draft" })).toBeFocused();
  await page.keyboard.press("Tab");
  await expect(dialog.getByRole("button", { name: "Reload and discard local draft" })).toBeFocused();
  await dialog.getByRole("button", { name: "Save local draft as a copy" }).click();
  await expect(dialog).toBeHidden();
  await expect(page.getByRole("alert").filter({ hasText: "saved as a separate study" })).toBeVisible();
});

test("trash, retention, restore, and permanent deletion are accessible", async ({ page }) => {
  await page.goto("/");
  await importFixture(page);
  await page.getByRole("button", { name: "Overview" }).click();
  await page.getByLabel("Study name").fill("Retention check");
  await page.getByRole("button", { name: "Save study on host" }).click();
  await expect(page.getByRole("alert").filter({ hasText: "Study saved on the desktop" })).toBeVisible();
  await page.getByRole("button", { name: "Open saved study" }).click();
  await page.getByLabel("Keep deleted studies for").selectOption("7");
  await page.getByRole("button", { name: "Move Retention check to trash" }).click();
  await expect(page.getByText("Trash (1)")).toBeVisible();
  await page.getByRole("button", { name: "Restore" }).click();
  await expect(page.getByText("Trash (0)")).toBeVisible();
  await page.getByRole("button", { name: "Move Retention check to trash" }).click();
  await page.getByRole("button", { name: "Delete permanently" }).click();
  const dialog = page.getByRole("alertdialog", { name: "Delete this study permanently?" });
  await expect(dialog).toBeVisible();
  await expectNoSeriousA11yViolations(page);
  await page.keyboard.press("Escape");
  await expect(dialog).toBeHidden();
  await page.getByRole("button", { name: "Delete permanently" }).click();
  await expect(dialog).toBeVisible();
  await dialog.getByRole("button", { name: "Delete permanently" }).click();
  await expect(page.getByText("Trash (0)")).toBeVisible();
});

test("ASTM D638 specimen presets expose the checked full geometry", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: "Isotropic tensile FEM", exact: true }).click();
  await page.getByLabel("Geometry").selectOption("IV");

  await expect(page.getByRole("heading", { name: "ASTM D638 Type IV" })).toBeVisible();
  await expect(page.getByText("LO 115 mm · WO 19 mm · W 6 mm · L 33 mm · G 25 mm · D 65 mm")).toBeVisible();
  await expect(page.getByLabel("Measured thickness")).toHaveValue("3.2");
  await expect(page.getByText(/D is a grip-separation setup dimension/)).toBeVisible();
});

test("submit a real FEM solve and inspect its mesh, fields, results and provenance", async ({ page }) => {
  test.setTimeout(180_000);
  await page.goto("/");
  await page.getByRole("button", { name: "Isotropic tensile FEM", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Rectangular tensile specimen" })).toBeVisible();
  await page.getByRole("button", { name: "Submit FEM solve" }).click();

  await expect(page.locator(".fem-status.queued, .fem-status.running")).toBeVisible({ timeout: 5_000 });
  await expect(page.getByText("Run succeeded")).toBeVisible({ timeout: 180_000 });
  await expect(page.getByRole("heading", { name: "Solve results and evidence" })).toBeVisible({ timeout: 30_000 });
  await expect(page.getByText("Reaction force", { exact: true })).toBeVisible();
  await expect(page.getByText("Not assessed for this Run")).toBeVisible();
  await expect(page.getByText("Not validated against experiment")).toBeVisible();
  await expect(page.getByRole("heading", { name: "3D mesh and field preview" })).toBeVisible();
  const webglCanvas = page.locator("canvas.fem-webgl-canvas");
  const projectionFallback = page.locator("svg.fem-mesh-svg");
  await expect.poll(async () => (await webglCanvas.isVisible()) || (await projectionFallback.isVisible())).toBe(true);
  await expect(page.locator(".fem-renderer-badge.webgl2, .fem-renderer-badge.fallback")).toBeVisible();
  const browserSupportsWebgl2 = await page.evaluate(() => {
    const context = document.createElement("canvas").getContext("webgl2");
    const available = Boolean(context);
    context?.getExtension("WEBGL_lose_context")?.loseContext();
    return available;
  });
  if (browserSupportsWebgl2) {
    await expect(webglCanvas).toBeVisible();
    await expect(page.locator(".fem-renderer-badge.webgl2")).toBeVisible();
    expect(await webglCanvas.evaluate((canvas: HTMLCanvasElement) => Boolean(canvas.getContext("webgl2")))).toBe(true);
  } else {
    await expect(projectionFallback).toBeVisible();
    await expect(page.locator(".fem-renderer-badge.fallback")).toBeVisible();
  }
  const fieldSelector = page.getByRole("combobox", { name: "Field to visualize" });
  await expect(fieldSelector).toBeVisible();
  await fieldSelector.selectOption("axial_displacement_mm");
  await expect(page.getByRole("img", { name: /axial displacement/i })).toBeVisible();
  await page.getByRole("button", { name: "Rotate mesh right" }).click();
  await page.getByRole("checkbox", { name: "Show mesh edges" }).uncheck();
  await expect(page.getByText(/surface approximation of element averages/i)).toBeVisible();

  for (const artifactName of ["mesh.msh", "fields.xdmf", "fields.h5", "field-preview.json", "provenance.json"]) {
    const artifact = page.getByRole("link", { name: new RegExp(artifactName.replaceAll(".", "\\.")) });
    await expect(artifact).toBeVisible();
    await expect(artifact).toHaveAttribute("href", /^\/api\/artifacts\/[0-9a-f]{64}$/);
  }
  await expect(page.getByText(/Image digest/)).toBeVisible();
  await expect(page.getByText(/Dependency lock SHA-256/)).toBeVisible();
  await expectNoSeriousA11yViolations(page);
});

test("show the runner error when FEM submission fails", async ({ page }) => {
  await page.route("**/api/runs", (route) => route.fulfill({
    status: 422,
    contentType: "application/json",
    body: JSON.stringify({ error: "Simulated FEM runner rejection for browser coverage." }),
  }));
  await page.goto("/");
  await page.getByRole("button", { name: "Isotropic tensile FEM", exact: true }).click();
  await page.getByRole("button", { name: "Submit FEM solve" }).click();
  await expect(page.getByRole("alert").filter({ hasText: "Simulated FEM runner rejection" })).toBeVisible();
  await expect(page.getByText("Run failed")).toBeVisible();
  await expectNoSeriousA11yViolations(page);
});

test("keeps rapid duplicate FEM submissions to one in-flight job", async ({ page }) => {
  let submissionCount = 0;
  await page.route("**/api/runs", async (route) => {
    submissionCount += 1;
    await new Promise((resolve) => setTimeout(resolve, 300));
    await route.fulfill({
      status: 422,
      contentType: "application/json",
      body: JSON.stringify({ error: "Simulated delayed FEM runner rejection." }),
    });
  });
  await page.goto("/");
  await page.getByRole("button", { name: "Isotropic tensile FEM", exact: true }).click();
  await page.locator(".fem-form").evaluate((form: HTMLFormElement) => {
    form.requestSubmit();
    form.requestSubmit();
  });

  await expect(page.getByRole("button", { name: "Preparing solve…" })).toBeDisabled();
  await expect(page.getByRole("alert").filter({ hasText: "Simulated delayed FEM runner rejection" })).toBeVisible();
  await page.waitForTimeout(50);
  expect(submissionCount).toBe(1);
});

test("shows scalar results and exact downloads when the field preview is corrupt", async ({ page }) => {
  let previewDigest: string | null = null;
  await page.route(/\/api\/runs\/[0-9a-f-]+$/, async (route) => {
    const response = await route.fetch();
    await new Promise((resolve) => setTimeout(resolve, 500));
    await route.fulfill({ response });
  });
  await page.route("**/api/artifacts/*", async (route) => {
    const response = await route.fetch();
    const digest = previewDigest;
    if (digest && route.request().url().endsWith(digest)) {
      await route.fulfill({ response, body: "corrupt preview bytes" });
      return;
    }
    const content = await response.body();
    try {
      const envelope = JSON.parse(content.toString("utf8")) as {
        artifacts?: { [name: string]: { sha256?: unknown } };
      };
      const hash = envelope.artifacts?.["field-preview.json"]?.sha256;
      if (typeof hash === "string") previewDigest = hash;
    } catch {
      // Non-JSON mesh and field files pass through unchanged.
    }
    await route.fulfill({ response });
  });
  await page.goto("/");
  await page.getByRole("button", { name: "Isotropic tensile FEM", exact: true }).click();
  await page.getByRole("button", { name: "Submit FEM solve" }).click();
  await expect(page.getByText("Run succeeded")).toBeVisible({ timeout: 180_000 });
  await expect(page.getByRole("button", { name: "Loading results…" })).toBeDisabled();
  await expect(page.getByRole("heading", { name: "Field preview unavailable" })).toBeVisible({ timeout: 30_000 });
  await expect(page.getByText("Reaction force", { exact: true })).toBeVisible();
  for (const artifactName of ["mesh.msh", "fields.xdmf", "fields.h5", "field-preview.json", "provenance.json"]) {
    await expect(page.getByRole("link", { name: new RegExp(artifactName.replaceAll(".", "\\.")) })).toBeVisible();
  }
});

test("analyze, inspect, recover, and attach a three-point bending run", async ({ page, request }, testInfo) => {
  await page.goto("/");
  await page.getByRole("button", { name: "Start a bending test" }).click();
  await page.getByRole("button", { name: "Load synthetic example" }).click();
  await expect(page.getByText(/original JSON bytes are not uploaded or retained/i)).toBeVisible();
  await page.getByRole("button", { name: "Review inputs" }).click();
  await expect(page.getByRole("heading", { name: "Ready to analyze the specimen" })).toBeVisible();
  await page.getByRole("button", { name: "Analyze flexure" }).click();
  const heading = page.getByRole("heading", { name: "Flexure results for SYN-001" });
  await expect(heading).toBeVisible({ timeout: 30_000 });
  const result = page.getByRole("region", { name: "Flexure results for SYN-001" });
  const summary = result.locator(".flex-summary");
  await expect(summary.getByText("120 N", { exact: true })).toBeVisible();
  await expect(summary.getByText("72 MPa", { exact: true })).toBeVisible();
  await expect(summary.getByText("3,000 MPa", { exact: true })).toBeVisible();
  await expect(result.getByRole("button", { name: "Observed peak · row 6" })).toBeVisible();
  await result.getByText("Run inputs, evidence and provenance", { exact: true }).click();
  await expect(result.getByText("Native CSV: golden.csv", { exact: true })).toBeVisible();
  await expect(result.getByText("Metadata source filename: golden.json · sealed parameters are canonicalized.", { exact: true })).toBeVisible();
  await expect(result.getByRole("button", { name: "Loading window" })).toHaveAttribute("aria-pressed", "true");
  await result.getByText("Inspect trace rows", { exact: true }).click();
  await expect(result.locator("#flex-trace-row-9")).toHaveCount(0);
  await result.getByRole("button", { name: "Full trace", exact: true }).click();
  await expect(result.locator("#flex-trace-row-9")).toContainText("-900");
  await expect(result.locator("#flex-trace-row-9")).toContainText("Outside loading window");
  const source = result.getByRole("link", { name: "Download native CSV" });
  const response = await request.get((await source.getAttribute("href"))!);
  expect(response.ok()).toBeTruthy();
  const digest = Buffer.from(await response.body());
  expect(digest.toString()).toContain("7,-900,3.5,3.5");
  expect(createHash("sha256").update(digest).digest("hex")).toBe((await source.getAttribute("href"))!.split("/").at(-1));
  await expect(page).toHaveURL(/#\/flexure\/run\/[a-f0-9-]+$/);
  const runUrl = page.url();
  await page.getByLabel("Flexure metadata JSON").setInputFiles({ name: "invalid.json", mimeType: "application/json", buffer: Buffer.from("{}") });
  await expect(result.getByText("Previous run", { exact: true })).toBeVisible();
  await expect(page.getByRole("alert").filter({ hasText: "The metadata must declare a flexural test" })).toBeVisible();
  await page.getByRole("button", { name: "Overview", exact: true }).click();
  await page.getByRole("button", { name: "Three-point bending", exact: true }).click();
  await expect(heading).toBeVisible();
  await expect(page.getByText("Source filename: invalid.json", { exact: false })).toBeVisible();
  await result.getByRole("button", { name: "Attach run to study" }).click();
  await page.getByRole("button", { name: "Save study on host" }).click();
  await expect(page.getByText("Study saved on the desktop.", { exact: false })).toBeVisible();
  const { studies } = await (await request.get("/api/studies")).json();
  const workspace = await (await request.get("/api/studies/" + studies[0].id)).json();
  expect(workspace.flexure_run_ids).toEqual([runUrl.split("/").at(-1)]);
  await page.goto(runUrl);
  await page.reload();
  await expect(heading).toBeVisible();
  await page.screenshot({ path: testInfo.outputPath("flexure-results.png") });
  await page.getByRole("button", { name: "Open a saved run" }).click();
  await page.getByRole("button", { name: "Open SYN-001" }).first().click();
  await expect(heading).toBeVisible();
  await expectNoSeriousA11yViolations(page);
});

test("fit a conditional response and find its immutable run in the data browser", async ({ page, request }) => {
  test.setTimeout(240_000);
  await page.goto("/");
  await page.getByRole("button", { name: "Start a bending test", exact: true }).click();
  const campaignId = "E2E-TREND-" + Date.now();
  const openSection = async (label: string) => {
    const summary = page.getByText(label, { exact: true });
    const details = summary.locator("xpath=..");
    if (await details.getAttribute("open") === null) await summary.click();
  };

  for (let index = 0; index < 12; index += 1) {
    const specimenId = `TREND-${String(index + 1).padStart(3, "0")}`;
    const depth = [3, 4, 5][Math.floor(index / 4)];
    const infill = 20 + (index % 4) * 20;
    // A different input trace per specimen with a known log(force) interaction.
    const expectedPeak = Math.exp(3.1 + 0.12 * depth + 0.00317 * infill + 0.0015 * depth * infill);
    const trajectory = [
      [0, 0, 0], [1, 0.02, 0.08533333333333333], [2, 0.06, 0.256],
      [3, 0.1, 0.42666666666666665], [4, 1, 3.8], [5, 0.82, 4],
      [6, 0.75, 4.2], [7, -9, 3.5],
    ];
    const csv = [
      "time_s,force_N,midspan_mm,crosshead_mm",
      ...trajectory.map(([time, scale, travel]) => [time, scale * expectedPeak, travel, travel].join(",")),
    ].join("\n");
    await page.getByRole("button", { name: "Load synthetic example" }).click();
    await page.getByLabel("Native CSV").setInputFiles({
      name: `${specimenId}.csv`, mimeType: "text/csv", buffer: Buffer.from(csv),
    });
    await page.getByLabel("Campaign ID", { exact: true }).fill(campaignId);
    await page.getByLabel("Specimen ID", { exact: true }).fill(specimenId);
    await page.getByLabel("Specimen record ID", { exact: true }).fill(specimenId);
    await page.getByLabel("Native test ID", { exact: true }).fill(specimenId);
    await openSection("Evidence, cohort and source lineage");
    await page.locator(".flex-setup-fields").getByLabel("Material / structure form").selectOption("solid_fdm");
    await openSection("Print process");
    await page.locator(".flex-setup-fields").getByLabel("Infill (%)").fill(String(infill));
    await openSection("Geometry and test rate");
    await page.getByLabel("Depth (mm)", { exact: true }).fill(String(depth));

    await page.getByRole("button", { name: "Review inputs" }).click();
    await expect(page.getByRole("heading", { name: "Ready to analyze the specimen" })).toBeVisible();
    await page.getByRole("button", { name: "Analyze flexure" }).click();
    await expect(page.getByRole("region", { name: `Flexure results for ${specimenId}` }))
      .toBeVisible({ timeout: 30_000 });
  }

  await page.getByRole("button", { name: "Open a saved run", exact: true }).click();
  const trends = page.locator(".flexure-trends");
  await openSection("Conditional response and factor influence");
  await trends.getByLabel("Origin").selectOption("synthetic");
  await expect(trends.getByLabel("Campaign").locator("option").filter({ hasText: campaignId }))
    .toHaveCount(1, { timeout: 15_000 });
  await trends.getByLabel("Campaign").selectOption(campaignId);
  await trends.getByLabel("Material / structure form").selectOption("solid_fdm");
  await expect(trends.getByText(/12 successful specimen runs on this library page/)).toBeVisible();
  await trends.getByRole("button", { name: "Select visible cohort" }).click();
  await trends.getByLabel("Analysis title", { exact: true }).fill("GUI trend " + campaignId);
  await trends.getByRole("button", { name: "Run conditional response analysis" }).click();

  const title = "GUI trend " + campaignId;
  await expect(trends.getByRole("heading", { name: title, exact: true })).toBeVisible({ timeout: 60_000 });
  await expect(trends.locator(".flex-trend-summary")).toContainText(/12 specimens from 1 production batch/);
  await expect.poll(async () =>
    await trends.getByRole("region", { name: "Conditional effect estimates" }).locator("tbody tr").count(),
  ).toBeGreaterThan(0);
  const trendRunId = (await trends.locator(".flex-trend-result-heading code").textContent())?.trim();
  expect(trendRunId).toMatch(/^[0-9a-f-]{36}$/);
  const trendEnvelope = await (await request.get(`/api/runs/${trendRunId}`)).json();
  expect(trendEnvelope.run.upstream_run_ids).toHaveLength(12);
  expect(trendEnvelope.result.outcome).toBe("peak_force_n");
  expect(new Set(trendEnvelope.result.included_specimens.map((row: { raw_sha256: string }) => row.raw_sha256)).size).toBe(12);
  expect(trendEnvelope.result.conditional_effects.length).toBeGreaterThan(1);
  for (const effect of trendEnvelope.result.conditional_effects) {
    expect(effect.percent_change).toBeCloseTo(100 * Math.expm1(0.12 + 0.0015 * effect.moderator_value), 7);
  }

  await page.getByRole("button", { name: "Analysis catalogue", exact: true }).click();
  await expect(page.locator("#data-browser-heading")).toBeVisible();
  const trendRow = page.getByRole("row").filter({ hasText: "flexure-trends" }).filter({ hasText: campaignId }).first();
  await expect(trendRow).toBeVisible();
  await trendRow.getByRole("button", { name: "Details" }).click();
  const details = page.getByRole("dialog", { name: "Analysis details" });
  await expect(details.getByRole("heading", { name: "Conditional response results" })).toBeVisible();
  await expect(details).toContainText("12 specimens");
  await expect(details.getByRole("heading", { name: "Artifacts" })).toBeVisible();
  await expectNoSeriousA11yViolations(page);
});

test("separates GUI availability from an unavailable runner and recovers", async ({ page }) => {
  await page.route("**/api/runner-status", (route) => route.fulfill({
    status: 503,
    json: { error: "The scientific runner is unavailable" },
  }));
  await page.goto("/");
  await page.getByRole("button", { name: "Start a bending test", exact: true }).click();
  await page.getByRole("button", { name: "Load synthetic example" }).click();
  await expect(page.getByText("The scientific runner is unavailable.", { exact: false })).toBeVisible();
  await expect(page.getByRole("button", { name: "Review inputs" })).toBeDisabled();
  await page.getByText("Runner offline", { exact: true }).click();
  await expect(page.getByText("GUI server · online", { exact: true })).toBeVisible();
  await page.unroute("**/api/runner-status");
  await page.getByRole("button", { name: "Check services" }).click();
  await expect(page.getByRole("button", { name: "Review inputs" })).toBeEnabled();
});


test("published flexure flow records source, maps a units row, and stays out of project comparisons", async ({ page }) => {
  const actualPath = process.env.FDM_PUBLISHED_SOURCE_FILE;
  const actualBytes = actualPath ? await readFile(actualPath) : undefined;
  const useActualDataset = Boolean(actualPath);
  const filename = actualPath ? basename(actualPath) : "generated-published-ui-fixture.txt";
  const input = actualBytes ?? Buffer.from([
    "Machine; Generated fixture",
    "Method; Three-point bend",
    "Zeit\tVerformung\tStandardkraft",
    "s\tmm\tN",
    "0\t0\t0",
    "0.5\t0.015\t20",
    "1.0\t0.030\t40",
    "1.5\t0.045\t60",
    "2.0\t0.060\t80",
    "2.5\t0.075\t100",
    "3.0\t0.090\t120",
    "3.5\t0.105\t110",
  ].join("\r\n"), "utf8");
  const actualSampleCount = useActualDataset
    ? input.toString("latin1").trimEnd().split(/\r?\n/).length - 10
    : 8;
  const sourceRows = useActualDataset ? {
    header: 9, units: 10, first: 11, last: 10 + actualSampleCount,
  } : { header: 3, units: 4, first: 5, last: 12 };
  const expectedSamples = actualSampleCount;
  const specimenId = useActualDataset
    ? process.env.FDM_PUBLISHED_SPECIMEN_ID ?? "PLA_0.2_III_1"
    : "PUB-E2E-001";
  const layerHeight = useActualDataset
    ? process.env.FDM_PUBLISHED_LAYER_HEIGHT_MM ?? "0.2"
    : "";
  const materialName = useActualDataset
    ? process.env.FDM_PUBLISHED_MATERIAL_NAME ?? "PLA"
    : "";
  const campaignId = useActualDataset ? "PUB-DVN-1ARRM2" : "E2E-PUBLISHED-FIXTURE";
  const citation = useActualDataset
    ? "Polymers 14(9), Article 1694 (2022), DOI 10.3390/polym14091694"
    : "Generated GUI fixture only; not a published experiment";
  const datasetUri = useActualDataset
    ? "https://doi.org/10.7910/DVN/1ARRM2"
    : "https://example.org/generated-published-origin-ui-fixture";
  const geometryEvidence = useActualDataset
    ? "Provisional width/depth mapping from publication; no measured specimen dimensions: https://doi.org/10.3390/polym14091694#sec2"
    : "Generated fixture dimensions; not a physical measurement";

  await page.goto("/");
  await page.getByRole("button", { name: "Start a bending test" }).click();
  await page.getByRole("button", { name: "Load synthetic example" }).click();
  await page.getByLabel("Native CSV").setInputFiles({
    name: filename,
    mimeType: "text/plain",
    buffer: input,
  });

  await page.getByLabel("Data origin").selectOption("published");
  await page.getByLabel("Campaign ID", { exact: true }).fill(campaignId);
  await page.getByLabel("Specimen ID").fill(specimenId);
  await page.getByLabel("Configuration ID", { exact: true }).fill("published-reference-check");
  await page.getByLabel("Print batch ID").fill("external-batch-unknown");
  await page.getByLabel("Build orientation").selectOption("unknown");
  await page.getByLabel("Specimen profile").selectOption("unknown");

  await page.getByText("Geometry and test rate", { exact: true }).click();
  await page.getByLabel("Support span (mm)").fill(useActualDataset ? "68" : "64");
  await page.getByLabel("Width (mm)").fill(useActualDataset ? "8" : "10");
  await page.getByLabel("Depth (mm)").fill("4");
  await page.getByLabel("Test rate (mm/min)").fill(useActualDataset ? "10" : "2");

  await page.getByText("Evidence, cohort and source lineage", { exact: true }).click();
  await page.locator(".flex-setup-fields").getByLabel("Evidence type").selectOption("raw_measurement");
  await page.getByLabel("Study ID").fill(useActualDataset ? "10.7910/DVN/1ARRM2" : "E2E-published-fixture");
  await page.getByLabel("Group ID").fill(useActualDataset ? specimenId.split("_").slice(0, -1).join("_") : "E2E-published-group");
  await page.locator(".flex-setup-fields").getByLabel("Material / structure form").selectOption(useActualDataset ? "solid_fdm" : "unknown");
  if (useActualDataset) {
    await page.locator(".flex-setup-fields").getByLabel("Material name").fill(materialName);
    await page.locator(".flex-setup-fields").getByLabel("Source location or path").fill(actualPath!);
    await page.getByText("Print process", { exact: true }).click();
    await page.locator(".flex-setup-fields").getByLabel("Layer height (mm)").fill(layerHeight);
    await page.locator(".flex-setup-fields").getByLabel("Infill (%)").fill("100");
  }

  await page.getByText("Map the native channels", { exact: true }).click();
  await page.getByLabel("Text encoding").selectOption("cp1252");
  await page.getByLabel("CSV delimiter").selectOption({ label: "Tab" });
  await page.getByLabel("CSV decimal mark").selectOption(".");
  await page.getByLabel("Header source row").fill(String(sourceRows.header));
  await page.getByLabel("Units source row").fill(String(sourceRows.units));
  await page.getByLabel("Time column").fill("Zeit");
  await page.getByLabel("Time unit").selectOption("s");
  await page.getByLabel("Force column").fill("Standardkraft");
  await page.getByLabel("Force unit").selectOption("N");
  await page.getByLabel("Compression sign").selectOption("positive");
  await page.getByLabel("Direct/source displacement column").fill("Verformung");
  await page.getByLabel("Crosshead displacement column").fill("");
  await page.getByLabel("Displacement unit").selectOption("mm");
  await page.getByLabel("Downward displacement sign").selectOption("positive");

  await page.getByText("Declare the loading window", { exact: true }).click();
  await page.getByLabel("Contact source row").fill(String(sourceRows.first));
  await page.getByLabel("Origin source row").fill(String(sourceRows.first));
  await page.getByLabel("First loading source row").fill(String(sourceRows.first));
  await page.getByLabel("Last loading source row").fill(String(sourceRows.last));
  await page.getByLabel("Stop reason").selectOption("acquisition_ended");
  await page.getByLabel("Maximum sample gap (s)").fill("2");

  await page.getByText("Instrument and fixture evidence", { exact: true }).click();
  await page.getByLabel("Instrument ID").fill(useActualDataset ? "published Zwick/Roell Z250" : "generated UI fixture");
  await page.getByLabel("Fixture ID").fill("published three-point-bend fixture");
  await page.getByLabel("Displacement method").selectOption("published_export");
  await page.getByLabel("Displacement reference").fill("Published Verformung column; sensor reference unverified");

  await page.getByLabel("Publication citation").fill(citation);
  await page.getByLabel("Dataset DOI or URL").fill(datasetUri);
  await page.getByLabel("Source file or record ID").fill(filename);
  await page.getByLabel("Dataset license status").selectOption(useActualDataset ? "unverified" : "unknown");
  await page.getByLabel("Geometry basis").selectOption("inferred");
  await page.getByLabel("Geometry evidence reference").fill(geometryEvidence);
  await page.getByText("Documented events and exclusions", { exact: true }).click();
  const peakToggle = page.getByLabel("Documented material peak");
  if (await peakToggle.isChecked()) await peakToggle.uncheck();

  await page.getByRole("button", { name: "Review inputs" }).click();
  const preview = page.getByRole("region", { name: "Verified import preview" });
  await expect(page.getByRole("heading", { name: "Ready to analyze the specimen" })).toBeVisible();
  await expect(preview.locator("p").first()).toContainText(new RegExp(`^${expectedSamples.toLocaleString("en-GB")} samples`));
  await page.getByText("Preview the first normalized rows", { exact: true }).click();
  await expect(preview).toContainText(`Row ${sourceRows.first}`);

  await page.getByRole("button", { name: "Analyze flexure" }).click();
  const result = page.getByRole("region", { name: `Flexure results for ${specimenId}` });
  await expect(result).toBeVisible({ timeout: 30_000 });
  await expect(result.locator(".origin-label").first()).toHaveText("Published reference data");
  await expect(result.getByRole("note")).toContainText(citation);
  await expect(result).toContainText(filename);
  await result.getByText("Run inputs, evidence and provenance", { exact: true }).click();
  await expect(result.getByText(geometryEvidence, { exact: true })).toBeVisible();
  await expect(result).toContainText(useActualDataset ? "Span 68 mm · Width 8 mm · Depth 4 mm" : "Span 64 mm · Width 10 mm · Depth 4 mm");
  await expect(result).toContainText("Geometry basis · inferred");
  await expect(result).toContainText(useActualDataset ? "Dataset license status: unverified." : "Dataset license status: unknown.");
  await expect(result).toContainText("These external measurements can exercise file mapping and reduction.");
  const strength = result.locator(".flex-summary .flex-metric")
    .filter({ has: page.getByRole("heading", { name: "Qualified flexural strength (nominal)" }) });
  await expect(strength).toContainText("Unavailable");
  await expect(strength).toContainText("published data not eligible for project strength.");

  await result.getByRole("button", { name: "Attach run to study" }).click();
  await page.getByRole("button", { name: "Save study on host" }).click();
  await expect(page.getByRole("alert").filter({ hasText: "Study saved on the desktop" })).toBeVisible();
  await page.getByRole("button", { name: "Open a saved run" }).click();
  const comparison = page.getByText("Compare flat and upright configurations", { exact: true });
  await expect(comparison).toBeVisible();
  await comparison.click();
  const originOptions = await page.getByLabel("Comparison data origin").locator("option").allTextContents();
  expect(originOptions).toEqual(["Laboratory data", "Synthetic test data"]);
  const campaignOptions = await page.getByLabel("Comparison campaign").locator("option").allTextContents();
  expect(campaignOptions).toEqual(["Select a campaign"]);
});
