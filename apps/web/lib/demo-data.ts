import rawDemo from "@/lib/demo-fallback.json";
import type { DemoPayload, DemoScenario } from "@/lib/types";

const bundledDemo = rawDemo as unknown as DemoPayload;

export const DEMO_FALLBACK: DemoPayload = bundledDemo;

export function findDemoScenario(
  demo: DemoPayload,
  scenarioId: string,
): DemoScenario {
  return (
    demo.scenarios.find((scenario) => scenario.id === scenarioId) ??
    demo.scenarios.find((scenario) => scenario.id === demo.default_scenario_id) ??
    demo.scenarios[0]!
  );
}

export function demoAudioPath(scenarioId: string, turnIndex: number): string {
  return `/demo/${encodeURIComponent(scenarioId)}-t${turnIndex + 1}.mp3`;
}
