import type { Page } from "@playwright/test";
import demo from "../lib/demo-fallback.json";

export const demoPayload = demo;

export function scenarioById(id: string) {
  const scenario = demo.scenarios.find((item) => item.id === id);
  if (!scenario) throw new Error(`Unknown demo scenario: ${id}`);
  return scenario;
}

/**
 * Stub the optional server demo endpoint so E2E always exercises the bundled fallback.
 * The guided demo is specifically designed to work with no API running.
 */
export async function stubDemoOffline(page: Page) {
  await page.route("**/api/demo", (route) =>
    route.fulfill({
      status: 503,
      contentType: "text/plain",
      body: "offline during E2E",
    }),
  );
}

export async function openGuidedDemo(page: Page, scenarioId = "main") {
  await stubDemoOffline(page);
  await page.goto("/");
  await page.getByRole("button", { name: /watch guided demo/i }).click();
  await page.getByTestId("demo-badge").waitFor();

  if (scenarioId !== "main") {
    const label = scenarioById(scenarioId).label;
    await page.getByRole("button", { name: label, exact: true }).click();
  }
}

export async function revealAllTurns(page: Page, scenarioId = "main") {
  const scenario = scenarioById(scenarioId);
  for (let index = 0; index < scenario.turns.length - 1; index += 1) {
    await page.getByRole("button", { name: "Next turn" }).click();
  }
}

export async function expectNoHorizontalOverflow(page: Page) {
  const metrics = await page.evaluate(() => {
    const doc = document.documentElement;
    return {
      scrollWidth: doc.scrollWidth,
      clientWidth: doc.clientWidth,
      innerWidth: window.innerWidth,
    };
  });
  if (metrics.scrollWidth > metrics.innerWidth + 1) {
    throw new Error(
      `Horizontal overflow at ${metrics.innerWidth}px: scrollWidth=${metrics.scrollWidth}, clientWidth=${metrics.clientWidth}`,
    );
  }
}
