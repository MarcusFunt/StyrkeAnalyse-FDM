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

async function revealOtherTools(page: Page): Promise<void> {
  const toggle = page.getByRole("button", { name: "Other tools", exact: true });
  if (await toggle.getAttribute("aria-expanded") === "false") await toggle.click();
}

async function importFixture(page: Page): Promise<void> {
  await revealOtherTools(page);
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

test("bending opens first and tensile tools are collapsed but still linkable", async ({ page }) => {
  await page.goto("/");
  const nav = page.getByRole("navigation", { name: "Study navigation" });
  const title = page.getByRole("heading", { level: 1 });
  const other = nav.getByRole("button", { name: "Other tools" });
  await expect(title).toHaveText("Three-point bending");
  await expect(nav.getByRole("button", { name: "Three-point bending" })).toHaveAttribute("aria-current", "page");
  await expect(other).toHaveAttribute("aria-expanded", "false");
  await expect(nav.getByRole("button", { name: "Tensile data and setup" })).toHaveCount(0);
  await expect(page.getByRole("button", { name: "Open a saved run" })).toBeVisible();
  await page.getByRole("button", { name: "Open a saved run" }).click();
  await expect(page).toHaveURL(/#\/flexure\/library$/);

  await other.focus();
  await page.keyboard.press("Enter");
  await expect(other).toHaveAttribute("aria-expanded", "true");
  await nav.getByRole("button", { name: "Tensile data and setup" }).click();
  await expect(title).toHaveText("Data & setup");
  await expect(page).toHaveURL(/#\/data$/);
  for (const [hash, heading] of [["results", "Results explorer"], ["fem", "Isotropic tensile FEM"], ["overview", "Study overview"]]) {
    await page.goto("/#/" + hash);
    await expect(title).toHaveText(heading);
  }
  await expect(page.getByLabel("Study name")).toBeVisible();
  await expect(page.getByText("Tensile analysis and modeling", { exact: true })).toHaveCount(0);
  await page.goto("/");
  await expect(title).toHaveText("Three-point bending");
});

test("bending analysis works when HTTP LAN omits Web Crypto APIs", async ({ page }) => {
  // Plain HTTP on a LAN lacks randomUUID and subtle but retains getRandomValues.
  await page.addInitScript(() => {
    Object.defineProperty(window.crypto, "randomUUID", { value: undefined, configurable: true });
    Object.defineProperty(window.crypto, "subtle", { value: undefined, configurable: true });
  });

  await page.goto("/");
  expect(await page.evaluate(() => [typeof window.crypto.randomUUID, typeof window.crypto.subtle])).toEqual(["undefined", "undefined"]);
  await expect(page.getByRole("heading", { name: "Three-point bending", exact: true })).toBeVisible();
  await page.getByRole("button", { name: "Load synthetic example" }).click();
  await page.locator("summary").getByText("Inspect original file lines", { exact: true }).click();
  const raw = page.getByRole("region", { name: "Original source file lines" });
  await expect(raw.getByText(/time_s,force_N,midspan_mm/)).toBeVisible();
  await page.getByRole("button", { name: "Review inputs" }).click();
  await expect(page.getByRole("heading", { name: "File checks passed" })).toBeVisible();
  await page.getByText("Check the mapped loading window", { exact: true }).click();
  await expect(page.getByText(/Largest mapped load.*row 6.*120 N/)).toBeVisible();
  const setupWidth = await page.locator(".flex-setup-fields").evaluate((element) => ({
    setup: element.getBoundingClientRect().width,
    panel: element.closest(".panel")?.getBoundingClientRect().width ?? 0,
  }));
  expect(setupWidth.setup).toBeGreaterThan(setupWidth.panel * 0.75);
  await page.getByRole("button", { name: "Analyze flexure" }).click();
  const result = page.getByRole("region", { name: "Flexure results for SYN-001" });
  await expect(result).toBeVisible({ timeout: 30_000 });
  await expect(result.locator(".flex-summary").getByText("120 N", { exact: true })).toBeVisible();
  await expect(result.locator(".flex-summary").getByText("72 MPa", { exact: true })).toBeVisible();
});

test("import, analyse, save, reload, and check accessibility", async ({ page, request }) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { name: "Three-point bending", exact: true })).toBeVisible();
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
  await revealOtherTools(page);
  await page.getByRole("button", { name: "Tensile results", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Results explorer" })).toBeVisible();
});

test("save conflicts preserve the draft and allow a copy", async ({ page, request }) => {
  await page.goto("/");
  await importFixture(page);
  await page.getByRole("button", { name: "Overview" }).click();
  await page.getByLabel("Study name").fill("Conflict baseline");
  await page.getByRole("button", { name: "Save study on host" }).click();
  await expect(page.getByRole("status").filter({ hasText: "Study saved on this host" })).toBeVisible();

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
  await expect(page.getByRole("status").filter({ hasText: "saved as a separate study" })).toBeVisible();
});

test("trash, retention, restore, and permanent deletion are accessible", async ({ page }) => {
  await page.goto("/");
  await importFixture(page);
  await page.getByRole("button", { name: "Overview" }).click();
  await page.getByLabel("Study name").fill("Retention check");
  await page.getByRole("button", { name: "Save study on host" }).click();
  await expect(page.getByRole("status").filter({ hasText: "Study saved on this host" })).toBeVisible();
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
  await revealOtherTools(page);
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
  await revealOtherTools(page);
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
  await revealOtherTools(page);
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
  await revealOtherTools(page);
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
  await revealOtherTools(page);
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
  await page.goto("/#/overview");
  await page.getByRole("button", { name: "Start a bending test" }).click();
  await expect(page.getByText("Choose a source data file or load the synthetic example to begin.")).toBeVisible();
  await page.getByRole("button", { name: "Load synthetic example" }).click();
  await expect(page.getByText(/original JSON bytes are not uploaded or retained/i)).toBeVisible();
  await expect(page.getByText("Built-in example loaded: golden.csv (no local file selected).")).toBeVisible();
  await page.getByText("Map the native channels", { exact: true }).click();
  await expect(page.getByLabel("Text encoding")).toHaveValue("utf-8-sig");
  await expect(page.getByLabel("Header source row")).toHaveValue("1");
  await page.getByRole("button", { name: "Review inputs" }).click();
  await expect(page.getByRole("heading", { name: "File checks passed" })).toBeVisible();
  await page.getByRole("button", { name: "Analyze flexure" }).click();
  const heading = page.getByRole("heading", { name: "Flexure results for SYN-001" });
  await expect(heading).toBeVisible({ timeout: 30_000 });
  const result = page.getByRole("region", { name: "Flexure results for SYN-001" });
  const summary = result.locator(".flex-summary");
  await expect(summary.getByRole("heading", { name: "Synthetic flexural strength (rule outcome)" })).toBeVisible();
  await expect(summary.getByText("120 N", { exact: true })).toBeVisible();
  await expect(summary.getByText("72 MPa", { exact: true })).toBeVisible();
  await expect(summary.getByText("3,000 MPa", { exact: true })).toBeVisible();
  await expect(result.getByRole("button", { name: "Observed peak · row 6" })).toBeVisible();
  await result.getByText("Run inputs, evidence and provenance", { exact: true }).click();
  await expect(result.getByText("Raw data file: golden.csv", { exact: true })).toBeVisible();
  await expect(result.getByText("Metadata source filename: golden.json · sealed parameters are canonicalized.", { exact: true })).toBeVisible();
  await expect(result.getByRole("button", { name: "Loading window" })).toHaveAttribute("aria-pressed", "true");
  await result.getByText("Inspect trace rows", { exact: true }).click();
  await expect(result.locator("#flex-trace-row-9")).toHaveCount(0);
  await result.getByRole("button", { name: "Full trace", exact: true }).click();
  await expect(result.locator("#flex-trace-row-9")).toContainText("-900");
  await expect(result.locator("#flex-trace-row-9")).toContainText("Outside loading window");
  const source = result.getByRole("link", { name: "Download original data file" });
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
  await expect(page.getByRole("status").filter({ hasText: "Study saved on this host" })).toBeVisible();
  const { studies } = await (await request.get("/api/studies")).json();
  const workspace = await (await request.get("/api/studies/" + studies[0].id)).json();
  expect(workspace.flexure_run_ids).toEqual([runUrl.split("/").at(-1)]);
  await page.getByRole("button", { name: "Open a saved run" }).click();
  const comparison = page.getByText("Compare flat and upright configurations", { exact: true });
  await expect(comparison).toBeVisible();
  await comparison.click();
  await expect(page.getByRole("status").filter({ hasText: "No successful laboratory runs are attached" })).toBeVisible();
  await page.getByLabel("Comparison data origin").selectOption("synthetic");
  await page.getByLabel("Comparison campaign").selectOption("SYN-BEND");
  await expect(page.getByLabel("Flat configuration").locator("option")).toHaveCount(2);
  await page.getByLabel("Flat configuration").selectOption("SYN-DENSE-FLAT");
  await expect(page.getByLabel("Upright configuration").locator("option")).toHaveCount(1);
  await expect(page.getByRole("status").filter({ hasText: "needs a successful flat run and a successful upright run" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Compare declared pair" })).toBeDisabled();
  await page.screenshot({ path: testInfo.outputPath("flexure-comparison-guidance.png") });
  await page.getByRole("button", { name: "Open SYN-001" }).first().click();
  await expect(heading).toBeVisible();
  await page.goto(runUrl);
  await page.reload();
  await expect(heading).toBeVisible();
  await expect(page.getByText("Runner online", { exact: true })).toBeVisible();
  await page.screenshot({ path: testInfo.outputPath("flexure-results.png"), fullPage: true });
  await expectNoSeriousA11yViolations(page);
});

test("separates GUI availability from an unavailable runner and recovers", async ({ page }) => {
  await page.route("**/api/runner-status", (route) => route.fulfill({
    status: 503,
    json: { error: "The scientific runner is unavailable" },
  }));
  await page.goto("/#/overview");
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


test("reduces a Danish-locale export with signed kN, units row, and preamble", async ({ page, request }) => {
  const values = JSON.parse(await readFile("../examples/flexure/golden.json", "utf8"));
  const lines = (await readFile("../examples/flexure/golden.csv", "utf8")).trim().split("\n");
  const headings = "Tid;Kraft;Nedbøjning;Slæde";
  const csvNumber = (n: number) => String(n).replace(".", ",");
  const data = lines.slice(1).map((line) => {
    const [time, force, midspan, crosshead] = line.split(",").map(Number);
    return [time * 1000, -force / 1000, -midspan, -crosshead].map(csvNumber).join(";");
  });
  const raw = Buffer.from(["Bøjningsmåling;syntetisk prøve", "Maskine;eksempel", headings,
    "ms;kN;mm;mm", ...data].join("\r\n") + "\r\n", "latin1");
  Object.assign(values, { specimen_id: "SYN-DA-001", raw_run_id: "SYN-DA-RAW-001" });
  Object.assign(values.csv, {
    encoding: "cp1252", delimiter: ";", decimal: ",", header_line: 3, unit_row: 4,
    time_column: "Tid", time_unit: "ms", force_column: "Kraft", force_unit: "kN",
    direct_column: "Nedbøjning", crosshead_column: "Slæde",
    compression: "negative", downward: "negative",
  });
  for (const key of ["contact_row", "origin_row", "loading_start_row", "loading_end_row"]) values.window[key] += 3;
  values.peak_event.row += 3;
  await page.goto("/");
  await page.getByLabel("Raw data file").setInputFiles({
    name: "boejning.csv", mimeType: "text/csv", buffer: raw,
  });
  await page.getByLabel("Flexure metadata JSON").setInputFiles({
    name: "boejning.json", mimeType: "application/json", buffer: Buffer.from(JSON.stringify(values)),
  });
  await page.locator("summary").getByText("Inspect original file lines", { exact: true }).click();
  const original = page.getByRole("region", { name: "Original source file lines" });
  await expect(original.getByText(headings, { exact: true })).toBeVisible();
  await expect(original.getByText("ms;kN;mm;mm", { exact: true })).toBeVisible();
  await expect(original.getByText("4000;-0,12;-3,8;-3,8", { exact: true })).toBeVisible();
  await page.getByRole("button", { name: "Review inputs" }).click();
  await expect(page.getByRole("heading", { name: "File checks passed" })).toBeVisible();
  await expect(page.getByText(/loading rows 5–11/)).toBeVisible();
  await page.getByText("Check the mapped loading window", { exact: true }).click();
  await expect(page.getByText(/Largest mapped load.*row 9.*120 N/)).toBeVisible();
  await page.getByRole("button", { name: "Analyze flexure" }).click();
  const result = page.getByRole("region", { name: "Flexure results for SYN-DA-001" });
  await expect(result.getByText("120 N", { exact: true }).first()).toBeVisible();
  await expect(result.getByRole("button", { name: "Observed peak · row 9" })).toBeVisible();
  await expect(result.locator(".flex-summary").getByText("3,000 MPa", { exact: true })).toBeVisible();
  await result.getByText("Run inputs, evidence and provenance", { exact: true }).click();
  const source = result.getByRole("link", { name: "Download original data file" });
  const response = await request.get((await source.getAttribute("href"))!);
  expect(await response.body()).toEqual(raw);
});

test("reuses CSV format without carrying specimen or calibration evidence to a new file", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: "Load synthetic example" }).click();
  await page.getByText("Map the native channels", { exact: true }).click();
  const oldTimeColumn = await page.getByLabel("Time column", { exact: true }).inputValue();
  const pendingDownload = page.waitForEvent("download");
  await page.getByRole("button", { name: "Download CSV mapping preset" }).click();
  const downloaded = await pendingDownload;
  const file = await readFile(await downloaded.path());
  const preset = JSON.parse(file.toString("utf8"));
  expect(Object.keys(preset).sort()).toEqual(["csv", "format", "version"]);
  expect(preset.csv.time_column).toBe(oldTimeColumn);
  expect(preset.csv).not.toHaveProperty("allow_exact_time_duplicates");

  await page.getByLabel("Raw data file").setInputFiles({
    name: "new-run.csv", mimeType: "text/csv", buffer: Buffer.from("t,F,d\n0,0,0\n1,2,0.1\n"),
  });
  const review = page.getByRole("button", { name: "Review inputs" });
  await expect(review).toBeDisabled();
  await page.getByRole("button", { name: "Keep mapping and start fresh" }).click();
  await expect(page.getByLabel("Specimen ID", { exact: true })).toHaveValue("");
  await expect(page.getByRole("combobox", { name: "Data origin", exact: true })).toHaveValue("");
  await expect(page.getByLabel("Time column", { exact: true })).toHaveValue(oldTimeColumn);
  await page.getByText("Declare the loading window", { exact: true }).click();
  await expect(page.getByLabel("Contact source row", { exact: true })).toHaveValue("");
  await page.getByLabel("Time column", { exact: true }).fill("t");
  await page.getByLabel("Import CSV mapping preset").setInputFiles({
    name: downloaded.suggestedFilename(), mimeType: "application/json", buffer: file,
  });
  await expect(page.getByLabel("Time column", { exact: true })).toHaveValue(oldTimeColumn);
  await expect(page.getByLabel("Specimen ID", { exact: true })).toHaveValue("");
  await expect(page.getByText("CSV mapping applied.", { exact: false })).toBeVisible();
});


test("published flexure flow records source, maps a units row, and stays out of project comparisons", async ({ page, request }) => {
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
    "0\t0\t0",
    "0.5\t0.015\t20",
    "1.0\t0.030\t40",
    "1.5\t0.045\t60",
    "2.0\t0.060\t80",
    "2.5\t0.075\t100",
    "3.0\t0.090\t120",
    "3.5\t0.105\t110",
  ].join("\r\n"), "utf8");
  const sourceRows = useActualDataset ? { header: 9, units: 10, first: 11, last: 2283 } : {
    header: 3, units: 4, first: 5, last: 13,
  };
  const expectedSamples = useActualDataset ? 2273 : 9;
  const specimenId = useActualDataset ? "PLA_0.2_III_1" : "PUB-E2E-001";
  const campaignId = useActualDataset ? "PUB-DVN-1ARRM2" : "E2E-PUBLISHED-FIXTURE";
  const citation = useActualDataset
    ? "Polymers 14(9), Article 1694 (2022), DOI 10.3390/polym14091694"
    : "Generated GUI fixture only; not a published experiment";
  const datasetUri = useActualDataset
    ? "https://doi.org/10.7910/DVN/1ARRM2"
    : "https://example.org/generated-published-origin-ui-fixture";
  const geometryEvidence = useActualDataset
    ? "https://doi.org/10.3390/polym14091694#sec2"
    : "Generated fixture dimensions; not a physical measurement";

  await page.goto("/#/overview");
  await page.getByRole("button", { name: "Start a bending test" }).click();
  await page.getByRole("button", { name: "Load synthetic example" }).click();
  await page.getByLabel("Raw data file").setInputFiles({
    name: filename,
    mimeType: "text/plain",
    buffer: input,
  });

  await page.getByLabel("Data origin").selectOption("published");
  await page.getByLabel("Campaign ID").fill(campaignId);
  await page.getByLabel("Specimen ID").fill(specimenId);
  await page.getByLabel("Configuration ID").fill("published-reference-check");
  await page.getByLabel("Print batch ID").fill("external-batch-unknown");
  await page.getByLabel("Build orientation").selectOption("unknown");
  await page.getByLabel("Specimen profile").selectOption("unknown");

  await page.getByText("Geometry and test rate", { exact: true }).click();
  await page.getByLabel("Support span (mm)").fill(useActualDataset ? "68" : "64");
  await page.getByLabel("Width (mm)").fill(useActualDataset ? "4" : "10");
  await page.getByLabel("Depth (mm)").fill(useActualDataset ? "8" : "4");
  await page.getByLabel("Test rate (mm/min)").fill("2");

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

  await page.getByText("Instrument, fixture and evidence", { exact: true }).click();
  await page.getByLabel("Instrument ID").fill(useActualDataset ? "published Zwick/Roell Z250" : "generated UI fixture");
  await page.getByLabel("Fixture ID").fill("published three-point-bend fixture");
  await page.getByLabel("Displacement method").selectOption("published_export");
  await page.getByLabel("Displacement reference").fill("Published Verformung column; sensor reference unverified");

  await page.getByLabel("Publication citation").fill(citation);
  await page.getByLabel("Dataset DOI or URL").fill(datasetUri);
  await page.getByLabel("Source file or record ID").fill(filename);
  await page.getByLabel("Dataset license status").selectOption(useActualDataset ? "unverified" : "unknown");
  await page.getByLabel("Geometry basis").selectOption(useActualDataset ? "publication_reported" : "inferred");
  await page.getByLabel("Geometry evidence reference").fill(geometryEvidence);
  await page.getByText("Documented events and exclusions", { exact: true }).click();
  const peakToggle = page.getByLabel("Documented material peak");
  if (await peakToggle.isChecked()) await peakToggle.uncheck();
  await expect(page.getByRole("button", { name: "Review inputs" })).toBeDisabled();
  await page.getByRole("button", { name: "Use current metadata for this file" }).click();

  if (!useActualDataset) {
    await page.getByRole("button", { name: "Review inputs" }).click();
    await expect(page.getByText("timestamps must increase in acquisition order at row 6")).toBeVisible();
    await page.getByLabel("Allow exact repeated rows at the same timestamp").check();
  }
  await page.getByRole("button", { name: "Review inputs" }).click();
  const preview = page.getByRole("region", { name: "Verified import preview" });
  await expect(page.getByRole("heading", { name: "File checks passed" })).toBeVisible();
  await expect(preview.locator("p").first()).toContainText(new RegExp(`^${expectedSamples.toLocaleString("en-GB")} samples`));
  await page.getByText("Preview the first normalized rows", { exact: true }).click();
  await expect(preview).toContainText(`Row ${sourceRows.first}`);
  if (!useActualDataset) {
    await expect(preview).toContainText("Exact repeated timestamp rows kept in acquisition order: 1.");
  }

  await page.getByRole("button", { name: "Analyze flexure" }).click();
  const result = page.getByRole("region", { name: `Flexure results for ${specimenId}` });
  await expect(result).toBeVisible({ timeout: 30_000 });
  await expect(result.locator(".origin-label").first()).toHaveText("Published reference data");
  await expect(result.getByRole("note")).toContainText(citation);
  await expect(result).toContainText(filename);
  await result.getByText("Run inputs, evidence and provenance", { exact: true }).click();
  await expect(result.getByText(geometryEvidence, { exact: true })).toBeVisible();
  await expect(result).toContainText(useActualDataset ? "Span 68 mm · Width 4 mm · Depth 8 mm" : "Span 64 mm · Width 10 mm · Depth 4 mm");
  await expect(result).toContainText(useActualDataset ? "Geometry basis · reported by publication" : "Geometry basis · inferred");
  await expect(result).toContainText(useActualDataset ? "Dataset license status: unverified." : "Dataset license status: unknown.");
  await expect(result).toContainText("These external measurements can exercise file mapping and reduction.");
  const headline = result.locator(".flex-summary");
  const nominalStress = headline.locator(".flex-metric")
    .filter({ has: page.getByRole("heading", { name: "Observed peak nominal stress" }) });
  await expect(nominalStress.locator("strong")).toHaveText(/^[\d.,]+ MPa$/);
  await expect(headline.getByRole("heading", { name: /flexural strength/i })).toHaveCount(0);
  await result.getByText("Strength and chord", { exact: false }).click();
  const qualified = result.locator(".flex-metric-rows details")
    .filter({ has: page.locator("summary").filter({ hasText: "Project-qualified flexural strength" }) });
  await expect(qualified.locator("summary")).toContainText("Unavailable");
  await qualified.locator("summary").click();
  await expect(qualified).toContainText("published data not eligible for project strength.");
  const referenceRunId = page.url().split("/").at(-1);
  const forbidden = await request.post("/api/flexure/compare", { data: {
    run_ids: [referenceRunId],
    comparison: { campaign_id: campaignId, flat_configuration_id: "flat", upright_configuration_id: "upright", evidence_id: "reference-only" },
  } });
  expect(forbidden.status()).toBe(422);
  expect((await forbidden.json()).error).toMatch(/published reference runs.*not eligible/i);

  await result.getByRole("button", { name: "Attach run to study" }).click();
  await page.getByRole("button", { name: "Save study on host" }).click();
  await expect(page.getByRole("status").filter({ hasText: "Study saved on this host" })).toBeVisible();
  await page.getByRole("button", { name: "Open a saved run" }).click();
  const comparison = page.getByText("Compare flat and upright configurations", { exact: true });
  await expect(comparison).toBeVisible();
  await comparison.click();
  const originOptions = await page.getByLabel("Comparison data origin").locator("option").allTextContents();
  expect(originOptions).toEqual(["Laboratory data", "Synthetic test data"]);
  const campaignOptions = await page.getByLabel("Comparison campaign").locator("option").allTextContents();
  expect(campaignOptions).toEqual(["Select a campaign"]);
});

test("compare a sealed flat/upright pair and export the matched evidence", async ({ page, request }, testInfo) => {
  const csv = await readFile("../examples/flexure/golden.csv", "utf8");
  const metadata = JSON.parse(await readFile("../examples/flexure/golden.json", "utf8"));
  for (const [orientation, force] of [["flat", 120], ["upright", 110]] as const) {
    const source = Buffer.from(csv.replace("4,120", "4," + force));
    const data = {
      operation: "flexural",
      input_file: {
        filename: orientation + "-synthetic.csv",
        media_type: "text/csv", sha256: createHash("sha256").update(source).digest("hex"),
        content_base64: source.toString("base64"),
      },
      parameters: {
        ...metadata, orientation, specimen_id: "COMPARE-" + orientation, raw_run_id: "COMPARE-RAW-" + orientation,
        configuration_id: "COMPARE-" + orientation, campaign_id: "COMPARE-ISOLATED-CAMPAIGN",
      },
    };
    const accepted = await request.post("/api/runs", { data });
    expect(accepted.status()).toBe(202);
    await waitForJob(request, (await accepted.json()).job.id);
  }
  await page.goto("/#/flexure/library");
  for (const orientation of ["flat", "upright"]) {
    await page.getByRole("button", { name: "Open COMPARE-" + orientation, exact: true }).click();
    await page.getByRole("button", { name: "Attach run to study" }).click();
    await page.getByRole("button", { name: "Open a saved run", exact: true }).click();
  }
  await page.getByText("Compare flat and upright configurations", { exact: true }).click();
  await page.getByLabel("Comparison data origin").selectOption("synthetic");
  await page.getByLabel("Comparison campaign").selectOption("COMPARE-ISOLATED-CAMPAIGN");
  await page.getByLabel("Flat configuration").selectOption("COMPARE-flat");
  await page.getByLabel("Upright configuration").selectOption("COMPARE-upright");
  await page.getByLabel("Declared-pair evidence reference").fill("E2E synthetic matched pair");
  await page.getByRole("button", { name: "Compare declared pair" }).click();
  await page.getByLabel("Comparison metric").selectOption("peak_force_n");
  await expect(page.getByText("Upright minus flat", { exact: true }).locator("..")).toContainText("-10 N");
  const graph = page.getByRole("img", { name: /Observed peak force: flat and upright specimens/ });
  await expect(graph).toBeVisible();
  await expect(graph.locator("circle > title")).toHaveText(["COMPARE-flat: 120 N", "COMPARE-upright: 110 N"]);
  const svgDownload = page.waitForEvent("download");
  await page.getByRole("button", { name: "Download matched figure (SVG)" }).click();
  const figure = await svgDownload;
  expect(figure.suggestedFilename()).toBe("flexure-COMPARE-ISOLATED-CAMPAIGN-peak_force_n-S1.svg");
  const svg = await readFile((await figure.path())!, "utf8");
  const validSvg = await page.evaluate((source) => {
    const doc = new DOMParser().parseFromString(source, "image/svg+xml");
    return !doc.querySelector("parsererror") && doc.documentElement.tagName === "svg";
  }, svg);
  expect(validSvg).toBe(true);
  expect(svg).toContain("Synthetic test data");
  expect(svg).toContain("E2E synthetic matched pair");
  await testInfo.attach("matched-specimen-figure", {body: svg, contentType: "image/svg+xml"});
  await page.setViewportSize({ width: 390, height: 844 });
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390);
  await page.setViewportSize({ width: 1280, height: 900 });
  const download = page.waitForEvent("download");
  await page.getByRole("button", { name: "Download comparison JSON" }).click();
  const file = await (await download).path();
  expect(file).toBeTruthy();
  const exported = JSON.parse(await readFile(file!, "utf8"));
  expect(exported.selected_run_ids).toHaveLength(2);
  expect(exported.pair_evidence_id).toBe("E2E synthetic matched pair");
  expect(exported.report.contrasts).toContainEqual(expect.objectContaining({ metric: "peak_force_n", upright_minus_flat: -10 }));
  const reportDownload = page.waitForEvent("download");
  await page.getByRole("button", { name: "Download comparison report" }).click();
  const markdown = await reportDownload;
  expect(markdown.suggestedFilename()).toBe("flexure-COMPARE-ISOLATED-CAMPAIGN-comparison.md");
  const content = await readFile((await markdown.path())!, "utf8");
  expect(content).toContain("Synthetic software check only");
  expect(content).toContain("E2E synthetic matched pair");
  expect(content).toContain("| Observed peak force | S1 | -10 | N |");
  expect(content).toContain("| Observed peak force | N | S1 | flat | COMPARE-flat | 120 | — | 1 | 0 |");
  for (const id of exported.selected_run_ids) expect(content).toContain(id);

  // The HTTP-only LAN and denied clipboard permissions must still allow copying.
  await page.evaluate(() => {
    Object.defineProperty(navigator, "clipboard", { configurable: true, value: undefined });
  });
  await page.getByRole("button", { name: "Copy report Markdown" }).click();
  const manual = page.getByLabel("Copy the selected report Markdown manually");
  await expect(manual).toBeFocused();
  await expect(manual).toHaveValue(content);
  expect(await manual.evaluate((element: HTMLTextAreaElement) => element.selectionEnd - element.selectionStart)).toBe(content.length);
  await page.getByLabel("Declared-pair evidence reference").fill("Revised evidence");
  await expect(page.getByRole("button", { name: "Download comparison report" })).toHaveCount(0);
  await expect(page.getByRole("button", { name: "Download comparison JSON" })).toHaveCount(0);
  await expect(page.getByRole("button", { name: "Download matched figure (SVG)" })).toHaveCount(0);
});

test("bending replay scrubs both orientations without a WebGL context", async ({ page }) => {
  await page.addInitScript(() => {
    const original = HTMLCanvasElement.prototype.getContext;
    HTMLCanvasElement.prototype.getContext = function (type: string, ...args: unknown[]) {
      if (type.startsWith("webgl")) return null;
      return Reflect.apply(original, this, [type, ...args]);
    } as typeof original;
  });
  const points_mm = [[0, 0, 0], [80, 0, 0], [40, 10, 4]];
  const beam = {
    points_mm,
    surface_triangles: [[0, 1, 2]],
    displacement_mm: [[0, 0, 0], [0, 0, 0], [0, 0, -0.5]],
    axial_stress_mpa: [-3, 0, 6],
    reference_force_n: 25,
  };
  await page.goto("/");
  await page.getByRole("button", { name: "Bending FEM replay", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Bending FEM replay", exact: true })).toBeVisible();
  await page.getByLabel("Replay JSON").setInputFiles({
    name: "replay.json", mimeType: "application/json",
    buffer: Buffer.from(JSON.stringify({
      schema_version: 1,
      geometry: {
        length_mm: 80, width_mm: 10, depth_mm: 4, span_mm: 64,
        left_support_x_mm: 8, right_support_x_mm: 72, nose_x_mm: 40,
      },
      reference_deflection_mm: 0.5,
      cases: { flat: beam, upright: { ...beam, reference_force_n: 15 } },
    })),
  });
  await expect(page.getByText("WebGL2 is unavailable.", { exact: false })).toHaveCount(2);
  await expect(page.locator("p").filter({ hasText: "Nominal SOP chord" })).toContainText("0.085 to 0.427 mm");
  await expect(page.getByText(/The solved displacement covers that window/)).toBeVisible();
  await page.getByRole("slider", { name: "Displacement", exact: true }).fill("0.25");
  await expect(page.getByText("12.5 N", { exact: true })).toBeVisible();
  await expect(page.getByText("7.5 N", { exact: true })).toBeVisible();
  await expect(page.getByText("50 N/mm", { exact: true })).toBeVisible();
  await expect(page.getByText("30 N/mm", { exact: true })).toBeVisible();

  // The replay clock is simulated to test playback deterministically.
  await page.clock.install();
  await page.clock.pauseAt(new Date(Date.now() + 1_000));
  const displacement = page.getByRole("slider", { name: "Displacement", exact: true });
  const chartMarkerX = () => page.getByRole("img", { name: /linear predicted force/iu }).locator("circle").evaluateAll(
    (markers) => markers.map((marker) => Number(marker.getAttribute("cx"))),
  );
  await expect(displacement).toHaveValue("0.25");
  expect(await chartMarkerX()).toEqual([212, 212]);

  await expect(page.getByText(/Illustrative layer lines.*not actual layer height or G-code/)).toBeVisible();
  await page.getByLabel("Layer guides").uncheck();
  await expect(page.getByText(/Illustrative layer lines/)).toHaveCount(0);
  await page.getByLabel("Stress map").uncheck();
  await expect(page.getByText(/Stress map off/)).toBeVisible();
  await expect(page.getByText(/Signed longitudinal stress/)).toHaveCount(0);
  await expect(page.getByText("12.5 N", { exact: true })).toBeVisible();
  await expect(page.getByText("7.5 N", { exact: true })).toBeVisible();
  await page.getByLabel("Stress map").check();
  await expect(page.getByText(/Signed longitudinal stress/)).toBeVisible();

  await page.getByLabel("Playback speed").selectOption("0.5");
  await page.getByRole("button", { name: "Resume" }).click();
  await page.clock.runFor(1_200);
  await page.getByRole("button", { name: "Pause" }).click();
  const pausedAt = Number(await displacement.inputValue());
  expect(pausedAt).toBeGreaterThan(0.33);
  expect(pausedAt).toBeLessThan(0.37);
  await page.clock.runFor(2_000);
  expect(Number(await displacement.inputValue())).toBe(pausedAt);

  await page.getByRole("button", { name: "Resume" }).click();
  await page.getByLabel("Playback speed").selectOption("2");
  await page.clock.runFor(600);
  await expect(page.getByRole("button", { name: "Play again" })).toBeVisible();
  await expect(displacement).toHaveValue("0.5");
  expect(await chartMarkerX()).toEqual([368, 368]);
  await expect(page.getByText("25 N", { exact: true })).toBeVisible();
  await expect(page.getByText("15 N", { exact: true })).toBeVisible();

  await page.getByRole("button", { name: "Play again" }).click();
  await expect(displacement).toHaveValue("0");
  await page.clock.runFor(160);
  expect(Number(await displacement.inputValue())).toBeGreaterThan(0);
  await displacement.fill("0.25");
  await page.clock.runFor(1_800);
  await expect(displacement).toHaveValue("0.25");
  await expect(page.getByRole("button", { name: "Resume" })).toBeVisible();

  await page.getByLabel("Compare at").selectOption("force");
  const load = page.getByRole("slider", { name: "Shared load", exact: true });
  await load.press("End");
  await expect(load).toHaveAttribute("aria-valuetext", "15 N");
  const flat = page.getByRole("article").filter({ has: page.getByRole("heading", { name: "Printed flat" }) });
  const upright = page.getByRole("article").filter({ has: page.getByRole("heading", { name: "Printed upright" }) });
  await expect(flat).toContainText("15 N");
  await expect(flat).toContainText("0.3 mm");
  await expect(upright).toContainText("15 N");
  await expect(upright).toContainText("0.5 mm");
  expect(await chartMarkerX()).toEqual([243.2, 368]);
});
