"use client";

import { useEffect, useState } from "react";
import { DebriefGate } from "@/components/debrief-screen";
import { GuidedDemo } from "@/components/guided-demo";
import { LiveSession } from "@/components/live-session";
import { WelcomeScreen } from "@/components/welcome-screen";
import type {
  DebriefSource,
  FeedbackReport,
  LiveEndOutcome,
  SessionCreateResponse,
} from "@/lib/types";

type StudioScreen =
  | { name: "welcome" }
  | { name: "live"; session: SessionCreateResponse }
  | { name: "demo" }
  | {
      name: "debrief";
      feedback: FeedbackReport | null;
      source: DebriefSource;
      sessionId?: string;
      pendingReason?: string;
      scenarioLabel?: string;
      manualSupport?: boolean;
    };

export function PracticeStudio() {
  const [screen, setScreen] = useState<StudioScreen>({ name: "welcome" });

  useEffect(() => {
    window.scrollTo({ top: 0, behavior: "auto" });
    const main = document.getElementById("main-content");
    if (main) {
      main.setAttribute("tabindex", "-1");
      main.focus({ preventScroll: true });
    }
  }, [screen.name]);

  function goHome() {
    setScreen({ name: "welcome" });
  }

  if (screen.name === "live") {
    return (
      <LiveSession
        key={screen.session.session_id}
        sessionInfo={screen.session}
        onEnd={(outcome: LiveEndOutcome) => {
          setScreen({
            name: "debrief",
            feedback: null,
            source: "live",
            sessionId: outcome.sessionId,
            pendingReason: outcome.reason,
            manualSupport: outcome.manualSupport,
          });
        }}
        onWatchDemo={() => setScreen({ name: "demo" })}
      />
    );
  }

  if (screen.name === "demo") {
    return (
      <GuidedDemo
        onComplete={({ feedback, scenarioLabel }) => {
          setScreen({
            name: "debrief",
            feedback,
            source: "demo",
            scenarioLabel,
            manualSupport: false,
          });
        }}
        onExit={goHome}
      />
    );
  }

  if (screen.name === "debrief") {
    return (
      <DebriefGate
        feedback={screen.feedback}
        source={screen.source}
        sessionId={screen.sessionId}
        pendingReason={screen.pendingReason}
        scenarioLabel={screen.scenarioLabel}
        manualSupport={screen.manualSupport}
        onPracticeAgain={goHome}
      />
    );
  }

  return (
    <WelcomeScreen
      onBeginLive={(session) => setScreen({ name: "live", session })}
      onWatchDemo={() => setScreen({ name: "demo" })}
    />
  );
}
