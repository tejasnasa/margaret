import { expect, test, type Page } from "@playwright/test";
import {
  expectNoHorizontalOverflow,
  openGuidedDemo,
  revealAllTurns,
  scenarioById,
  stubDemoOffline,
} from "./helpers";

async function activeText(page: Page): Promise<string> {
  return page.evaluate(() => {
    const element = document.activeElement as HTMLElement | null;
    if (!element || element === document.body) return "";
    if (element.getAttribute("tabindex") === "-1") return "";
    if (!element.matches("button, a[href], input, select, textarea, [role='button']")) return "";
    return [
      element.getAttribute("aria-label") ?? "",
      element.innerText ?? "",
      element.textContent ?? "",
    ]
      .join(" ")
      .replace(/\s+/g, " ")
      .trim();
  });
}

async function tabTo(page: Page, matcher: RegExp, maxTabs = 60) {
  for (let index = 0; index < maxTabs; index += 1) {
    if (matcher.test(await activeText(page))) return;
    await page.keyboard.press("Tab");
  }
  throw new Error(`Could not reach focus target ${matcher} within ${maxTabs} tabs`);
}

test.describe("guided demo", () => {
  test("runs offline through every scripted turn, updates the lens, shows debrief and restarts", async ({
    page,
  }) => {
    const pageErrors: string[] = [];
    page.on("pageerror", (error) => pageErrors.push(error.message));

    const main = scenarioById("main");
    await openGuidedDemo(page);

    await expect(page.getByTestId("demo-badge")).toContainText(/not a live AI session/i);
    await expect(page.getByRole("heading", { level: 1 })).toContainText(/watch how the conversation/i);
    await expect(page.getByText(main.turns[0]!.text, { exact: true })).toBeVisible();
    await expect(page.getByText("Polite but reserved")).toBeVisible();

    await page.getByRole("button", { name: "Next turn" }).click();
    await expect(page.getByText(main.turns[1]!.text, { exact: true })).toBeVisible();
    await expect(page.getByTestId("practice-lens")).toContainText("Respectful");
    await expect(page.getByTestId("practice-lens")).toContainText("Cautiously warming");
    await expect(page.getByTestId("practice-lens")).toContainText("Name: Sam");

    for (let index = 2; index < main.turns.length; index += 1) {
      await page.getByRole("button", { name: "Next turn" }).click();
      await expect(page.getByText(main.turns[index]!.text, { exact: true })).toBeVisible();
    }

    await expect(page.getByRole("button", { name: "Next turn" })).toHaveCount(0);
    await expect(page.getByRole("progressbar", { name: "Replay progress" })).toHaveAttribute(
      "aria-valuenow",
      String(main.turns.length),
    );
    const lens = page.getByTestId("practice-lens");
    await expect(lens).toContainText("Name: Sam");
    await expect(lens).toContainText("Offered: get you a warm towel");
    await expect(lens).toContainText(
      "Committed: come back in ten minutes with a warm towel and knock first",
    );

    await page.getByRole("button", { name: "View debrief" }).click();
    await expect(page.getByTestId("debrief-screen")).toBeVisible();
    await expect(page.getByRole("heading", { level: 1, name: main.debrief.headline })).toBeVisible();
    for (const [label, score] of [
      ["Communication", main.debrief.communication.score],
      ["Consent", main.debrief.consent.score],
      ["Dignity", main.debrief.dignity.score],
    ] as const) {
      await expect(page.getByRole("img", { name: `${label} score: ${score} out of 5` })).toBeVisible();
    }
    await expect(page.getByTestId("debrief-support-banner")).toHaveCount(0);
    await expect(page.getByRole("heading", { name: "Next-time tip" })).toBeVisible();
    await expect(page.getByText(/from the guided demo/i)).toBeVisible();

    await page.getByRole("button", { name: "Practise again", exact: true }).click();
    await expect(
      page.getByRole("heading", { level: 1, name: /a respectful conversation starts with listening/i }),
    ).toBeVisible();
    await expectNoHorizontalOverflow(page);
    expect(pageErrors).toEqual([]);
  });

  test("shows the forceful contrast and the coach support path with its debrief", async ({ page }) => {
    await openGuidedDemo(page);

    const forceful = scenarioById("contrast_forceful");
    await page.getByRole("button", { name: forceful.label, exact: true }).click();
    await expect(page.getByRole("button", { name: forceful.label, exact: true })).toHaveAttribute(
      "aria-pressed",
      "true",
    );
    await expect(page.getByText(forceful.turns[0]!.text, { exact: true })).toBeVisible();
    await expect(page.getByTestId("practice-lens")).toContainText("Forceful");
    await expect(page.getByTestId("practice-lens")).toContainText("Guarded and cornered");

    const support = scenarioById("support_example");
    await page.getByRole("button", { name: support.label, exact: true }).click();
    await expect(page.getByRole("heading", { name: support.label })).toBeVisible();
    await expect(page.getByRole("button", { name: "Next turn" })).toBeVisible();

    await revealAllTurns(page, "support_example");
    await expect(page.getByText(support.turns.at(-1)!.text, { exact: true })).toBeVisible();
    await expect(page.getByText("Practice coach").first()).toBeVisible();
    await expect(page.getByTestId("practice-lens")).toContainText("Coach mode · out of role-play");

    await page.getByRole("button", { name: "View debrief" }).click();
    const banner = page.getByTestId("debrief-support-banner");
    await expect(banner).toBeVisible();
    await expect(banner).toContainText("Your wellbeing comes first.");
    await expect(banner).toContainText(/your course trainer/i);
    await expect(banner).toContainText(/your course handbook/i);
    await expect(page.getByRole("heading", { level: 1, name: support.debrief.headline })).toBeVisible();
    await expect(
      page.getByText(/contact your local emergency services or a crisis line/i),
    ).toHaveCount(1);
  });

  test("can complete the whole flow with keyboard only", async ({ page }) => {
    await stubDemoOffline(page);
    await page.goto("/");

    await tabTo(page, /watch guided demo/i);
    await page.keyboard.press("Enter");
    await expect(page.getByTestId("demo-badge")).toBeVisible();

    const main = scenarioById("main");
    for (let index = 0; index < main.turns.length - 1; index += 1) {
      await tabTo(page, /next turn/i);
      await page.keyboard.press("Enter");
      await expect(page.getByRole("progressbar", { name: "Replay progress" })).toHaveAttribute(
        "aria-valuenow",
        String(index + 2),
      );
    }

    await expect(page.getByText(main.turns.at(-1)!.text, { exact: true })).toBeVisible();
    await tabTo(page, /view debrief/i);
    await page.keyboard.press("Enter");
    await expect(page.getByRole("heading", { level: 1, name: main.debrief.headline })).toBeVisible();

    await tabTo(page, /practise again/i);
    await page.keyboard.press("Enter");
    await expect(
      page.getByRole("heading", { level: 1, name: /a respectful conversation starts with listening/i }),
    ).toBeVisible();
  });

  test("serves the bundled synthetic audio clips with correct media type", async ({ request }) => {
    const response = await request.get("/demo/main-t1.mp3");
    expect(response.status()).toBe(200);
    expect(response.headers()["content-type"]).toContain("audio/mpeg");
    expect((await response.body()).byteLength).toBeGreaterThan(5000);
  });
});
