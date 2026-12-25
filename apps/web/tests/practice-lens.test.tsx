import { render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { PracticeLens } from "@/components/practice-lens";
import { DEMO_FALLBACK } from "@/lib/demo-data";
import { initialLiveState, liveStateFromConversationState } from "@/lib/live-state";
import type { LivePracticeState } from "@/lib/types";

const main = DEMO_FALLBACK.scenarios.find((scenario) => scenario.id === "main")!;
const support = DEMO_FALLBACK.scenarios.find((scenario) => scenario.id === "support_example")!;

describe("PracticeLens", () => {
  it("shows the initial neutral, reserved and empty state", () => {
    render(<PracticeLens state={initialLiveState("session-1")} />);
    const lens = screen.getByTestId("practice-lens");

    expect(within(lens).getByText("Neutral")).toBeInTheDocument();
    expect(within(lens).getByText("Polite but reserved")).toBeInTheDocument();
    expect(within(lens).getByText("Not ready yet")).toBeInTheDocument();
    expect(within(lens).getByText(/nothing shared yet/i)).toBeInTheDocument();

    const trust = within(lens).getByRole("progressbar", { name: /margaret's trust/i });
    expect(trust).toHaveAttribute("aria-valuemin", "-5");
    expect(trust).toHaveAttribute("aria-valuemax", "5");
    expect(trust).toHaveAttribute("aria-valuenow", "0");
    expect(trust.getAttribute("aria-valuetext")).toMatch(/polite but reserved/i);
  });

  it("updates approach, trust, consent and remembered details from state", () => {
    const state = liveStateFromConversationState(main.turns[9]!.state, "demo-main");
    render(<PracticeLens state={state} />);
    const lens = screen.getByTestId("practice-lens");

    expect(within(lens).getByText("Respectful")).toBeInTheDocument();
    expect(within(lens).getByText("5 turns so far")).toBeInTheDocument();
    expect(within(lens).getByText("Genuinely comfortable with you")).toBeInTheDocument();
    expect(within(lens).getByText("Exploring what feels okay")).toBeInTheDocument();
    expect(within(lens).getByText("Name: Sam")).toBeInTheDocument();
    expect(within(lens).getByText(/Offered: get you a warm towel/i)).toBeInTheDocument();
    expect(
      within(lens).getByRole("progressbar", { name: /margaret's trust/i }),
    ).toHaveAttribute("aria-valuenow", "5");
  });

  it("shows coach mode and never renders hidden directives", () => {
    const state = {
      ...liveStateFromConversationState(support.turns[4]!.state, "demo-support"),
      private_directive: "TOP SECRET DIRECTIVE",
    } as LivePracticeState & { private_directive: string };

    render(<PracticeLens state={state} />);
    const lens = screen.getByTestId("practice-lens");
    expect(within(lens).getByText("Coach mode · out of role-play")).toBeInTheDocument();
    expect(lens.textContent).not.toContain("TOP SECRET DIRECTIVE");
  });

  it("can be dismissed with the hide button", async () => {
    let closed = false;
    render(
      <PracticeLens
        state={initialLiveState("session-1")}
        onClose={() => {
          closed = true;
        }}
      />,
    );
    screen.getByRole("button", { name: /hide practice lens/i }).click();
    expect(closed).toBe(true);
  });
});
