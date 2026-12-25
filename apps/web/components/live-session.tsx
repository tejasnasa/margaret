"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  useAgent,
  useDataChannel,
  useSession,
  useSessionMessages,
} from "@livekit/components-react";
import { ConnectionState, TokenSource } from "livekit-client";
import { AgentAudioVisualizerAura } from "@/components/agent-audio-visualizer-aura";
import { AgentAudioVisualizerBar } from "@/components/agent-audio-visualizer-bar";
import { AgentControlBar } from "@/components/agent-control-bar";
import { AgentSessionProvider } from "@/components/agent-session-provider";
import { LiveRoomView } from "@/components/live-room-view";
import { StartAudioButton } from "@/components/start-audio-button";
import { SupportDialog } from "@/components/support-dialog";
import { liveKitTokenEndpoint } from "@/lib/api";
import { initialLiveState, parseLiveState, STATE_TOPIC } from "@/lib/live-state";
import type {
  LiveEndOutcome,
  LivePracticeState,
  SessionCreateResponse,
} from "@/lib/types";

interface LiveSessionProps {
  sessionInfo: SessionCreateResponse;
  onEnd: (outcome: LiveEndOutcome) => void;
  onWatchDemo: () => void;
}

interface LiveSessionBodyProps {
  sessionInfo: SessionCreateResponse;
  session: ReturnType<typeof useSession>;
  startError: string | null;
  retrying: boolean;
  onRetry: () => void;
  onEndPractice: (reason: string, manualSupport: boolean) => void;
  onWatchDemo: () => void;
  supportOpen: boolean;
  onOpenSupport: () => void;
  ending: boolean;
}

function friendlyConnectionError(error: unknown): string {
  const name = error instanceof DOMException ? error.name : "";
  const message = error instanceof Error ? error.message : "";

  if (name === "NotAllowedError" || /permission|notallowed/i.test(message)) {
    return "We couldn't use your microphone. Allow microphone access in your browser and try again, or open the transcript controls to type, or switch to the guided demo.";
  }
  if (name === "NotFoundError" || /no device|notfound/i.test(message)) {
    return "No microphone was found. Connect a microphone and try again, or switch to the guided demo.";
  }
  return "We couldn't open the live voice room. Check that Docker Compose, the API and the Margaret agent are running, then try again — or switch to the guided demo, which needs no keys.";
}

export function LiveSession({ sessionInfo, onEnd, onWatchDemo }: LiveSessionProps) {
  const tokenSource = useMemo(
    () => TokenSource.endpoint(liveKitTokenEndpoint(sessionInfo.session_id)),
    [sessionInfo.session_id],
  );
  const agentMetadata = useMemo(
    () => JSON.stringify({ session_id: sessionInfo.session_id }),
    [sessionInfo.session_id],
  );
  const session = useSession(tokenSource, {
    agentName: "margaret",
    agentMetadata,
  });

  const startedRef = useRef(false);
  const endingRef = useRef(false);
  const [startError, setStartError] = useState<string | null>(null);
  const [retrying, setRetrying] = useState(false);
  const [ending, setEnding] = useState(false);
  const [supportOpen, setSupportOpen] = useState(false);

  const startSession = useCallback(async () => {
    setStartError(null);
    try {
      await session.start();
    } catch (error) {
      setStartError(friendlyConnectionError(error));
    }
  }, [session]);

  useEffect(() => {
    if (startedRef.current) return;
    startedRef.current = true;
    void startSession();
  }, [startSession]);

  async function handleRetry() {
    if (retrying) return;
    setRetrying(true);
    try {
      await session.start().catch((error: unknown) => {
        setStartError(friendlyConnectionError(error));
      });
    } finally {
      setRetrying(false);
    }
  }

  async function endPractice(reason: string, manualSupport: boolean) {
    if (endingRef.current) return;
    endingRef.current = true;
    setEnding(true);
    setSupportOpen(false);
    try {
      await session.end();
    } catch {
      // Even if disconnect is noisy, the backend can still finalize the session.
    }
    onEnd({
      sessionId: sessionInfo.session_id,
      reason,
      manualSupport,
    });
  }

  return (
    <>
      <AgentSessionProvider session={session} muted={supportOpen}>
        <LiveSessionBody
          sessionInfo={sessionInfo}
          session={session}
          startError={startError}
          retrying={retrying}
          onRetry={() => void handleRetry()}
          onEndPractice={(reason, manualSupport) => void endPractice(reason, manualSupport)}
          onWatchDemo={onWatchDemo}
          supportOpen={supportOpen}
          onOpenSupport={() => setSupportOpen(true)}
          ending={ending}
        />
      </AgentSessionProvider>
      {supportOpen ? (
        <SupportDialog
          onClose={() => setSupportOpen(false)}
          onEndPractice={() => void endPractice("student_pause", true)}
          ending={ending}
        />
      ) : null}
    </>
  );
}

