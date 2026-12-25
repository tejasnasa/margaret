import { describe, expect, it } from "vitest";
import { DEMO_FALLBACK } from "@/lib/demo-data";
import {
  initialLiveState,
  liveStateFromConversationState,
  memoryChipsFromFacts,
  parseLiveState,
  STATE_TOPIC,
} from "@/lib/live-state";
import type { ConversationState } from "@/lib/types";

const mainScenario = DEMO_FALLBACK.scenarios.find((s) => s.id === "main")!;
const supportScenario = DEMO_FALLBACK.scenarios.find((s) => s.id === "support_example")!;
const sharingState = mainScenario.turns[9]!.state;

describe("live-state helpers", () => {
  it("builds a neutral initial live state", () => {
    expect(initialLiveState("session-1")).toMatchObject({
      type: STATE_TOPIC,
      version: 1,
      session_id: "session-1",
      mode: "in_character",
      in_character: true,
      approach: "neutral",
      trust: 0,
      trust_label: "polite but reserved",
      consent_stage: "not_ready",
      student_turns: 0,
      support_required: false,
      memory_chips: [],
    });
  });

  it("summarises remembered details into at most eight chips", () => {
    expect(
      memoryChipsFromFacts({
        name: "Sam",
        role: "first-year nursing student",
        offers: ["warm towel", "leave shower for another time"],
        commitments: ["come back in ten minutes"],
        preferences: ["strong tea", "roses", "knock first", "quiet", "warm room"],
      }),
    ).toEqual([
      "Name: Sam",
      "Role: first-year nursing student",
      "Prefers: strong tea",
      "Prefers: roses",
      "Prefers: knock first",
      "Prefers: quiet",
      "Prefers: warm room",
      "Offered: warm towel",
    ]);
  });

  it("converts conversation state for the lens, including coach mode", () => {
    const mainState = liveStateFromConversationState(sharingState, "demo-main");
    expect(mainState).toMatchObject({
      session_id: "demo-main",
      mode: "in_character",
      in_character: true,
      approach: "respectful",
      trust: 5,
      trust_label: "genuinely comfortable with you",
      consent_stage: "exploring",
      student_turns: 5,
      support_required: false,
    });
    expect(mainState.memory_chips).toContain("Name: Sam");
    expect(mainState.memory_chips).toContain("Offered: get you a warm towel");

    const coachState = liveStateFromConversationState(
      supportScenario.turns[4]!.state,
      "demo-support",
    );
    expect(coachState.mode).toBe("out_of_character");
    expect(coachState.in_character).toBe(false);
    expect(coachState.support_required).toBe(true);
  });

  it("parses a public state payload and drops hidden fields", () => {
    const payload = {
      ...liveStateFromConversationState(sharingState, "session-42"),
      memory_chips: ["Name: Sam", 7, null, "Role: nursing student"],
      private_directive: "SYSTEM SECRET — never show this to the student",
      hidden_notes: ["do not reveal"],
    };

    const parsed = parseLiveState(JSON.stringify(payload), "session-42");
    expect(parsed).not.toBeNull();
    expect(parsed).toEqual({
      type: STATE_TOPIC,
      version: 1,
      session_id: "session-42",
      mode: "in_character",
      in_character: true,
      approach: "respectful",
      trust: 5,
      trust_label: "genuinely comfortable with you",
      consent_stage: "exploring",
      student_turns: 5,
      support_required: false,
      memory_chips: ["Name: Sam", "Role: nursing student"],
    });
    expect(JSON.stringify(parsed)).not.toContain("SYSTEM SECRET");
    expect(JSON.stringify(parsed)).not.toContain("hidden_notes");
  });

  it("accepts Uint8Array payloads and clamps trust", () => {
    const payload = {
      ...initialLiveState("session-bytes"),
      trust: 99,
      approach: "rushed",
      memory_chips: [],
    };
    const bytes = new TextEncoder().encode(JSON.stringify(payload));
    const parsed = parseLiveState(bytes, "session-bytes");
    expect(parsed?.trust).toBe(5);
    expect(parsed?.approach).toBe("rushed");
    expect(parsed?.trust_label).toBe("genuinely comfortable with you");
  });

  it("rejects malformed, mismatched or unknown payloads", () => {
    const valid = JSON.stringify(initialLiveState("session-1"));
    expect(parseLiveState(valid)).not.toBeNull();
    expect(parseLiveState(valid, "session-2")).toBeNull();
    expect(parseLiveState("not json")).toBeNull();
    expect(parseLiveState("null")).toBeNull();
    expect(parseLiveState(JSON.stringify({ type: "other", version: 1 }))).toBeNull();
    expect(parseLiveState(JSON.stringify({ ...initialLiveState("s"), version: 2 }))).toBeNull();
    expect(parseLiveState(JSON.stringify({ ...initialLiveState("s"), approach: "rude" }))).toBeNull();
    expect(
      parseLiveState(JSON.stringify({ ...initialLiveState("s"), consent_stage: "forced" })),
    ).toBeNull();
    expect(parseLiveState(JSON.stringify({ ...initialLiveState("s"), mode: "unknown" }))).toBeNull();
    expect(parseLiveState(JSON.stringify({ ...initialLiveState("s"), trust: "high" }))).toBeNull();
  });

  it("fills safe labels for trusted server defaults", () => {
    const state: ConversationState = {
      ...supportScenario.turns[4]!.state,
      approach: "neutral",
      consent_stage: "not_ready",
    };
    const parsed = parseLiveState(
      JSON.stringify({
        ...liveStateFromConversationState(state, "session-3"),
        mode: "out_of_character",
        in_character: false,
        support_required: true,
        trust_label: "",
        student_turns: -2,
        memory_chips: "bad",
      }),
      "session-3",
    );
    expect(parsed).toMatchObject({
      mode: "out_of_character",
      in_character: false,
      support_required: true,
      student_turns: 0,
      memory_chips: [],
      trust_label: "polite but reserved",
    });
  });
});
