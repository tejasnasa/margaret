"use client";

import { useEffect, useMemo, useState } from "react";
import type { AgentState, ReceivedMessage } from "@livekit/components-react";
import { Mic, MessageSquareText, Phone } from "lucide-react";
import { LiveRoomView } from "@/components/live-room-view";
import { SupportDialog } from "@/components/support-dialog";
import { DEMO_FALLBACK } from "@/lib/demo-data";
import { liveStateFromConversationState } from "@/lib/live-state";
import type { DemoScenario, DemoTurn } from "@/lib/types";

export type PreviewMode = "live" | "coach" | "support";

const FIXED_BASE_TIME = Date.parse("2026-12-25T10:00:00Z");

function previewMessages(scenario: DemoScenario, turns: DemoTurn[], idPrefix: string): ReceivedMessage[] {
  return turns.map((turn, index) => {
    const isLocal = turn.speaker === "student";
    return {
      id: `${idPrefix}-turn-${index + 1}`,
      timestamp: FIXED_BASE_TIME + index * 6000,
      message: turn.text,
      from: {
        identity: isLocal ? "student" : "agent-margaret",
        name: isLocal ? "Sam" : turn.speaker === "coach" ? "Practice coach" : "Margaret",
        isLocal,
        isAgent: !isLocal,
      },
      attributes: {},
      scenario: scenario.id,
    } as unknown as ReceivedMessage;
  });
}

function previewVisualizerBar() {
  const bars = [14, 26, 38, 20, 34, 16, 24];
  return (
    <div className="mt-3 flex justify-center" aria-hidden="true">
      <div className="visualizer-bar-editorial flex h-[42px] items-center justify-center gap-1 text-terracotta/80">
        {bars.map((height, index) => (
          <span
            key={index}
            className="w-1.5 rounded-full bg-current"
            style={{ height }}
          />
        ))}
      </div>
    </div>
  );
}

function previewControls() {
  return (
    <div
      className="practice-control-bar flex items-center justify-center gap-2"
      role="group"
      aria-label="Preview of live controls"
    >
      <span className="flex h-9 w-9 items-center justify-center rounded-full bg-forest text-paper-light">
        <Mic aria-hidden="true" className="h-4 w-4" />
      </span>
      <span className="flex h-9 w-9 items-center justify-center rounded-full border border-forest/15 bg-paper-light text-forest">
        <MessageSquareText aria-hidden="true" className="h-4 w-4" />
      </span>
      <span className="flex h-9 w-9 items-center justify-center rounded-full bg-terracotta text-paper-light">
        <Phone aria-hidden="true" className="h-4 w-4" />
      </span>
    </div>
  );
}

export function PreviewStudio({ initialMode }: { initialMode: PreviewMode }) {
  const [mode, setMode] = useState<PreviewMode>(initialMode);
  const [lensOpen, setLensOpen] = useState(true);
  const [supportOpen, setSupportOpen] = useState(initialMode === "support");
  const [mounted, setMounted] = useState(false);

  useEffect(() => {
    setMounted(true);
  }, []);

  const main = useMemo(
    () => DEMO_FALLBACK.scenarios.find((scenario) => scenario.id === "main") ?? DEMO_FALLBACK.scenarios[0]!,
    [],
  );
  const support = useMemo(
    () =>
      DEMO_FALLBACK.scenarios.find((scenario) => scenario.id === "support_example") ??
      DEMO_FALLBACK.scenarios[0]!,
    [],
  );

  if (!mounted) {
    return (
      <div className="flex min-h-dvh items-center justify-center text-sm text-ink/60">
        Loading studio preview…
      </div>
    );
  }

  const isCoach = mode === "coach";
  const scenario = isCoach ? support : main;
  const turns = isCoach ? support.turns : main.turns.slice(0, 9);
  const stateTurn = isCoach ? support.turns[support.turns.length - 1]! : main.turns[8]!;
  const state = liveStateFromConversationState(stateTurn.state, `preview-${mode}`);
  const messages = previewMessages(scenario, turns, mode);
  const agentState: AgentState = "speaking";

  return (
    <>
      <LiveRoomView
        state={state}
        agentState={agentState}
        elapsed={42}
        messages={messages}
        lensOpen={lensOpen}
        onToggleLens={() => setLensOpen((open) => !open)}
        onOpenSupport={() => setSupportOpen(true)}
        onRetry={() => setMode((current) => current)}
        onWatchDemo={() => setMode("live")}
        retrying={false}
        ending={false}
        pausedNotice={false}
        supportOpen={supportOpen}
        isConnected
        visualizerBar={previewVisualizerBar()}
        startAudioControl={
          <span className="inline-flex h-9 items-center rounded-full border border-forest/30 bg-paper-light px-4 text-sm font-semibold text-forest">
            Tap to hear Margaret
          </span>
        }
        controls={previewControls()}
      />
      {supportOpen ? (
        <SupportDialog
          onClose={() => setSupportOpen(false)}
          onEndPractice={() => setSupportOpen(false)}
        />
      ) : null}
    </>
  );
}
