import { readFile } from "node:fs/promises";
import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";
import { clearBrowserTestStudies } from "./helpers";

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

test("mobile navigation and storage fit the viewport and remain accessible", async ({ page }) => {
  await page.goto("/");
  for (const name of ["Overview", "Tensile data and setup", "Tensile results", "Three-point bending"]) {
    if (name.startsWith("Tensile")) {
      const other = page.getByRole("button", { name: "Other tools", exact: true });
      if (await other.getAttribute("aria-expanded") === "false") await other.click();
    }
    await page.getByRole("button", { name, exact: true }).click();
    const width = await page.evaluate(() => ({
      viewport: document.documentElement.clientWidth,
      content: document.documentElement.scrollWidth,
    }));
    expect(width.content, `horizontal overflow on ${name}: ${JSON.stringify(width)}`).toBeLessThanOrEqual(width.viewport);
    await page.mouse.move(0, 0);
    await page.waitForTimeout(200);
    const results = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"]).analyze();
    const serious = results.violations.filter((violation) => ["serious", "critical"].includes(violation.impact ?? ""));
    const summary = serious.map((violation) =>
      `${violation.id} (${violation.nodes.length}): ${violation.nodes.slice(0, 25).map((node) => {
        const contrast = node.any.find((check) => check.id === "color-contrast")?.data as { fgColor?: string; bgColor?: string } | undefined;
        return `${node.target.join(" ")} ${contrast?.fgColor ?? ""}/${contrast?.bgColor ?? ""}`;
      }).join("; ")}${violation.nodes.length > 25 ? "; …" : ""}`,
    );
    expect(summary).toEqual([]);
  }
  await page.getByRole("button", { name: "Open saved study" }).click();
  await expect(page.getByRole("region", { name: "Desktop study storage" })).toBeVisible();
  const width = await page.evaluate(() => ({
    viewport: document.documentElement.clientWidth,
    content: document.documentElement.scrollWidth,
  }));
  expect(width.content).toBeLessThanOrEqual(width.viewport);
  await page.mouse.move(0, 0);
  await page.waitForTimeout(200);
  const storageA11y = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"]).analyze();
  expect(storageA11y.violations.filter((violation) => ["serious", "critical"].includes(violation.impact ?? "")).map((violation) => violation.id)).toEqual([]);
});

test("narrow flexure results expose trace rows and metric evidence", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/#/flexure");
  await page.getByRole("button", { name: "Load synthetic example" }).click();
  await page.getByRole("button", { name: "Review inputs" }).click();
  await page.getByRole("button", { name: "Analyze flexure" }).click();
  const result = page.getByRole("region", { name: "Flexure results for SYN-001" });
  await expect(result).toBeVisible({ timeout: 30_000 });
  const peak = result.getByRole("button", { name: "Observed peak · row 6" });
  await peak.focus();
  await page.keyboard.press("Enter");
  await expect(result.locator("#flex-trace-row-6")).toBeFocused();
  await expect(result.getByRole("region", { name: /Normalized trace rows/ })).toHaveAttribute("tabindex", "0");
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390);
});

test("bending results switch axes and download an evidence summary", async ({ page }, testInfo) => {
  await page.goto("/#/flexure");
  await page.getByRole("button", { name: "Load synthetic example" }).click();
  await page.getByRole("button", { name: "Review inputs" }).click();
  await page.getByRole("button", { name: "Analyze flexure" }).click();
  const result = page.getByRole("region", { name: "Flexure results for SYN-001" });
  await expect(result.getByRole("img", { name: /^Force versus deflection/ })).toBeVisible();
  const defaultFigureEvent = page.waitForEvent("download");
  await result.getByRole("button", { name: "Download report figure (SVG)" }).click();
  const defaultFigure = await defaultFigureEvent;
  expect(defaultFigure.suggestedFilename()).toBe("SYN-001-loading-window-force-deflection.svg");
  const defaultSvg = await readFile((await defaultFigure.path())!, "utf8");
  expect(defaultSvg).toContain("Deflection (mm)");
  expect(defaultSvg).toContain("Loading window");
  await testInfo.attach("loading-window-report-figure", {body: defaultSvg, contentType: "image/svg+xml"});
  await result.getByRole("button", { name: "Force vs time" }).click();
  await expect(result.getByRole("img", { name: /^Force versus time/ })).toBeVisible();
  await result.getByText("Work over the loading window", { exact: false }).click();
  const work = result.getByText("Net work over loading window", { exact: false }).first();
  await expect(work).toContainText(/0\.26/);
  const event = page.waitForEvent("download");
  await result.getByRole("button", { name: "Download report summary" }).click();
  const report = await event;
  expect(report.suggestedFilename()).toBe("SYN-001-report.md");
  const reportText = await readFile((await report.path())!, "utf8");
  expect(reportText).toContain("## Worked calculations");
  expect(reportText).toContain("120 × 64 / 4 = 1920 N·mm");
  expect(reportText).toContain("3 × 120 × 64 / (2 × 10 × 4²) = 72 MPa");
  expect(reportText).toContain("29.296875 × 64³ / (4 × 10 × 4³) = 3000 MPa");
  await testInfo.attach("worked-flexure-example", {body: reportText, contentType: "text/markdown"});
  await result.getByRole("button", { name: "Full trace", exact: true }).click();
  const figureEvent = page.waitForEvent("download");
  await result.getByRole("button", { name: "Download report figure (SVG)" }).click();
  const figure = await figureEvent;
  expect(figure.suggestedFilename()).toBe("SYN-001-full-trace-force-time.svg");
  const file = await figure.path();
  expect(file).toBeTruthy();
  const svg = await readFile(file!, "utf8");
  await testInfo.attach("full-trace-report-figure", {body: svg, contentType: "image/svg+xml"});
  const parsed = await page.evaluate((source) => {
    const doc = new DOMParser().parseFromString(source, "image/svg+xml");
    return { error: !!doc.querySelector("parsererror"), width: doc.documentElement.getAttribute("width"),
      labels: Array.from(doc.querySelectorAll("text"), (node) => node.textContent) };
  }, svg);
  expect(parsed.error).toBe(false);
  expect(parsed.width).toBe("940");
  expect(parsed.labels).toEqual(expect.arrayContaining([
    "Force (N)", "Time (s)", "Observed peak", expect.stringContaining("Synthetic"),
    expect.stringContaining("Full trace"), expect.stringMatching(/Raw SHA-256 [a-f0-9]{64}/),
  ]));
});
