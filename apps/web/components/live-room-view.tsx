"use client";

import type { ReactNode } from "react";
import type { AgentState, ReceivedMessage } from "@livekit/components-react";
import {
  AlertCircle,
  Clock3,
  Eye,
  EyeOff,
  LifeBuoy,
  Loader2,
  RefreshCw,
  ShieldCheck,
  WifiOff,
} from "lucide-react";
import { AgentChatTranscript } from "@/components/agent-chat-transcript";
import { MargaretPortrait, type PortraitState } from "@/components/margaret-portrait";
import { PracticeLens } from "@/components/practice-lens";
import { StudioFooter } from "@/components/studio-footer";
import { StudioHeader } from "@/components/studio-header";
import { EMERGENCY_NOTE, TRAINER_CONTACT, TRAINER_NAME } from "@/lib/constants";
import { formatElapsed, labelApproach, sentenceCase } from "@/lib/format";
import type { LivePracticeState } from "@/lib/types";
import { cn } from "@/lib/utils";

export const TRANSCRIPT_LABELS = {
  thinking: "Margaret is thinking…",
  messageAnnouncement: (text: string, message: { from?: { isLocal?: boolean } }) =>
    `${message.from?.isLocal ? "You" : "Margaret"}: ${text}`,
};

function describeAgentState(
  state: AgentState,
  waitingTooLong: boolean,
): { label: string; detail: string } {
  switch (state) {
    case "listening":
      return { label: "Your turn", detail: "Margaret is listening. Take your time." };
    case "thinking":
      return { label: "Margaret is thinking…", detail: "She's considering what you said." };
    case "speaking":
      return {
        label: "Margaret is speaking",
        detail: "Listen to her pace and what she notices.",
      };
    case "idle":
      return { label: "Margaret is ready", detail: "She's here with you." };
    case "failed":
      return { label: "Margaret couldn't join", detail: "The practice room is still open." };
    case "disconnected":
      return { label: "Session disconnected", detail: "You can still view your debrief." };
    case "connecting":
    case "initializing":
    case "pre-connect-buffering":
    default:
      return waitingTooLong
        ? {
            label: "Margaret is taking a little longer…",
            detail:
              "Check that the local stack is running and microphone access is allowed. You can keep waiting or try again.",
          }
        : {
            label: "Margaret is joining…",
            detail: "She's settling in. Your microphone will open once she says hello.",
          };
  }
}

function portraitStateFor(agentState: AgentState, coachMode: boolean): PortraitState {
  if (coachMode) return "coach";
  if (agentState === "speaking") return "speaking";
  if (agentState === "listening") return "listening";
  if (
    agentState === "thinking" ||
    agentState === "connecting" ||
    agentState === "initializing" ||
    agentState === "pre-connect-buffering"
  ) {
    return "thinking";
  }
  return "idle";
}

export interface LiveRoomViewProps {
  state: LivePracticeState;
  agentState: AgentState;
  elapsed: number;
  messages: ReceivedMessage[];
  waitingTooLong?: boolean;
  errorDetail?: string | null;
  reconnecting?: boolean;
  lensOpen: boolean;
  onToggleLens: () => void;
  onOpenSupport: () => void;
  onRetry: () => void;
  onWatchDemo: () => void;
  retrying?: boolean;
  ending?: boolean;
  pausedNotice?: boolean;
  supportOpen?: boolean;
  deviceError?: string | null;
  onDismissDeviceError?: () => void;
  isConnected?: boolean;
  aura?: ReactNode;
  visualizerBar?: ReactNode;
  startAudioControl?: ReactNode;
  controls?: ReactNode;
}

/**
 * Presentational room view shared by the live session and the local visual QA route.
 * LiveKit hooks stay in `LiveSession`; this component only renders public state.
 */
