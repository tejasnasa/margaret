"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import type { AgentState } from "@livekit/components-react";
import {
  ArrowRight,
  Pause,
  Play,
  RotateCcw,
  SkipForward,
  Volume2,
} from "lucide-react";
import { AgentAudioVisualizerAura } from "@/components/agent-audio-visualizer-aura";
import { AgentAudioVisualizerBar } from "@/components/agent-audio-visualizer-bar";
import { MargaretPortrait, type PortraitState } from "@/components/margaret-portrait";
import { PracticeLens } from "@/components/practice-lens";
import { StudioFooter } from "@/components/studio-footer";
import { StudioHeader } from "@/components/studio-header";
import { fetchDemo } from "@/lib/api";
import { DEMO_FALLBACK, demoAudioPath, findDemoScenario } from "@/lib/demo-data";
import {
  estimateNarrationMs,
  labelApproach,
  speakerLabel,
} from "@/lib/format";
import { liveStateFromConversationState } from "@/lib/live-state";
import type {
  DemoPayload,
  DemoScenario,
  FeedbackReport,
  Speaker,
} from "@/lib/types";
import { cn } from "@/lib/utils";

interface GuidedDemoProps {
  onComplete: (result: {
    feedback: FeedbackReport;
    scenarioLabel: string;
    scenarioId: string;
  }) => void;
  onExit: () => void;
}

function speakerBadgeClass(speaker: Speaker): string {
  if (speaker === "student") return "bg-forest/10 text-forest-deep";
  if (speaker === "coach") return "bg-terracotta/15 text-terracotta-deep";
  return "bg-rose-wash text-forest-deep";
}

function speakerMonogram(speaker: Speaker): string {
  if (speaker === "student") return "S";
  if (speaker === "coach") return "C";
  return "M";
}

function portraitStateForDemo(speaker: Speaker, isPlaying: boolean): PortraitState {
  if (speaker === "coach") return "coach";
  if (isPlaying) return speaker === "student" ? "listening" : "speaking";
  return speaker === "student" ? "listening" : "idle";
}

function visualStateForDemo(speaker: Speaker, isPlaying: boolean): AgentState {
  if (!isPlaying) return "idle";
  return speaker === "student" ? "listening" : "speaking";
}

