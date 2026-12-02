import { createHash } from "node:crypto";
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
