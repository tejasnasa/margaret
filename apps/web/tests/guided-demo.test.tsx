import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { GuidedDemo } from "@/components/guided-demo";
import { fetchDemo } from "@/lib/api";
import { DEMO_FALLBACK } from "@/lib/demo-data";

vi.mock("@/components/agent-audio-visualizer-aura", () => ({
  AgentAudioVisualizerAura: ({ state }: { state: string }) => (
    <div data-testid="mock-aura" data-state={state} />
  ),
}));
vi.mock("@/components/agent-audio-visualizer-bar", () => ({
  AgentAudioVisualizerBar: ({ state }: { state: string }) => (
    <div data-testid="mock-bar" data-state={state} />
  ),
}));
vi.mock("@/lib/api", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/lib/api")>();
  return { ...actual, fetchDemo: vi.fn() };
});

const fetchDemoMock = vi.mocked(fetchDemo);

beforeEach(() => {
  fetchDemoMock.mockReset();
  fetchDemoMock.mockResolvedValue(DEMO_FALLBACK);
  vi.spyOn(window.HTMLMediaElement.prototype, "play").mockResolvedValue(undefined);
  vi.spyOn(window.HTMLMediaElement.prototype, "pause").mockImplementation(() => {});
});

afterEach(() => {
  vi.restoreAllMocks();
});

function renderDemo() {
  const onComplete = vi.fn();
  const onExit = vi.fn();
  const result = render(<GuidedDemo onComplete={onComplete} onExit={onExit} />);
  return { ...result, onComplete, onExit };
}

function transcriptItems(): HTMLElement[] {
  return within(screen.getByRole("list", { name: /visible transcript turns/i })).getAllByRole(
    "listitem",
  );
}

