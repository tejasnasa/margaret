import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";
import { revealAllTurns, stubDemoOffline } from "./helpers";

async function expectNoSeriousViolations(page: Page, context: string) {
  const results = await new AxeBuilder({ page })
    .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"])
    .analyze();
  const serious = results.violations.filter(
    (violation) => violation.impact === "serious" || violation.impact === "critical",
  );
  const summary = serious.map((violation) => ({
    id: violation.id,
    impact: violation.impact,
    description: violation.description,
    nodes: violation.nodes.slice(0, 4).map((node) => ({
      target: node.target,
      summary: node.failureSummary,
    })),
  }));
  expect(serious, `${context}: ${JSON.stringify(summary, null, 2)}`).toEqual([]);
}

test.describe("accessibility", () => {
  test("welcome, guided demo, support path and debrief have no serious axe violations", async ({
    page,
  }) => {
    await stubDemoOffline(page);
    await page.goto("/");
    await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
    await expectNoSeriousViolations(page, "welcome");

    await page.getByRole("button", { name: /watch guided demo/i }).click();
    await expect(page.getByTestId("demo-badge")).toBeVisible();
    await expectNoSeriousViolations(page, "guided demo");

    await page.getByRole("button", { name: "When the student is distressed", exact: true }).click();
    await revealAllTurns(page, "support_example");
    await expect(page.getByText("Practice coach").first()).toBeVisible();
    await expectNoSeriousViolations(page, "guided demo coach mode");

    await page.getByRole("button", { name: "View debrief" }).click();
    await expect(page.getByTestId("debrief-screen")).toBeVisible();
    await expectNoSeriousViolations(page, "support debrief");
  });

  test("live room previews and the pause dialog have no serious axe violations", async ({
    page,
  }) => {
    await page.goto("/preview?state=live");
    await expect(page.getByRole("heading", { name: "A conversation with Margaret" })).toBeVisible();
    await expect(page.getByTestId("practice-lens")).toBeVisible();
    await expectNoSeriousViolations(page, "live preview with lens");

    await page.goto("/preview?state=coach");
    await expect(page.getByTestId("mode-banner")).toContainText("Coach mode · out of role-play");
    await expectNoSeriousViolations(page, "coach preview");

    await page.goto("/preview?state=support");
    const dialog = page.getByRole("dialog", { name: /let's pause here/i });
    await expect(dialog).toBeVisible();
    await expectNoSeriousViolations(page, "support dialog");
  });
});