export function GuidedDemo({ onComplete, onExit }: GuidedDemoProps) {
  const [demo, setDemo] = useState<DemoPayload>(DEMO_FALLBACK);
  const [scenarioId, setScenarioId] = useState(DEMO_FALLBACK.default_scenario_id);
  const [revealedCount, setRevealedCount] = useState(1);
  const [isPlaying, setIsPlaying] = useState(false);
  const [playbackEnded, setPlaybackEnded] = useState(false);
  const [hasStartedPlayback, setHasStartedPlayback] = useState(false);

  const audioRef = useRef<HTMLAudioElement>(null);
  const fallbackTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const completedRef = useRef(false);

  const scenario = findDemoScenario(demo, scenarioId);
  const turns = scenario.turns;
  const safeCount = Math.min(Math.max(revealedCount, 1), turns.length);
  const currentIndex = safeCount - 1;
  const currentTurn = turns[currentIndex] ?? turns[0]!;
  const visibleTurns = turns.slice(0, safeCount);
  const atEnd = safeCount >= turns.length;
  const audioSrc = demoAudioPath(scenario.id, currentIndex);

  const scenarioRef = useRef<DemoScenario>(scenario);
  scenarioRef.current = scenario;
  const revealedRef = useRef(safeCount);
  revealedRef.current = safeCount;
  const isPlayingRef = useRef(isPlaying);
  isPlayingRef.current = isPlaying;

  useEffect(() => {
    const controller = new AbortController();
    let active = true;

    fetchDemo(controller.signal)
      .then((payload) => {
        if (!active) return;
        if (payload && Array.isArray(payload.scenarios) && payload.scenarios.length > 0) {
          setDemo(payload);
          setScenarioId((current) =>
            payload.scenarios.some((entry) => entry.id === current)
              ? current
              : payload.default_scenario_id,
          );
        }
      })
      .catch(() => {
        // The bundled demo payload is always ready offline.
      });

    return () => {
      active = false;
      controller.abort();
    };
  }, []);

  const clearFallbackTimer = useCallback(() => {
    if (fallbackTimerRef.current !== null) {
      clearTimeout(fallbackTimerRef.current);
      fallbackTimerRef.current = null;
    }
  }, []);

  const advanceFromPlayback = useCallback(() => {
    clearFallbackTimer();
    const current = revealedRef.current;
    const total = scenarioRef.current.turns.length;
    if (current < total) {
      setRevealedCount(current + 1);
      return;
    }
    setIsPlaying(false);
    setPlaybackEnded(true);
  }, [clearFallbackTimer]);

  const scheduleFallback = useCallback(() => {
    if (fallbackTimerRef.current !== null) return;
    const current = revealedRef.current;
    const turn = scenarioRef.current.turns[current - 1];
    if (!turn) return;
    fallbackTimerRef.current = setTimeout(() => {
      fallbackTimerRef.current = null;
      if (isPlayingRef.current) advanceFromPlayback();
    }, estimateNarrationMs(turn.text));
  }, [advanceFromPlayback]);

  useEffect(() => {
    clearFallbackTimer();
    const audio = audioRef.current;

    if (!isPlaying) {
      audio?.pause();
      return;
    }

    if (!audio) {
      scheduleFallback();
      return;
    }

    if (audio.ended) audio.currentTime = 0;

    try {
      const played = audio.play();
      if (played && typeof played.catch === "function") {
        played.catch(() => {
          if (isPlayingRef.current) scheduleFallback();
        });
      }
    } catch {
      scheduleFallback();
    }

    return () => {
      audio.pause();
      clearFallbackTimer();
    };
  }, [isPlaying, safeCount, scenario.id, clearFallbackTimer, scheduleFallback]);

  useEffect(() => {
    return () => clearFallbackTimer();
  }, [clearFallbackTimer]);

  function handleScenarioChange(nextId: string) {
    if (nextId === scenarioId) return;
    setIsPlaying(false);
    setPlaybackEnded(false);
    setHasStartedPlayback(false);
    clearFallbackTimer();
    setRevealedCount(1);
    setScenarioId(nextId);
  }

  function handlePlayPause() {
    if (isPlaying) {
      setIsPlaying(false);
      return;
    }
    if (playbackEnded) {
      handleReplay();
      return;
    }
    setHasStartedPlayback(true);
    setIsPlaying(true);
  }

  function handleNextTurn() {
    if (atEnd) return;
    setIsPlaying(false);
    setPlaybackEnded(false);
    setRevealedCount((count) => Math.min(count + 1, turns.length));
  }

  function handleReplay() {
    setIsPlaying(false);
    setPlaybackEnded(false);
    setHasStartedPlayback(true);
    setRevealedCount(1);
    setIsPlaying(true);
  }

  function handleComplete() {
    if (completedRef.current) return;
    completedRef.current = true;
    onComplete({
      feedback: scenario.debrief,
      scenarioLabel: scenario.label,
      scenarioId: scenario.id,
    });
  }

  const lensState = useMemo(
    () => liveStateFromConversationState(currentTurn.state, `demo-${scenario.id}`),
    [currentTurn.state, scenario.id],
  );

  const portraitState = portraitStateForDemo(currentTurn.speaker, isPlaying);
  const visualState = visualStateForDemo(currentTurn.speaker, isPlaying);
  const progressPercent = Math.round((safeCount / turns.length) * 100);

  let statusText: string;
  if (playbackEnded) {
    statusText = "Replay complete. View your debrief when you're ready.";
  } else if (isPlaying) {
    statusText =
      currentTurn.speaker === "margaret"
        ? "Margaret is speaking…"
        : currentTurn.speaker === "coach"
          ? "The practice coach is speaking…"
          : "Sam is speaking…";
  } else if (atEnd) {
    statusText = "The conversation has reached its final turn.";
  } else if (revealedCount > 1) {
    statusText = "Paused. Resume the replay, or step to the next turn.";
  } else {
    statusText = "Ready to replay. Play the conversation, or step through turn by turn.";
  }

  const playLabel = isPlaying
    ? "Pause"
    : hasStartedPlayback
      ? "Resume replay"
      : revealedCount > 1
        ? "Play from here"
        : "Play replay";

  return (
    <div className="relative min-h-dvh">
      <StudioHeader
        context="Guided demo · Offline ready"
        onExit={onExit}
        exitLabel="Exit demo"
      />

      <main
        id="main-content"
        className="mx-auto w-full max-w-[88rem] px-4 pb-4 pt-3 sm:px-7 lg:px-10"
      >
        <div className="flex flex-wrap items-start justify-between gap-5">
          <div className="max-w-3xl">
            <p
              className="inline-flex items-center gap-2 rounded-full border border-terracotta/30 bg-terracotta/10 px-3 py-1.5 text-xs font-bold uppercase tracking-[0.15em] text-terracotta-deep"
              data-testid="demo-badge"
            >
              <Play aria-hidden="true" className="h-3.5 w-3.5 fill-current" />
              Guided demo · Not a live AI session
            </p>
            <h1 className="mt-4 font-display text-[2.35rem] leading-[1.02] tracking-[-0.025em] text-forest-deep sm:text-5xl">
              Watch how the conversation changes with{" "}
              <em className="font-normal italic text-terracotta">how you approach her.</em>
            </h1>
            <p className="mt-4 max-w-2xl text-sm leading-relaxed text-ink/70 sm:text-base">
              {demo.disclaimer}
            </p>
          </div>
          <div className="paper-panel-soft w-full max-w-sm p-4 text-sm leading-relaxed text-ink/68 lg:w-auto">
            <p className="eyebrow text-ink/45">In this replay</p>
            <p className="mt-2">
              Every turn uses bundled synthetic audio and a scripted transcript. The practice lens
              updates to show what Margaret is showing you.
            </p>
          </div>
        </div>

        <div
          role="group"
          aria-label="Choose a guided scenario"
          className="mt-6 flex flex-wrap gap-2"
        >
          {demo.scenarios.map((entry) => {
            const active = entry.id === scenario.id;
            return (
              <button
                key={entry.id}
                type="button"
                aria-pressed={active}
                onClick={() => handleScenarioChange(entry.id)}
                className={cn(
                  "rounded-full border px-3.5 py-2 text-xs font-semibold transition-colors sm:text-sm",
                  active
                    ? "border-forest bg-forest text-paper-light shadow-[0_12px_24px_-18px_rgba(23,51,38,0.8)]"
                    : "border-forest/15 bg-paper-light/60 text-ink/70 hover:border-forest/35 hover:bg-forest/[0.06]",
                )}
              >
                {entry.label}
              </button>
            );
          })}
        </div>

        <div className="paper-panel mt-4 flex flex-wrap items-center justify-between gap-3 px-4 py-3.5 sm:px-5">
          <div>
            <p className="eyebrow text-terracotta">Now watching</p>
            <h2 className="mt-1 font-display text-2xl leading-tight text-forest-deep">
              {scenario.label}
            </h2>
            <p className="mt-1 max-w-2xl text-sm leading-relaxed text-ink/65">
              {scenario.summary}
            </p>
          </div>
          <span className="tag-chip shrink-0" data-tone="forest">
            <Volume2 aria-hidden="true" className="h-3.5 w-3.5" />
            Synthetic voices · Bundled audio
          </span>
        </div>

        <div className="mt-5 grid gap-5 lg:grid-cols-[minmax(0,0.82fr)_minmax(0,1.18fr)]">
          <div className="grid content-start gap-5">
            <section
              aria-label="Replay portrait and controls"
              className="paper-panel relative overflow-hidden p-5 sm:p-6"
            >
              <div className={cn("relative mx-auto w-full max-w-[290px]", `portrait--${portraitState}`)}>
                <div className="pointer-events-none relative z-10 overflow-hidden rounded-[2rem] border border-forest/12 bg-paper shadow-[0_26px_50px_-32px_rgba(23,51,38,0.55)]">
                  <MargaretPortrait
                    state={portraitState}
                    className="aspect-[7/8] w-full"
                    title={
                      currentTurn.speaker === "coach"
                        ? "Illustrated Margaret, with the practice coach speaking."
                        : `Illustrated Margaret, ${isPlaying ? "speaking" : "resting"}.`
                    }
                  />
                </div>
                <div className="portrait-glow" aria-hidden="true" />
                <AgentAudioVisualizerAura
                  state={visualState}
                  volume={isPlaying ? 0.65 : 0.08}
                  color="var(--terracotta)"
                  themeMode="light"
                  size="xl"
                  aria-hidden="true"
                  className="pointer-events-none absolute -inset-8 h-[calc(100%+4rem)] w-[calc(100%+4rem)] opacity-75"
                />
              </div>

              <div className="mt-3 flex justify-center">
                <AgentAudioVisualizerBar
                  size="sm"
                  state={visualState}
                  color="var(--terracotta)"
                  barCount={7}
                  className="visualizer-bar-editorial !h-[42px]"
                  aria-hidden="true"
                />
              </div>

              <div className="mt-2 text-center" role="status" aria-live="polite">
                <p className="font-display text-2xl leading-tight text-forest-deep">
                  {playbackEnded
                    ? "End of replay"
                    : currentTurn.speaker === "margaret"
                      ? "Margaret"
                      : currentTurn.speaker === "coach"
                        ? "Practice coach"
                        : "Sam (student)"}
                </p>
                <p className="mx-auto mt-1 max-w-sm text-sm leading-relaxed text-ink/65">
                  {statusText}
                </p>
              </div>

              <div className="paper-panel-soft mt-5 p-4">
                <div className="flex items-center justify-between gap-3 text-xs font-semibold uppercase tracking-[0.14em] text-ink/50">
                  <span>Replay progress</span>
                  <span aria-hidden="true">
                    Turn {safeCount} of {turns.length}
                  </span>
                </div>
                <div
                  className="meter-track mt-2.5"
                  role="progressbar"
                  aria-label="Replay progress"
                  aria-valuemin={1}
                  aria-valuemax={turns.length}
                  aria-valuenow={safeCount}
                  aria-valuetext={`Turn ${safeCount} of ${turns.length}`}
                >
                  <div className="meter-fill" style={{ width: `${progressPercent}%` }} />
                </div>

                <div className="mt-4 flex flex-col gap-2 sm:flex-row">
                  {atEnd ? (
                    <>
                      <button type="button" className="btn-primary flex-1" onClick={handleComplete}>
                        View debrief
                        <ArrowRight aria-hidden="true" className="h-4 w-4" />
                      </button>
                      <button
                        type="button"
                        className="btn-secondary flex-1"
                        onClick={isPlaying ? () => setIsPlaying(false) : handleReplay}
                      >
                        {isPlaying ? (
                          <>
                            <Pause aria-hidden="true" className="h-4 w-4" />
                            Pause
                          </>
                        ) : (
                          <>
                            <RotateCcw aria-hidden="true" className="h-4 w-4" />
                            Replay from start
                          </>
                        )}
                      </button>
                    </>
                  ) : (
                    <>
                      <button
                        type="button"
                        className="btn-primary flex-1"
                        onClick={handlePlayPause}
                      >
                        {isPlaying ? (
                          <Pause aria-hidden="true" className="h-4 w-4" />
                        ) : (
                          <Play aria-hidden="true" className="h-4 w-4 fill-current" />
                        )}
                        {playLabel}
                      </button>
                      <button
                        type="button"
                        className="btn-secondary flex-1"
                        onClick={handleNextTurn}
                      >
                        <SkipForward aria-hidden="true" className="h-4 w-4" />
                        Next turn
                      </button>
                    </>
                  )}
                </div>
                <p className="mt-3 text-center text-[0.7rem] leading-relaxed text-ink/50">
                  No microphone or API key needed. Voices are synthetic.
                </p>
              </div>

              <audio
                ref={audioRef}
                src={audioSrc}
                preload="auto"
                onEnded={advanceFromPlayback}
                onError={() => {
                  if (isPlayingRef.current) scheduleFallback();
                }}
                className="hidden"
                aria-hidden="true"
              />
            </section>
          </div>

          <div className="grid content-start gap-5">
            <section
              aria-label="Guided demo transcript"
              className="paper-panel p-4 sm:p-5"
            >
              <div className="flex flex-wrap items-center justify-between gap-3 px-1 pb-3">
                <div>
                  <p className="eyebrow text-ink/50">Replay transcript</p>
                  <h2 className="mt-1 font-display text-2xl leading-tight text-forest-deep">
                    The conversation, turn by turn
                  </h2>
                </div>
                <div className="flex flex-wrap items-center gap-3 text-xs font-medium text-ink/55">
                  <span className="inline-flex items-center gap-1.5">
                    <span aria-hidden="true" className="h-2 w-2 rounded-full bg-rose-wash ring-1 ring-forest/20" />
                    Margaret
                  </span>
                  <span className="inline-flex items-center gap-1.5">
                    <span aria-hidden="true" className="h-2 w-2 rounded-full bg-forest" />
                    Sam
                  </span>
                  <span className="inline-flex items-center gap-1.5">
                    <span aria-hidden="true" className="h-2 w-2 rounded-full bg-terracotta" />
                    Coach
                  </span>
                </div>
              </div>

              <div
                className="demo-scroll max-h-[520px] overflow-y-auto pr-1"
                role="region"
                aria-label="Scrollable transcript turns"
                tabIndex={0}
              >
                <ol
                  className="flex flex-col gap-3"
                  aria-label="Visible transcript turns"
                  aria-live="polite"
                >
                  {visibleTurns.map((turn, index) => (
                    <li
                      key={turn.id}
                      className={cn(
                        "flex gap-3 rounded-2xl border p-3.5 sm:p-4",
                        turn.speaker === "student"
                          ? "border-forest/12 bg-forest/[0.045]"
                          : turn.speaker === "coach"
                            ? "border-terracotta/25 bg-terracotta/[0.08]"
                            : "border-forest/12 bg-paper-light/78",
                        index === safeCount - 1 && "animate-fade-up",
                      )}
                    >
                      <span
                        aria-hidden="true"
                        className={cn(
                          "flex h-8 w-8 shrink-0 items-center justify-center rounded-full font-display text-base italic",
                          speakerBadgeClass(turn.speaker),
                        )}
                      >
                        {speakerMonogram(turn.speaker)}
                      </span>
                      <div className="min-w-0 flex-1">
                        <div className="flex flex-wrap items-center gap-2">
                          <p className="text-[0.68rem] font-bold uppercase tracking-[0.15em] text-forest/80">
                            {speakerLabel(turn.speaker)}
                          </p>
                          {turn.speaker === "student" && turn.approach ? (
                            <span
                              className="tag-chip !px-2 !py-0.5 !text-[0.65rem]"
                              data-tone={
                                turn.approach === "respectful" || turn.approach === "neutral"
                                  ? "forest"
                                  : "terracotta"
                              }
                            >
                              {labelApproach(turn.approach)}
                            </span>
                          ) : null}
                          {index === safeCount - 1 ? (
                            <span className="text-[0.62rem] font-semibold uppercase tracking-[0.14em] text-terracotta">
                              Current turn
                            </span>
                          ) : null}
                        </div>
                        <p
                          className={cn(
                            "mt-1.5 text-[0.93rem] leading-relaxed",
                            turn.speaker === "student"
                              ? "text-ink/85"
                              : "font-display text-[1.08rem] leading-[1.55] text-forest-deep",
                          )}
                        >
                          {turn.text}
                        </p>
                      </div>
                    </li>
                  ))}
                </ol>
              </div>
            </section>

            <PracticeLens state={lensState} />
          </div>
        </div>
      </main>

      <StudioFooter />
    </div>
  );
}
