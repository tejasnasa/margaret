import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { LiveRoomView, type LiveRoomViewProps } from "@/components/live-room-view";
import { initialLiveState } from "@/lib/live-state";

function renderView(overrides: Partial<LiveRoomViewProps> = {}) {
  const handlers = {
    onToggleLens: vi.fn(),
    onOpenSupport: vi.fn(),
    onRetry: vi.fn(),
    onWatchDemo: vi.fn(),
  };
  const props: LiveRoomViewProps = {
    state: {
      ...initialLiveState("session-view"),
      approach: "respectful",
      trust: 2,
      trust_label: "cautiously warming",
      memory_chips: ["Name: Sam"],
    },
    agentState: "speaking",
    elapsed: 42,
    messages: [],
    lensOpen: false,
    controls: <button type="button">End practice</button>,
    ...handlers,
    ...overrides,
  };
  render(<LiveRoomView {...props} />);
  return handlers;
}

describe("LiveRoomView", () => {
  it("renders the in-character room, elapsed time, status and controls", () => {
    renderView();

    expect(
      screen.getByRole("heading", { level: 1, name: "A conversation with Margaret" }),
    ).toBeInTheDocument();
    expect(screen.getByTestId("mode-banner")).toHaveTextContent("In character · Margaret, 82");
    expect(screen.getByText("Margaret is speaking")).toBeInTheDocument();
    expect(screen.getByText("Elapsed time 0:42")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "End practice" })).toBeInTheDocument();
    expect(screen.queryByText(/Coach mode/)).not.toBeInTheDocument();
    expect(screen.queryByTestId("practice-lens")).not.toBeInTheDocument();
  });

  it("switches to coach mode with support actions and the lens note", async () => {
    const user = userEvent.setup();
    const { onOpenSupport } = renderView({
      state: {
        ...initialLiveState("session-coach"),
        mode: "out_of_character",
        in_character: false,
        support_required: true,
      },
      agentState: "listening",
      lensOpen: true,
    });

    const banner = screen.getByTestId("mode-banner");
    expect(banner).toHaveTextContent("Coach mode · out of role-play");
    expect(banner).toHaveTextContent("Your wellbeing comes first");
    expect(screen.getByText("Your turn")).toBeInTheDocument();
    expect(screen.queryByText(/In character · Margaret/)).not.toBeInTheDocument();

    const lens = screen.getByTestId("practice-lens");
    expect(lens).toHaveTextContent("Coach mode · out of role-play");

    await user.click(within(banner).getByRole("button", { name: "Open support" }));
    expect(onOpenSupport).toHaveBeenCalledTimes(1);
  });

  it("shows retry and guided-demo recovery when the live room fails", async () => {
    const user = userEvent.setup();
    const { onRetry, onWatchDemo } = renderView({
      errorDetail: "The voice room token endpoint returned 503.",
    });

    expect(
      screen.getByRole("heading", { name: /we couldn't bring margaret into the room/i }),
    ).toBeInTheDocument();
    expect(screen.getByText("The voice room token endpoint returned 503.")).toBeInTheDocument();
    expect(screen.queryByLabelText("Transcript and controls")).not.toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Try again" }));
    expect(onRetry).toHaveBeenCalledTimes(1);

    await user.click(screen.getByRole("button", { name: "Watch the guided demo instead" }));
    expect(onWatchDemo).toHaveBeenCalledTimes(1);
  });
});
