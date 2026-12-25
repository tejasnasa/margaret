import { expect, test } from "@playwright/test";

const fakeSession = {
  session_id: "11111111-1111-4111-8111-111111111111",
  scenario: "margaret_shower",
  room_name: "margaret-session-11111111",
  participant_identity: "student-11111111",
  livekit_url: "ws://127.0.0.1:7880",
  token: "fake-token",
  expires_at: "2026-12-25T12:00:00Z",
  status: "active",
  demo_available: true,
  has_live_voice: true,
};

test.describe("welcome and live error states", () => {
  test("explains an unsupported browser and keeps the guided demo available", async ({ page }) => {
    await page.addInitScript(() => {
      Object.defineProperty(navigator, "mediaDevices", { configurable: true, value: undefined });
      Object.defineProperty(window, "RTCPeerConnection", { configurable: true, value: undefined });
    });
    await page.goto("/");

    await expect(page.getByText(/doesn't seem to support microphone sessions/i)).toBeVisible();
    await page.getByRole("button", { name: /begin voice session/i }).click();
    const alert = page.locator("main").getByRole("alert");
    await expect(alert).toContainText("Live voice isn't available in this browser");
    await expect(page.getByRole("button", { name: /watch guided demo/i })).toBeEnabled();
    await expectNoLiveRequestsWereMade(page);
  });

  test("shows a helpful offline API error without losing the demo fallback", async ({ page }) => {
    await page.route("**/api/sessions", (route) => route.abort("failed"));
    await page.goto("/");

    await page.getByRole("button", { name: /begin voice session/i }).click();
    const alert = page.locator("main").getByRole("alert");
    await expect(alert).toContainText("We couldn't reach the local practice API");
    await expect(alert).toContainText(/guided demo/i);
    await expect(alert).toContainText(/Docker Compose/i);

    await page.getByRole("button", { name: /watch guided demo/i }).click();
    await expect(page.getByTestId("demo-badge")).toBeVisible();
  });

  test("explains when the local agent has no OpenRouter key configured", async ({ page }) => {
    await page.route("**/api/sessions", (route) =>
      route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({ ...fakeSession, has_live_voice: false }),
      }),
    );
    await page.goto("/");

    await page.getByRole("button", { name: /begin voice session/i }).click();
    const alert = page.locator("main").getByRole("alert");
    await expect(alert).toContainText("Live voice isn't configured yet");
    await expect(alert).toContainText("OPENROUTER_API_KEY");
    await expect(page.getByTestId("mode-banner")).toHaveCount(0);
  });

  test("offers retry and guided-demo fallback when the LiveKit room token cannot be fetched", async ({
    page,
  }) => {
    let tokenRequests = 0;
    await page.route("**/api/sessions", (route) =>
      route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify(fakeSession),
      }),
    );
    await page.route("**/api/livekit/token*", (route) => {
      tokenRequests += 1;
      return route.fulfill({
        status: 503,
        contentType: "application/json",
        body: JSON.stringify({ detail: "LiveKit unavailable" }),
      });
    });

    await page.goto("/");
    await page.getByRole("button", { name: /begin voice session/i }).click();

    await expect(
      page.getByRole("heading", { name: /we couldn't bring margaret into the room/i }),
    ).toBeVisible({ timeout: 20_000 });
    await expect(page.getByText(/couldn't open the live voice room/i)).toBeVisible();
    await expect(page.getByText(/OPENROUTER_API_KEY/i)).toBeVisible();
    await expect.poll(() => tokenRequests).toBeGreaterThanOrEqual(1);

    await page.getByRole("button", { name: /try again/i }).click();
    await expect.poll(() => tokenRequests).toBeGreaterThanOrEqual(2);

    await page.getByRole("button", { name: /watch the guided demo instead/i }).click();
    await expect(page.getByTestId("demo-badge")).toBeVisible();
  });
});

async function expectNoLiveRequestsWereMade(page: import("@playwright/test").Page) {
  const liveState = await page.evaluate(() => document.querySelectorAll("audio").length);
  expect(liveState).toBe(0);
}
