import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { WelcomeScreen } from "@/components/welcome-screen";
import { ApiError, createSession } from "@/lib/api";
import type { SessionCreateResponse } from "@/lib/types";

vi.mock("@/lib/api", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/lib/api")>();
  return { ...actual, createSession: vi.fn() };
});

const createSessionMock = vi.mocked(createSession);

const session: SessionCreateResponse = {
  session_id: "64b0f9a0-1a2b-4c3d-8e9f-0123456789ab",
  scenario: "margaret_shower",
  room_name: "margaret-session",
  participant_identity: "student",
  livekit_url: "ws://localhost:7880",
  token: "token",
  expires_at: "2026-12-25T12:00:00Z",
  status: "active",
  demo_available: true,
  has_live_voice: true,
};

function supportLiveBrowser() {
  Object.defineProperty(navigator, "mediaDevices", {
    configurable: true,
    value: { getUserMedia: vi.fn() },
  });
  vi.stubGlobal("RTCPeerConnection", class {});
}

beforeEach(() => {
  createSessionMock.mockReset();
  supportLiveBrowser();
});

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("WelcomeScreen", () => {
  it("briefs the student with the brief, safety note, trainer contact and setup guidance", () => {
    render(<WelcomeScreen onBeginLive={vi.fn()} onWatchDemo={vi.fn()} />);

    expect(
      screen.getByRole("heading", { level: 1, name: /a respectful conversation starts with listening/i }),
    ).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: /there is no script to win/i })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Your wellbeing comes first." })).toBeInTheDocument();
    expect(screen.getByText(/talk to your course trainer/i)).toBeInTheDocument();
    expect(screen.getByText(/your course handbook/i)).toBeInTheDocument();
    expect(screen.getByText(/contact your local emergency services or a crisis line/i)).toBeInTheDocument();
    expect(screen.getAllByText(/fictional resident/i).length).toBeGreaterThan(0);
    expect(screen.getByRole("button", { name: /begin voice session/i })).toBeEnabled();
    expect(screen.getByRole("button", { name: /watch guided demo/i })).toBeEnabled();
  });

  it("opens the guided demo without calling the API", async () => {
    const onWatchDemo = vi.fn();
    const user = userEvent.setup();
    render(<WelcomeScreen onBeginLive={vi.fn()} onWatchDemo={onWatchDemo} />);

    await user.click(screen.getByRole("button", { name: /watch guided demo/i }));
    expect(onWatchDemo).toHaveBeenCalledTimes(1);
    expect(createSessionMock).not.toHaveBeenCalled();
  });

  it("starts a live session when the API has live voice configured", async () => {
    createSessionMock.mockResolvedValue(session);
    const onBeginLive = vi.fn();
    const user = userEvent.setup();
    render(<WelcomeScreen onBeginLive={onBeginLive} onWatchDemo={vi.fn()} />);

    await user.click(screen.getByRole("button", { name: /begin voice session/i }));
    await waitFor(() => expect(onBeginLive).toHaveBeenCalledWith(session));
  });

  it("explains when the browser lacks microphone session support", async () => {
    Object.defineProperty(navigator, "mediaDevices", { configurable: true, value: undefined });
    vi.stubGlobal("RTCPeerConnection", undefined);
    const onBeginLive = vi.fn();
    const user = userEvent.setup();
    render(<WelcomeScreen onBeginLive={onBeginLive} onWatchDemo={vi.fn()} />);

    expect(screen.getByText(/doesn't seem to support microphone sessions/i)).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /begin voice session/i }));
    expect(screen.getByRole("alert")).toHaveTextContent(/live voice isn't available in this browser/i);
    expect(createSessionMock).not.toHaveBeenCalled();
    expect(onBeginLive).not.toHaveBeenCalled();
  });

  it("explains when the local agent has no provider key", async () => {
    createSessionMock.mockResolvedValue({ ...session, has_live_voice: false });
    const onBeginLive = vi.fn();
    const user = userEvent.setup();
    render(<WelcomeScreen onBeginLive={onBeginLive} onWatchDemo={vi.fn()} />);

    await user.click(screen.getByRole("button", { name: /begin voice session/i }));
    expect(await screen.findByRole("alert")).toHaveTextContent(/live voice isn't configured yet/i);
    expect(screen.getByRole("alert")).toHaveTextContent(/OPENROUTER_API_KEY/);
    expect(onBeginLive).not.toHaveBeenCalled();
  });

  it("shows an offline API error with a guided-demo fallback", async () => {
    createSessionMock.mockRejectedValue(new ApiError("Could not reach the local practice API.", 0));
    const user = userEvent.setup();
    render(<WelcomeScreen onBeginLive={vi.fn()} onWatchDemo={vi.fn()} />);

    await user.click(screen.getByRole("button", { name: /begin voice session/i }));
    expect(await screen.findByRole("alert")).toHaveTextContent(/couldn't reach the local practice api/i);
    expect(screen.getByRole("alert")).toHaveTextContent(/docker compose/i);
    expect(screen.getByRole("alert")).toHaveTextContent(/guided demo/i);
  });

  it("explains rate limits gently", async () => {
    createSessionMock.mockRejectedValue(new ApiError("Slow down", 429));
    const user = userEvent.setup();
    render(<WelcomeScreen onBeginLive={vi.fn()} onWatchDemo={vi.fn()} />);

    await user.click(screen.getByRole("button", { name: /begin voice session/i }));
    expect(await screen.findByRole("alert")).toHaveTextContent(/too many starts/i);
  });

  it("handles an unexpected failure without crashing", async () => {
    createSessionMock.mockRejectedValue(new Error("boom"));
    const user = userEvent.setup();
    render(<WelcomeScreen onBeginLive={vi.fn()} onWatchDemo={vi.fn()} />);

    await user.click(screen.getByRole("button", { name: /begin voice session/i }));
    expect(await screen.findByRole("alert")).toHaveTextContent(
      /the studio couldn't start a live session/i,
    );
  });
});
