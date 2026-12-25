import { expect, test } from "@playwright/test";
import { openGuidedDemo, revealAllTurns } from "./helpers";

test.describe("visual snapshots", () => {
  test("welcome", async ({ page }) => {
    await page.goto("/");
    await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
    await expect(page).toHaveScreenshot("welcome.png", { fullPage: true });
  });

  test("guided demo after two turns", async ({ page }) => {
    await openGuidedDemo(page);
    await page.getByRole("button", { name: "Next turn" }).click();
    await expect(page.getByTestId("practice-lens")).toContainText("Respectful");
    await expect(page).toHaveScreenshot("guided-demo.png", { fullPage: true });
  });

  test("live room with the practice lens", async ({ page }) => {
    await page.goto("/preview?state=live");
    await expect(page.getByRole("heading", { name: "A conversation with Margaret" })).toBeVisible();
    await expect(page.getByTestId("practice-lens")).toBeVisible();
    await expect(page.getByText("Another time, I think. I'd like that.", { exact: true })).toBeVisible();
    await expect(page).toHaveScreenshot("live-room.png", { fullPage: true });
  });

  test("coach mode", async ({ page }) => {
    await page.goto("/preview?state=coach");
    await expect(page.getByTestId("mode-banner")).toContainText("Coach mode · out of role-play");
    await expect(page.getByTestId("practice-lens")).toContainText("Coach mode · out of role-play");
    await expect(page).toHaveScreenshot("coach-mode.png", { fullPage: true });
  });

  test("pause and support dialog", async ({ page }) => {
    await page.goto("/preview?state=support");
    await expect(page.getByRole("dialog", { name: /let's pause here/i })).toBeVisible();
    await expect(page).toHaveScreenshot("support-dialog.png");
  });

  test("support debrief", async ({ page }) => {
    await openGuidedDemo(page, "support_example");
    await revealAllTurns(page, "support_example");
    await page.getByRole("button", { name: "View debrief" }).click();
    await expect(page.getByTestId("debrief-support-banner")).toBeVisible();
    await expect(page.getByRole("heading", { level: 1, name: "Your wellbeing comes first." })).toBeVisible();
    await expect(page).toHaveScreenshot("debrief-support.png", { fullPage: true });
  });
});