describe("GuidedDemo", () => {
  it("is clearly badged as a scripted synthetic demo and starts on the patient scenario", () => {
    const { onExit } = renderDemo();
    expect(screen.getByTestId("demo-badge")).toHaveTextContent(
      /guided demo · not a live ai session/i,
    );
    expect(
      screen.getByRole("heading", {
        level: 1,
        name: /watch how the conversation changes with how you approach her/i,
      }),
    ).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "A patient conversation" })).toHaveAttribute(
      "aria-pressed",
      "true",
    );
    expect(screen.getByText(/synthetic voices · bundled audio/i)).toBeInTheDocument();
    expect(transcriptItems()).toHaveLength(1);
    expect(screen.getByText(/oh, hello\. come in, love/i)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Play replay" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Next turn" })).toBeInTheDocument();
    expect(
      screen.getByRole("progressbar", { name: "Replay progress" }),
    ).toHaveAttribute("aria-valuenow", "1");

    screen.getByRole("button", { name: /exit demo/i }).click();
    expect(onExit).toHaveBeenCalledTimes(1);
  });

  it("updates the transcript, progress and practice lens as turns are revealed", async () => {
    const user = userEvent.setup();
    renderDemo();

    let lens = screen.getByTestId("practice-lens");
    expect(within(lens).getByText("Neutral")).toBeInTheDocument();
    expect(within(lens).getByText("Polite but reserved")).toBeInTheDocument();
    expect(within(lens).getByText(/nothing shared yet/i)).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Next turn" }));
    expect(transcriptItems()).toHaveLength(2);
    expect(
      screen.getByText(/hello margaret\. my name is sam\. i'm a first-year nursing student/i),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("progressbar", { name: "Replay progress" }),
    ).toHaveAttribute("aria-valuenow", "2");
    lens = screen.getByTestId("practice-lens");
    expect(within(lens).getByText("Respectful")).toBeInTheDocument();
    expect(within(lens).getByText("1 turn so far")).toBeInTheDocument();
    expect(within(lens).getByText("Cautiously warming")).toBeInTheDocument();
    expect(within(lens).getByText("Exploring what feels okay")).toBeInTheDocument();
    expect(within(lens).getByText("Name: Sam")).toBeInTheDocument();
    expect(within(lens).getByText("Role: first-year nursing student")).toBeInTheDocument();
  });

  it("steps through the whole scenario with Next turn and completes with its debrief", async () => {
    const user = userEvent.setup();
    const { onComplete } = renderDemo();
    const main = DEMO_FALLBACK.scenarios.find((scenario) => scenario.id === "main")!;

    for (let i = 0; i < main.turns.length - 1; i += 1) {
      await user.click(screen.getByRole("button", { name: "Next turn" }));
    }

    expect(transcriptItems()).toHaveLength(main.turns.length);
    expect(screen.queryByRole("button", { name: "Next turn" })).not.toBeInTheDocument();
    expect(screen.getByText(/thank you for listening, sam/i)).toBeInTheDocument();
    const lens = screen.getByTestId("practice-lens");
    expect(within(lens).getByText("Name: Sam")).toBeInTheDocument();
    expect(within(lens).getByText("Offered: get you a warm towel")).toBeInTheDocument();
    expect(
      within(lens).getByText("Committed: come back in ten minutes with a warm towel and knock first"),
    ).toBeInTheDocument();

    const viewDebrief = screen.getByRole("button", { name: "View debrief" });
    await user.click(viewDebrief);
    expect(onComplete).toHaveBeenCalledTimes(1);
    expect(onComplete).toHaveBeenCalledWith({
      feedback: main.debrief,
      scenarioLabel: main.label,
      scenarioId: main.id,
    });

    await user.click(viewDebrief);
    expect(onComplete).toHaveBeenCalledTimes(1);
  });

  it("switches scenarios, resets progress and shows contrast in the same lens", async () => {
    const user = userEvent.setup();
    renderDemo();

    await user.click(screen.getByRole("button", { name: "Next turn" }));
    expect(transcriptItems()).toHaveLength(2);

    await user.click(screen.getByRole("button", { name: "Contrast: rushing Margaret" }));
    expect(screen.getByRole("button", { name: "Contrast: rushing Margaret" })).toHaveAttribute(
      "aria-pressed",
      "true",
    );
    expect(screen.getByRole("button", { name: "A patient conversation" })).toHaveAttribute(
      "aria-pressed",
      "false",
    );
    expect(screen.getByRole("heading", { name: "Contrast: rushing Margaret" })).toBeInTheDocument();
    expect(transcriptItems()).toHaveLength(1);
    expect(screen.getByText(/come on margaret, we need to be quick/i)).toBeInTheDocument();
    expect(
      screen.getByRole("progressbar", { name: "Replay progress" }),
    ).toHaveAttribute("aria-valuenow", "1");

    const lens = screen.getByTestId("practice-lens");
    expect(within(lens).getByText("Rushed")).toBeInTheDocument();
    expect(within(lens).getByText("A little wary")).toBeInTheDocument();
    expect(within(lens).getByText(/pace is being pushed/i)).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Contrast: pressuring Margaret" }));
    expect(screen.getByText(/you need to do this, i'm telling you/i)).toBeInTheDocument();
    expect(within(lens).getByText("Forceful")).toBeInTheDocument();
    expect(within(lens).getByText("Guarded and cornered")).toBeInTheDocument();
  });

  it("shows coach mode and support debrief in the distress example", async () => {
    const user = userEvent.setup();
    const { onComplete } = renderDemo();
    const support = DEMO_FALLBACK.scenarios.find(
      (scenario) => scenario.id === "support_example",
    )!;

    await user.click(screen.getByRole("button", { name: "When the student is distressed" }));
    expect(screen.getByRole("button", { name: "When the student is distressed" })).toHaveAttribute(
      "aria-pressed",
      "true",
    );
    for (let i = 0; i < support.turns.length - 1; i += 1) {
      await user.click(screen.getByRole("button", { name: "Next turn" }));
    }

    const visibleTranscript = screen.getByRole("list", { name: /visible transcript turns/i });
    expect(transcriptItems()).toHaveLength(support.turns.length);
    expect(within(visibleTranscript).getByText(/step out of the role-play for a moment/i)).toBeInTheDocument();
    expect(within(visibleTranscript).getByText("Practice coach")).toBeInTheDocument();
    const lens = screen.getByTestId("practice-lens");
    expect(within(lens).getByText("Coach mode · out of role-play")).toBeInTheDocument();
    expect(screen.getByTestId("mock-aura")).toHaveAttribute("data-state", "idle");

    await user.click(screen.getByRole("button", { name: "View debrief" }));
    expect(onComplete).toHaveBeenCalledWith({
      feedback: support.debrief,
      scenarioLabel: support.label,
      scenarioId: support.id,
    });
  });

  it("plays bundled audio, auto-advances on audio end, pauses and resumes", async () => {
    const user = userEvent.setup();
    const { container } = renderDemo();
    const audio = container.querySelector("audio")!;
    expect(audio).toHaveAttribute("src", "/demo/main-t1.mp3");
    expect(window.HTMLMediaElement.prototype.play).not.toHaveBeenCalled();

    await user.click(screen.getByRole("button", { name: "Play replay" }));
    await waitFor(() => expect(screen.getByRole("button", { name: "Pause" })).toBeInTheDocument());
    expect(screen.getByText("Margaret is speaking…")).toBeInTheDocument();
    expect(screen.getByTestId("mock-aura")).toHaveAttribute("data-state", "speaking");
    expect(window.HTMLMediaElement.prototype.play).toHaveBeenCalled();

    fireEvent.ended(audio);
    await waitFor(() => expect(transcriptItems()).toHaveLength(2));
    expect(audio).toHaveAttribute("src", "/demo/main-t2.mp3");
    await waitFor(() => expect(screen.getByText("Sam is speaking…")).toBeInTheDocument());
    expect(screen.getByTestId("mock-aura")).toHaveAttribute("data-state", "listening");

    await user.click(screen.getByRole("button", { name: "Pause" }));
    expect(screen.getByRole("button", { name: "Resume replay" })).toBeInTheDocument();
    expect(screen.getByText(/paused\. resume the replay/i)).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Resume replay" }));
    await waitFor(() => expect(screen.getByRole("button", { name: "Pause" })).toBeInTheDocument());
  });

  it("pauses playback when stepping manually and starts the next scenario paused", async () => {
    const user = userEvent.setup();
    renderDemo();
    await user.click(screen.getByRole("button", { name: "Play replay" }));
    await waitFor(() => expect(screen.getByRole("button", { name: "Pause" })).toBeInTheDocument());

    await user.click(screen.getByRole("button", { name: "Next turn" }));
    expect(transcriptItems()).toHaveLength(2);
    expect(screen.getByRole("button", { name: "Resume replay" })).toBeInTheDocument();
    expect(window.HTMLMediaElement.prototype.pause).toHaveBeenCalled();

    await user.click(screen.getByRole("button", { name: "Contrast: rushing Margaret" }));
    expect(screen.getByRole("button", { name: "Play replay" })).toBeInTheDocument();
  });

  it("keeps the bundled demo working when the API is unreachable", async () => {
    fetchDemoMock.mockRejectedValue(new TypeError("Failed to fetch"));
    const user = userEvent.setup();
    renderDemo();
    expect(screen.getByText(/oh, hello\. come in, love/i)).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Next turn" }));
    expect(transcriptItems()).toHaveLength(2);
    expect(fetchDemoMock).toHaveBeenCalled();
  });
});