function LiveSessionBody({
  sessionInfo,
  session,
  startError,
  retrying,
  onRetry,
  onEndPractice,
  onWatchDemo,
  supportOpen,
  onOpenSupport,
  ending,
}: LiveSessionBodyProps) {
  const agent = useAgent();
  const { messages } = useSessionMessages(session);
  const [liveState, setLiveState] = useState<LivePracticeState | null>(null);
  const [lensOpen, setLensOpen] = useState(false);
  const [chatOpen, setChatOpen] = useState(false);
  const [deviceError, setDeviceError] = useState<string | null>(null);
  const [elapsed, setElapsed] = useState(0);
  const [waitingTooLong, setWaitingTooLong] = useState(false);
  const [pausedNotice, setPausedNotice] = useState(false);
  const startedAtRef = useRef<number | null>(null);

  const handleStateMessage = useCallback(
    (message: { payload: Uint8Array }) => {
      const parsed = parseLiveState(message.payload, sessionInfo.session_id);
      if (parsed) setLiveState(parsed);
    },
    [sessionInfo.session_id],
  );
  useDataChannel(STATE_TOPIC, handleStateMessage);

  useEffect(() => {
    if (!agent.isConnected) return;
    if (startedAtRef.current === null) startedAtRef.current = Date.now();
    const update = () => {
      if (startedAtRef.current !== null) {
        setElapsed(Math.floor((Date.now() - startedAtRef.current) / 1000));
      }
    };
    update();
    const timer = window.setInterval(update, 1000);
    return () => window.clearInterval(timer);
  }, [agent.isConnected]);

  useEffect(() => {
    if (agent.isConnected || startError || agent.state === "failed") {
      setWaitingTooLong(false);
      return;
    }
    const timer = window.setTimeout(() => setWaitingTooLong(true), 9000);
    return () => window.clearTimeout(timer);
  }, [agent.isConnected, agent.state, startError]);

  useEffect(() => {
    if (!supportOpen) return;
    setPausedNotice(true);
    void session.room.localParticipant.setMicrophoneEnabled(false).catch(() => undefined);
  }, [supportOpen, session.room]);

  const effectiveState = liveState ?? initialLiveState(sessionInfo.session_id);
  const reconnecting =
    session.connectionState === ConnectionState.Reconnecting ||
    session.connectionState === ConnectionState.SignalReconnecting;
  const errorDetail =
    startError ??
    (agent.failureReasons && agent.failureReasons.length > 0
      ? agent.failureReasons.join(" ")
      : agent.state === "failed"
        ? "The live voice room closed before Margaret could settle in."
        : null);

  return (
    <LiveRoomView
      state={effectiveState}
      agentState={agent.state}
      elapsed={elapsed}
      messages={messages}
      waitingTooLong={waitingTooLong}
      errorDetail={errorDetail}
      reconnecting={reconnecting}
      lensOpen={lensOpen}
      onToggleLens={() => setLensOpen((open) => !open)}
      onOpenSupport={onOpenSupport}
      onRetry={onRetry}
      onWatchDemo={onWatchDemo}
      retrying={retrying}
      ending={ending}
      pausedNotice={pausedNotice}
      supportOpen={supportOpen}
      deviceError={deviceError}
      onDismissDeviceError={() => setDeviceError(null)}
      isConnected={agent.isConnected}
      aura={
        <AgentAudioVisualizerAura
          state={agent.state}
          audioTrack={agent.microphoneTrack}
          color="var(--terracotta)"
          themeMode="light"
          size="xl"
          aria-hidden="true"
          className="pointer-events-none absolute -inset-8 h-[calc(100%+4rem)] w-[calc(100%+4rem)] opacity-80"
        />
      }
      visualizerBar={
        <div className="mt-3 flex justify-center">
          <AgentAudioVisualizerBar
            size="sm"
            state={agent.state}
            audioTrack={agent.microphoneTrack}
            color="var(--terracotta)"
            barCount={7}
            className="visualizer-bar-editorial !h-[42px]"
            aria-hidden="true"
          />
        </div>
      }
      startAudioControl={
        <StartAudioButton
          label="Tap to hear Margaret"
          variant="outline"
          size="default"
          className="!h-9 !rounded-full !border-forest/30 !bg-paper-light !px-4 !text-sm !font-semibold !text-forest hover:!bg-forest/[0.08]"
        />
      }
      controls={
        <AgentControlBar
          variant="livekit"
          controls={{
            microphone: true,
            camera: false,
            screenShare: false,
            chat: true,
            leave: true,
          }}
          saveUserChoices={false}
          isChatOpen={chatOpen}
          onIsChatOpenChange={setChatOpen}
          isConnected={session.isConnected}
          onDisconnect={() => onEndPractice("student_ended", false)}
          onDeviceError={() =>
            setDeviceError(
              "We couldn't use your microphone. Check your browser's microphone permission, or open the transcript controls to type a turn instead.",
            )
          }
          className="practice-control-bar"
        />
      }
    />
  );
}
