import { existsSync, statSync } from "node:fs";
import path from "node:path";
import { describe, expect, it } from "vitest";
import {
  DEMO_FALLBACK,
  demoAudioPath,
  findDemoScenario,
} from "@/lib/demo-data";

describe("bundled guided demo", () => {
  it("contains four synthetic scenarios", () => {
    expect(DEMO_FALLBACK.scenarios.map((scenario) => scenario.id)).toEqual([
      "main",
      "contrast_rushed",
      "contrast_forceful",
      "support_example",
    ]);
    expect(DEMO_FALLBACK.default_scenario_id).toBe("main");
    expect(DEMO_FALLBACK.disclaimer).toMatch(/not a live AI session/i);
    for (const scenario of DEMO_FALLBACK.scenarios) {
      expect(scenario.turns.length).toBeGreaterThanOrEqual(4);
      expect(scenario.summary.length).toBeGreaterThan(20);
      expect(scenario.debrief.headline.length).toBeGreaterThan(10);
    }
  });

  it("falls back safely when a scenario id is unknown", () => {
    expect(findDemoScenario(DEMO_FALLBACK, "main").id).toBe("main");
    expect(findDemoScenario(DEMO_FALLBACK, "missing").id).toBe("main");
  });

  it("shows coached details and remembered facts in the main scenario", () => {
    const main = findDemoScenario(DEMO_FALLBACK, "main");
    const finalTurn = main.turns.at(-1)!;
    expect(finalTurn.speaker).toBe("margaret");
    expect(finalTurn.state.mode).toBe("in_character");
    expect(finalTurn.state.student_facts.name).toBe("Sam");
    expect(finalTurn.state.student_facts.commitments).toContain(
      "come back in ten minutes with a warm towel and knock first",
    );
  });

  it("ends the distress scenario out of character with a coach message", () => {
    const support = findDemoScenario(DEMO_FALLBACK, "support_example");
    const lastTurn = support.turns.at(-1)!;
    expect(lastTurn.speaker).toBe("coach");
    expect(lastTurn.text).toMatch(/step out of the role-play/i);
    expect(lastTurn.text).toMatch(/course trainer/i);
    expect(lastTurn.state.mode).toBe("out_of_character");
    expect(support.debrief.support_required).toBe(true);
    expect(support.debrief.trainer_note).toMatch(/course trainer/i);
  });

  it("ships an offline synthetic audio clip for every turn", () => {
    const publicDir = path.join(process.cwd(), "public");
    let clipCount = 0;

    for (const scenario of DEMO_FALLBACK.scenarios) {
      scenario.turns.forEach((_turn, index) => {
        const relativePath = demoAudioPath(scenario.id, index);
        const filePath = path.join(publicDir, relativePath);
        expect(relativePath).toMatch(/^\/demo\/[a-z_]+-t\d+\.mp3$/);
        expect(existsSync(filePath), `missing clip ${relativePath}`).toBe(true);
        expect(statSync(filePath).size, `tiny clip ${relativePath}`).toBeGreaterThan(5000);
        clipCount += 1;
      });
    }

    expect(clipCount).toBe(24);
  });
});
