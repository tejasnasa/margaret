import { act, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import { DebriefGate, DebriefScreen } from "@/components/debrief-screen";
import { ApiError, finishSession, getFeedback } from "@/lib/api";
import { DEMO_FALLBACK } from "@/lib/demo-data";
import type { FeedbackReport, FeedbackResponse } from "@/lib/types";

vi.mock("@/lib/api", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/lib/api")>();
  return { ...actual, finishSession: vi.fn(), getFeedback: vi.fn() };
});

const finishMock = vi.mocked(finishSession);
const getFeedbackMock = vi.mocked(getFeedback);

const mainScenario = DEMO_FALLBACK.scenarios.find((scenario) => scenario.id === "main")!;
const supportScenario = DEMO_FALLBACK.scenarios.find(
  (scenario) => scenario.id === "support_example",
)!;
const contrastScenario = DEMO_FALLBACK.scenarios.find(
  (scenario) => scenario.id === "contrast_rushed",
)!;

function feedbackResponse(feedback: FeedbackReport): FeedbackResponse {
  return {
    session_id: "session-1",
    feedback,
    source: "fallback",
    model: null,
    prompt_tokens: 0,
    completion_tokens: 0,
    created_at: "2026-12-25T12:00:00Z",
  };
}

afterEach(() => {
  vi.useRealTimers();
});

describe("DebriefScreen", () => {
  it("shows the headline, three dimension cards, moments and next-time tip", () => {
    render(
      <DebriefScreen
        feedback={mainScenario.debrief}
        source="demo"
        scenarioLabel={mainScenario.label}
        onPracticeAgain={vi.fn()}
      />,
    );

    expect(
      screen.getByRole("heading", { level: 1, name: mainScenario.debrief.headline }),
    ).toBeInTheDocument();
    expect(screen.getAllByText(/guided demo debrief/i).length).toBeGreaterThan(0);
    expect(screen.getByText(/fictional practice · not a clinical assessment/i)).toBeInTheDocument();
    expect(screen.queryByTestId("debrief-support-banner")).not.toBeInTheDocument();

    expect(screen.getByRole("heading", { name: "Communication" })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Consent" })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Dignity" })).toBeInTheDocument();
    expect(
      screen.getByRole("img", { name: "Communication score: 5 out of 5" }),
    ).toBeInTheDocument();
    expect(screen.getByRole("img", { name: "Consent score: 5 out of 5" })).toBeInTheDocument();
    expect(screen.getByRole("img", { name: "Dignity score: 5 out of 5" })).toBeInTheDocument();

    expect(screen.getByRole("heading", { name: "Next-time tip" })).toBeInTheDocument();
    expect(screen.getAllByText(mainScenario.debrief.communication.tip).length).toBeGreaterThanOrEqual(2);
    expect(screen.getAllByText(/take your time\. i understand you're worried about falling/i).length).toBeGreaterThan(0);
    expect(screen.getAllByText(/a warm towel/i).length).toBeGreaterThan(0);
  });

  it("picks the lowest-scoring dimension for the next-time tip", () => {
    render(
      <DebriefScreen
        feedback={contrastScenario.debrief}
        source="demo"
        onPracticeAgain={vi.fn()}
      />,
    );
    const tipHeading = screen.getByRole("heading", { name: "Next-time tip" });
    const tipCard = tipHeading.closest("aside")!;
    expect(within(tipCard).getByText(/communication/i)).toBeInTheDocument();
    expect(
      within(tipCard).getByText(contrastScenario.debrief.communication.tip),
    ).toBeInTheDocument();
  });

  it("shows the support banner for a support-required debrief without duplicating emergency guidance", () => {
    render(
      <DebriefScreen
        feedback={supportScenario.debrief}
        source="demo"
        onPracticeAgain={vi.fn()}
      />,
    );
    const banner = screen.getByTestId("debrief-support-banner");
    expect(banner).toHaveTextContent(/your wellbeing comes first/i);
    expect(banner).toHaveTextContent(/contact your course trainer/i);
    expect(banner).toHaveTextContent(/your course handbook/i);
    expect(
      screen.getAllByText(/contact your local emergency services or a crisis line/i),
    ).toHaveLength(1);
  });

  it("shows a manual-support banner when the student asked to pause", () => {
    render(
      <DebriefScreen
        feedback={mainScenario.debrief}
        source="live"
        manualSupport
        onPracticeAgain={vi.fn()}
      />,
    );
    const banner = screen.getByTestId("debrief-support-banner");
    expect(banner).toHaveTextContent(/you asked to pause the practice/i);
    expect(banner).toHaveTextContent(/your course trainer/i);
  });

  it("calls onPracticeAgain from both practice-again actions", async () => {
    const user = userEvent.setup();
    const onPracticeAgain = vi.fn();
    render(
      <DebriefScreen
        feedback={mainScenario.debrief}
        source="demo"
        onPracticeAgain={onPracticeAgain}
      />,
    );

    const buttons = screen.getAllByRole("button", { name: /practise again/i });
    expect(buttons.length).toBeGreaterThanOrEqual(1);
    await user.click(buttons[0]!);
    await user.click(screen.getByRole("button", { name: /start over/i }));
    expect(onPracticeAgain).toHaveBeenCalledTimes(2);
  });
});

