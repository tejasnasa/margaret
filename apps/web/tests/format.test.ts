import { describe, expect, it } from "vitest";
import {
  describeApproach,
  describeConsent,
  estimateNarrationMs,
  formatElapsed,
  labelApproach,
  labelConsent,
  selectNextTip,
  speakerLabel,
  trustLabelFor,
  trustToPercent,
} from "@/lib/format";
import type { FeedbackReport } from "@/lib/types";

const report: FeedbackReport = {
  headline: "A steady, respectful conversation.",
  summary: "Summary.",
  communication: { score: 4, observation: "Obs.", tip: "Use open questions." },
  consent: { score: 2, observation: "Obs.", tip: "Check consent each step." },
  dignity: { score: 3, observation: "Obs.", tip: "Name her strengths." },
  moments: [],
  support_required: false,
  trainer_note: null,
};

describe("format helpers", () => {
  it("formats elapsed seconds as m:ss", () => {
    expect(formatElapsed(0)).toBe("0:00");
    expect(formatElapsed(9)).toBe("0:09");
    expect(formatElapsed(59)).toBe("0:59");
    expect(formatElapsed(60)).toBe("1:00");
    expect(formatElapsed(305.9)).toBe("5:05");
    expect(formatElapsed(-5)).toBe("0:00");
    expect(formatElapsed(Number.NaN)).toBe("0:00");
  });

  it("gives sentence-case labels for approaches, consent and speakers", () => {
    expect(labelApproach("neutral")).toBe("Neutral");
    expect(labelApproach("respectful")).toBe("Respectful");
    expect(labelApproach("rushed")).toBe("Rushed");
    expect(labelApproach("forceful")).toBe("Forceful");
    expect(describeApproach("rushed")).toMatch(/pushed/i);

    expect(labelConsent("not_ready")).toBe("Not ready yet");
    expect(labelConsent("exploring")).toBe("Exploring what feels okay");
    expect(labelConsent("small_step_agreed")).toBe("A small step agreed");
    expect(labelConsent("shower_agreed")).toBe("Shower agreed");
    expect(describeConsent("not_ready")).toMatch(/valid place to pause/i);

    expect(speakerLabel("margaret")).toBe("Margaret");
    expect(speakerLabel("student")).toBe("You");
    expect(speakerLabel("coach")).toBe("Practice coach");
  });

  it("maps trust values to labels and a -5..5 bar", () => {
    expect(trustLabelFor(-5)).toBe("guarded and cornered");
    expect(trustLabelFor(-2)).toBe("guarded and cornered");
    expect(trustLabelFor(-1)).toBe("a little wary");
    expect(trustLabelFor(0)).toBe("polite but reserved");
    expect(trustLabelFor(1)).toBe("cautiously warming");
    expect(trustLabelFor(2)).toBe("cautiously warming");
    expect(trustLabelFor(3)).toBe("more at ease");
    expect(trustLabelFor(5)).toBe("genuinely comfortable with you");
    expect(trustToPercent(-5)).toBe(0);
    expect(trustToPercent(0)).toBe(50);
    expect(trustToPercent(5)).toBe(100);
    expect(trustToPercent(20)).toBe(100);
  });

  it("chooses the lowest-scoring dimension as the next-time tip", () => {
    expect(selectNextTip(report)).toEqual({
      dimension: "consent",
      label: "Consent",
      tip: "Check consent each step.",
    });

    const allEqual = {
      ...report,
      communication: { ...report.communication, score: 3 },
      consent: { ...report.consent, score: 3 },
      dignity: { ...report.dignity, score: 3 },
    };
    expect(selectNextTip(allEqual).dimension).toBe("communication");
  });

  it("estimates narration durations within sensible bounds", () => {
    expect(estimateNarrationMs("Short line.")).toBeGreaterThanOrEqual(1800);
    expect(estimateNarrationMs(Array(500).fill("word").join(" "))).toBe(10000);
    expect(estimateNarrationMs("One two three four five")).toBeGreaterThan(1800);
  });
});
