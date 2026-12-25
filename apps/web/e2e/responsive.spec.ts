import { expect, test } from "@playwright/test";
import {
  expectNoHorizontalOverflow,
  openGuidedDemo,
  revealAllTurns,
  stubDemoOffline,
} from "./helpers";

test.describe("360px layout", () => {
  test("welcome, guided demo, previews and debrief do not overflow at 360px", async ({ page }) => {
    await page.setViewportSize({ width: 360, height: 780 });

    await page.goto("/");
    await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
    await expectNoHorizontalOverflow(page);
    const headerContext = page.locator("header .tag-chip");
    await expect(headerContext).toBeHidden();

    await stubDemoOffline(page);
    await page.getByRole("button", { name: /watch guided demo/i }).click();
    await expect(page.getByTestId("demo-badge")).toBeVisible();
    await expectNoHorizontalOverflow(page);

    await page.getByRole("button", { name: "When the student is distressed", exact: true }).click();
    await revealAllTurns(page, "support_example");
    await expectNoHorizontalOverflow(page);
    await page.getByRole("button", { name: "View debrief" }).click();
    await expect(page.getByTestId("debrief-screen")).toBeVisible();
    await expectNoHorizontalOverflow(page);

    for (const state of ["live", "coach", "support"]) {
      await page.goto(`/preview?state=${state}`);
      await expect(
        page.getByRole("heading", { name: "A conversation with Margaret" }),
      ).toBeVisible();
      await expectNoHorizontalOverflow(page);
    }

    await page.goto("/");
    await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
    await openGuidedDemo(page);
    await expectNoHorizontalOverflow(page);
  });
});
