import { afterEach, describe, expect, it, vi } from "vitest";
import {
  ApiError,
  createSession,
  fetchDemo,
  finishSession,
  getFeedback,
  liveKitTokenEndpoint,
} from "@/lib/api";

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("local API client", () => {
  it("creates a session with the synthetic scenario", async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      jsonResponse({
        session_id: "64b0f9a0-1a2b-4c3d-8e9f-0123456789ab",
        has_live_voice: true,
      }),
    );
    vi.stubGlobal("fetch", fetchMock);

    const result = await createSession();
    expect(result.has_live_voice).toBe(true);
    expect(fetchMock).toHaveBeenCalledTimes(1);
    const [url, init] = fetchMock.mock.calls[0]!;
    expect(url).toBe("/api/sessions");
    expect(init).toMatchObject({ method: "POST", cache: "no-store" });
    expect(JSON.parse(String(init?.body))).toEqual({ scenario: "margaret_shower" });
  });

  it("encodes session ids for finish and feedback requests", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(jsonResponse({ session_id: "s/1", feedback: {} }))
      .mockResolvedValueOnce(jsonResponse({ session_id: "s/1", feedback: {} }));
    vi.stubGlobal("fetch", fetchMock);

    await finishSession("s/1", "student_pause");
    await getFeedback("s/1");

    expect(fetchMock.mock.calls[0]?.[0]).toBe("/api/sessions/s%2F1/finish");
    expect(fetchMock.mock.calls[0]?.[1]).toMatchObject({ method: "POST" });
    expect(JSON.parse(String(fetchMock.mock.calls[0]?.[1]?.body))).toEqual({
      reason: "student_pause",
    });
    expect(fetchMock.mock.calls[1]?.[0]).toBe("/api/sessions/s%2F1/feedback");
    expect(fetchMock.mock.calls[1]?.[1]).toMatchObject({ method: "GET" });
  });

  it("fetches the guided demo payload", async () => {
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse({ scenarios: [] }));
    vi.stubGlobal("fetch", fetchMock);
    await expect(fetchDemo()).resolves.toEqual({ scenarios: [] });
    expect(fetchMock.mock.calls[0]?.[0]).toBe("/api/demo");
  });

  it("surfaces API detail messages and status codes", async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      jsonResponse({ detail: "Session has already ended." }, 409),
    );
    vi.stubGlobal("fetch", fetchMock);

    await expect(getFeedback("session-1")).rejects.toMatchObject({
      name: "ApiError",
      message: "Session has already ended.",
      status: 409,
    });
  });

  it("falls back to a status message for non-JSON errors", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValue(new Response("bad gateway", { status: 502 }));
    vi.stubGlobal("fetch", fetchMock);

    const error = await getFeedback("session-1").catch((err: unknown) => err);
    expect(error).toBeInstanceOf(ApiError);
    expect(error).toMatchObject({ status: 502 });
    expect((error as Error).message).toMatch(/502/);
  });

  it("reports network failures as status 0", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("Failed to fetch")));
    await expect(createSession()).rejects.toMatchObject({
      name: "ApiError",
      status: 0,
      message: "Could not reach the local practice API.",
    });
  });

  it("rethrows AbortError so polling can cancel cleanly", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockRejectedValue(new DOMException("Aborted", "AbortError")),
    );
    await expect(fetchDemo()).rejects.toMatchObject({ name: "AbortError" });
  });

  it("builds the LiveKit token endpoint URL", () => {
    expect(liveKitTokenEndpoint("abc 123")).toBe(
      "/api/livekit/token?session_id=abc%20123",
    );
  });
});