export function LiveRoomView({
  state,
  agentState,
  elapsed,
  messages,
  waitingTooLong = false,
  errorDetail = null,
  reconnecting = false,
  lensOpen,
  onToggleLens,
  onOpenSupport,
  onRetry,
  onWatchDemo,
  retrying = false,
  ending = false,
  pausedNotice = false,
  supportOpen = false,
  deviceError = null,
  onDismissDeviceError,
  isConnected = false,
  aura,
  visualizerBar,
  startAudioControl,
  controls,
}: LiveRoomViewProps) {
  const coachMode = state.support_required || !state.in_character;
  const portraitState = portraitStateFor(agentState, coachMode);
  const status = describeAgentState(agentState, waitingTooLong);
  const connectionFailed = Boolean(errorDetail) || agentState === "failed";
  const failureDetail =
    errorDetail ??
    (agentState === "failed"
      ? "The live voice room closed before Margaret could settle in."
      : null);

  return (
    <div className="relative min-h-dvh">
      <StudioHeader context="Live role-play · Synthetic resident" />

      <main
        id="main-content"
        className="mx-auto w-full max-w-[88rem] px-4 pb-4 pt-3 sm:px-7 lg:px-10"
      >
        <div className="flex flex-wrap items-end justify-between gap-4">
          <div>
            <p className="eyebrow text-terracotta">Live role-play · Synthetic resident</p>
            <h1 className="mt-1.5 font-display text-[2.1rem] leading-none text-forest-deep sm:text-4xl">
              A conversation with Margaret
            </h1>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <span className="tag-chip tabular-nums">
              <Clock3 aria-hidden="true" className="h-3.5 w-3.5" />
              <span aria-hidden="true">{formatElapsed(elapsed)}</span>
              <span className="sr-only">Elapsed time {formatElapsed(elapsed)}</span>
            </span>
            <button
              type="button"
              className="btn-secondary !px-4 !py-2 !text-sm"
              onClick={onToggleLens}
              aria-expanded={lensOpen}
              aria-controls="practice-lens-region"
            >
              {lensOpen ? (
                <EyeOff aria-hidden="true" className="h-4 w-4" />
              ) : (
                <Eye aria-hidden="true" className="h-4 w-4" />
              )}
              {lensOpen ? "Hide practice lens" : "Practice lens"}
            </button>
            <button type="button" className="btn-support" onClick={onOpenSupport}>
              <LifeBuoy aria-hidden="true" className="h-4 w-4" />
              I need to pause
            </button>
          </div>
        </div>

        <div
          className={cn(
            "mt-5 flex items-start gap-3 rounded-2xl border px-4 py-3 text-sm transition-colors",
            coachMode
              ? "border-terracotta/35 bg-terracotta/[0.09] text-terracotta-deep"
              : "border-forest/15 bg-forest/[0.045] text-forest-deep",
          )}
          data-testid="mode-banner"
          role="status"
        >
          {coachMode ? (
            <LifeBuoy aria-hidden="true" className="mt-0.5 h-5 w-5 shrink-0 text-terracotta-deep" />
          ) : (
            <ShieldCheck aria-hidden="true" className="mt-0.5 h-5 w-5 shrink-0 text-forest" />
          )}
          <div className="min-w-0 flex-1">
            <p className="font-semibold">
              {coachMode ? "Coach mode · out of role-play" : "In character · Margaret, 82"}
            </p>
            <p
              className={cn(
                "mt-0.5 text-xs leading-relaxed sm:text-[0.8rem]",
                coachMode ? "text-ink/72" : "text-ink/60",
              )}
            >
              {coachMode
                ? `Margaret has stepped out of role-play to support you. Your wellbeing comes first — contact ${TRAINER_NAME} (${TRAINER_CONTACT}). ${EMERGENCY_NOTE}`
                : "Margaret responds to how you approach her. Speak naturally; there is no perfect script."}
            </p>
          </div>
          {coachMode ? (
            <button type="button" className="btn-support shrink-0" onClick={onOpenSupport}>
              Open support
            </button>
          ) : null}
        </div>

        {reconnecting && !connectionFailed ? (
          <div
            role="status"
            className="mt-4 flex items-start gap-3 rounded-2xl border border-gold/40 bg-gold/10 px-4 py-3 text-sm text-ink/80"
          >
            <WifiOff aria-hidden="true" className="mt-0.5 h-4 w-4 shrink-0 text-gold" />
            <p>
              <span className="font-semibold">Connection interrupted.</span> Trying to reconnect to
              Margaret. If this doesn&apos;t recover, end the practice to see your debrief.
            </p>
          </div>
        ) : null}

        {connectionFailed ? (
          <section
            className="paper-panel mx-auto mt-8 max-w-2xl p-6 text-center sm:p-9"
            aria-labelledby="live-error-heading"
          >
            <span className="mx-auto flex h-14 w-14 items-center justify-center rounded-full border border-terracotta/30 bg-terracotta/10 text-terracotta-deep">
              <AlertCircle aria-hidden="true" className="h-6 w-6" />
            </span>
            <p className="eyebrow mt-5 text-terracotta">Live room</p>
            <h2
              id="live-error-heading"
              className="mt-2 font-display text-3xl leading-tight text-forest-deep sm:text-4xl"
            >
              We couldn&apos;t bring Margaret into the room.
            </h2>
            <p className="mx-auto mt-3 max-w-lg text-sm leading-relaxed text-ink/70">
              {failureDetail}
            </p>
            <div className="mt-6 flex flex-col justify-center gap-3 sm:flex-row">
              <button type="button" className="btn-primary" onClick={onRetry} disabled={retrying}>
                {retrying ? (
                  <Loader2 aria-hidden="true" className="h-4 w-4 animate-spin" />
                ) : (
                  <RefreshCw aria-hidden="true" className="h-4 w-4" />
                )}
                {retrying ? "Trying again…" : "Try again"}
              </button>
              <button type="button" className="btn-secondary" onClick={onWatchDemo}>
                Watch the guided demo instead
              </button>
            </div>
            <p className="mt-5 text-xs leading-relaxed text-ink/55">
              For technical checks: the API, LiveKit server and agent worker all need to be running
              locally, and the agent needs OPENROUTER_API_KEY for live voice.
            </p>
          </section>
        ) : (
          <div className="mt-5 grid gap-5 lg:grid-cols-[minmax(0,0.9fr)_minmax(0,1.1fr)]">
            <section
              aria-label="Margaret"
              className="paper-panel relative overflow-hidden p-5 sm:p-6"
            >
              <div
                className={cn(
                  "relative mx-auto w-full max-w-[330px]",
                  `portrait--${portraitState}`,
                )}
              >
                <div className="pointer-events-none relative z-10 overflow-hidden rounded-[2rem] border border-forest/12 bg-paper shadow-[0_26px_50px_-32px_rgba(23,51,38,0.55)]">
                  <MargaretPortrait
                    state={portraitState}
                    className="aspect-[7/8] w-full"
                    title={`Illustrated Margaret, ${status.label.toLowerCase()}.`}
                  />
                </div>
                <div className="portrait-glow" aria-hidden="true" />
                {aura}
              </div>

              {visualizerBar}

              <div className="mt-2 text-center" role="status" aria-live="polite">
                <p className="font-display text-2xl leading-tight text-forest-deep">
                  {status.label}
                </p>
                <p className="mx-auto mt-1 max-w-sm text-sm leading-relaxed text-ink/65">
                  {status.detail}
                </p>
              </div>

              {startAudioControl ? <div className="mt-4 flex justify-center">{startAudioControl}</div> : null}

              {pausedNotice && !supportOpen ? (
                <p className="mx-auto mt-3 max-w-sm rounded-xl border border-gold/35 bg-gold/10 px-3 py-2 text-center text-xs leading-relaxed text-ink/75">
                  Your microphone stays muted after a pause. Use the microphone control when
                  you&apos;re ready to speak again.
                </p>
              ) : null}

              <div className="mt-5 grid grid-cols-3 gap-2 border-t border-forest/10 pt-4 text-center">
                {[
                  ["Mode", coachMode ? "Coach" : "In character"],
                  ["Approach", labelApproach(state.approach)],
                  ["Trust", sentenceCase(state.trust_label)],
                ].map(([term, value]) => (
                  <div key={term} className="min-w-0">
                    <p className="eyebrow text-[0.56rem] text-ink/45">{term}</p>
                    <p className="mt-1 truncate text-xs font-semibold text-forest-deep">
                      {value}
                    </p>
                  </div>
                ))}
              </div>
            </section>

            <section
              aria-label="Transcript and controls"
              className="paper-panel flex flex-col p-4 sm:p-5"
            >
              <div className="flex flex-wrap items-center justify-between gap-3 px-1 pb-3">
                <div>
                  <p className="eyebrow text-ink/50">Live transcript</p>
                  <h2 className="mt-1 font-display text-2xl leading-tight text-forest-deep">
                    What you&apos;re saying
                  </h2>
                </div>
                <div className="flex flex-wrap items-center gap-2 text-xs font-medium text-ink/55">
                  <span className="inline-flex items-center gap-1.5">
                    <span
                      aria-hidden="true"
                      className="inline-block h-2 w-2 rounded-full bg-forest"
                    />
                    Margaret
                  </span>
                  <span className="inline-flex items-center gap-1.5">
                    <span
                      aria-hidden="true"
                      className="inline-block h-2 w-2 rounded-full bg-terracotta"
                    />
                    You
                  </span>
                </div>
              </div>

              <div className="relative h-[330px] shrink-0 sm:h-[380px] lg:h-auto lg:min-h-0 lg:flex-1">
                {messages.length === 0 ? (
                  <div className="absolute inset-0 flex flex-col items-center justify-center gap-3 rounded-2xl border border-dashed border-forest/15 bg-paper-light/40 px-6 text-center">
                    <span className="flex h-11 w-11 items-center justify-center rounded-full border border-forest/20 bg-forest/[0.06] font-display text-xl italic text-forest">
                      M
                    </span>
                    <p className="max-w-xs text-sm leading-relaxed text-ink/60">
                      {isConnected
                        ? "Margaret's words will appear here as she speaks. Take a breath and say hello when you're ready."
                        : "Margaret will greet you as soon as she joins. You can type instead using the transcript button below."}
                    </p>
                  </div>
                ) : null}
                <AgentChatTranscript
                  agentState={agentState}
                  messages={messages}
                  labels={TRANSCRIPT_LABELS}
                  scrollAnchor="user"
                  className={cn(
                    "editorial-transcript h-full",
                    messages.length === 0 && "pointer-events-none opacity-0",
                  )}
                />
              </div>

              {deviceError ? (
                <div
                  role="alert"
                  className="mt-3 flex items-start justify-between gap-3 rounded-2xl border border-terracotta/35 bg-terracotta/[0.08] px-3.5 py-2.5 text-xs leading-relaxed text-ink/78"
                >
                  <span className="flex items-start gap-2">
                    <AlertCircle
                      aria-hidden="true"
                      className="mt-0.5 h-4 w-4 shrink-0 text-terracotta-deep"
                    />
                    {deviceError}
                  </span>
                  <button
                    type="button"
                    className="shrink-0 font-semibold text-terracotta-deep underline-offset-2 hover:underline"
                    onClick={onDismissDeviceError}
                  >
                    Dismiss
                  </button>
                </div>
              ) : null}

              <div className="mt-4">
                {controls}
                <p className="mt-2.5 px-1 text-xs leading-relaxed text-ink/52">
                  {ending
                    ? "Ending the practice and preparing your debrief…"
                    : "Speak naturally and pause whenever you need. Use the transcript button to type a turn instead of speaking. Ending the practice is always okay."}
                </p>
              </div>
            </section>
          </div>
        )}

        {lensOpen && !connectionFailed ? (
          <div id="practice-lens-region" className="mt-5">
            <PracticeLens state={state} onClose={onToggleLens} />
          </div>
        ) : null}
      </main>

      <StudioFooter />
    </div>
  );
}