describe("DebriefGate pending debrief", () => {
  it("renders feedback immediately when already available", () => {
    render(
      <DebriefGate
        feedback={mainScenario.debrief}
        source="demo"
        scenarioLabel={mainScenario.label}
        onPracticeAgain={vi.fn()}
      />,
    );
    expect(screen.getByTestId("debrief-screen")).toBeInTheDocument();
    expect(screen.getByText(/from the guided demo/i)).toBeInTheDocument();
  });

  it("finishes a live session and then renders its debrief", async () => {
    finishMock.mockResolvedValue(feedbackResponse(mainScenario.debrief));
    render(
      <DebriefGate
        feedback={null}
        source="live"
        sessionId="session-1"
        pendingReason="student_ended"
        onPracticeAgain={vi.fn()}
      />,
    );

    expect(screen.getByTestId("debrief-pending")).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: /preparing your debrief/i })).toBeInTheDocument();
    expect(await screen.findByRole("heading", { level: 1, name: mainScenario.debrief.headline })).toBeInTheDocument();
    expect(screen.getByText(/from your live practice/i)).toBeInTheDocument();
    expect(finishMock).toHaveBeenCalledWith("session-1", "student_ended", expect.any(AbortSignal));
  });

  it("falls back to the feedback endpoint when finishing fails", async () => {
    finishMock.mockRejectedValue(new ApiError("Already ended", 409));
    getFeedbackMock.mockResolvedValue(feedbackResponse(mainScenario.debrief));

    render(
      <DebriefGate
        feedback={null}
        source="live"
        sessionId="session-2"
        pendingReason="student_pause"
        manualSupport
        onPracticeAgain={vi.fn()}
      />,
    );

    expect(await screen.findByRole("heading", { level: 1, name: mainScenario.debrief.headline })).toBeInTheDocument();
    expect(screen.getByTestId("debrief-support-banner")).toHaveTextContent(/you asked to pause/i);
    expect(getFeedbackMock).toHaveBeenCalledWith("session-2", expect.any(AbortSignal));
  });

  it("polls with a short backoff, shows an error after repeated failures, and can retry", async () => {
    vi.useFakeTimers();
    finishMock.mockRejectedValue(new ApiError("Offline", 0));
    getFeedbackMock.mockRejectedValue(new ApiError("Offline", 0));

    render(
      <DebriefGate
        feedback={null}
        source="live"
        sessionId="session-3"
        onPracticeAgain={vi.fn()}
      />,
    );

    const flush = async () => {
      await act(async () => {
        await Promise.resolve();
        await Promise.resolve();
      });
    };

    await flush();
    for (let i = 0; i < 4; i += 1) {
      await act(async () => {
        await vi.advanceTimersByTimeAsync(1400);
      });
      await flush();
    }

    expect(finishMock).toHaveBeenCalledTimes(5);
    expect(screen.getByRole("heading", { name: /we couldn't prepare your debrief yet/i })).toBeInTheDocument();
    expect(screen.getByRole("alert")).toHaveTextContent(/your conversation is saved/i);

    finishMock.mockReset();
    finishMock.mockResolvedValue(feedbackResponse(mainScenario.debrief));
    const retryButton = screen.getByRole("button", { name: /try again/i });
    await act(async () => {
      retryButton.click();
    });
    await flush();

    expect(
      screen.getByRole("heading", { level: 1, name: mainScenario.debrief.headline }),
    ).toBeInTheDocument();
  });

  it("offers a graceful unavailable state when there is no feedback and no session", async () => {
    const user = userEvent.setup();
    const onPracticeAgain = vi.fn();
    render(
      <DebriefGate
        feedback={null}
        source="live"
        onPracticeAgain={onPracticeAgain}
      />,
    );
    expect(screen.getByRole("heading", { name: /this debrief isn't ready yet/i })).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /back to welcome/i }));
    expect(onPracticeAgain).toHaveBeenCalledTimes(1);
  });
});
