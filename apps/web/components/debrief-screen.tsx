"use client";

import { useEffect, useState } from "react";
import {
  ArrowRight,
  HeartHandshake,
  Loader2,
  MessageCircle,
  RotateCcw,
  ShieldCheck,
  Sparkles,
  UserRound,
} from "lucide-react";
import { StudioFooter } from "@/components/studio-footer";
import { StudioHeader } from "@/components/studio-header";
import {
  EMERGENCY_NOTE,
  TRAINER_CONTACT,
  TRAINER_NAME,
} from "@/lib/constants";
import { finishSession, getFeedback } from "@/lib/api";
import {
  selectNextTip,
  speakerLabel,
  type DimensionKey,
} from "@/lib/format";
import type { DebriefSource, FeedbackReport } from "@/lib/types";
import { cn } from "@/lib/utils";

interface DebriefScreenProps {
  feedback: FeedbackReport;
  source: DebriefSource;
  scenarioLabel?: string;
  manualSupport?: boolean;
  onPracticeAgain: () => void;
}

interface DebriefGateProps {
  feedback: FeedbackReport | null;
  source: DebriefSource;
  sessionId?: string;
  pendingReason?: string;
  scenarioLabel?: string;
  manualSupport?: boolean;
  onPracticeAgain: () => void;
}

const DIMENSIONS: Array<{
  key: DimensionKey;
  label: string;
  number: string;
  Icon: typeof MessageCircle;
}> = [
  { key: "communication", label: "Communication", number: "01", Icon: MessageCircle },
  { key: "consent", label: "Consent", number: "02", Icon: ShieldCheck },
  { key: "dignity", label: "Dignity", number: "03", Icon: HeartHandshake },
];

function SupportBanner({
  feedback,
  manualSupport,
}: {
  feedback: FeedbackReport;
  manualSupport?: boolean;
}) {
  const note =
    feedback.trainer_note ??
    (manualSupport
      ? `You asked to pause the practice. That was a good choice. Contact ${TRAINER_NAME} (${TRAINER_CONTACT}) and tell them how you're feeling. You don't have to finish today.`
      : `Please contact ${TRAINER_NAME} (${TRAINER_CONTACT}) and tell them how you're feeling. You don't have to continue alone.`);

  return (
    <section
      role="region"
      aria-labelledby="support-banner-heading"
      className="mb-5 overflow-hidden rounded-[1.65rem] border border-terracotta/35 bg-terracotta/[0.09] p-5 shadow-[0_26px_60px_-46px_rgba(140,68,41,0.5)] sm:p-7"
      data-testid="debrief-support-banner"
    >
      <div className="flex flex-col gap-4 sm:flex-row sm:items-start">
        <span className="flex h-12 w-12 shrink-0 items-center justify-center rounded-full border border-terracotta/30 bg-paper-light/70 text-terracotta-deep">
          <HeartHandshake aria-hidden="true" className="h-6 w-6" />
        </span>
        <div className="min-w-0">
          <p className="eyebrow text-terracotta-deep">Support comes first</p>
          <h2
            id="support-banner-heading"
            className="mt-1 font-display text-3xl leading-tight text-forest-deep"
          >
            Your wellbeing comes first.
          </h2>
          <p className="mt-2.5 max-w-3xl text-[0.95rem] leading-relaxed text-ink/80">{note}</p>
          <div className="mt-3 flex flex-col gap-1.5 text-sm leading-relaxed text-ink/72">
            <p>
              <span className="font-semibold text-forest-deep">Talk to {TRAINER_NAME}:</span>{" "}
              {TRAINER_CONTACT}
            </p>
            {!/emergency services|crisis line/i.test(note) ? (
              <p className="text-xs text-ink/62">{EMERGENCY_NOTE}</p>
            ) : null}
          </div>
        </div>
      </div>
    </section>
  );
}

export function DebriefScreen({
  feedback,
  source,
  scenarioLabel,
  manualSupport,
  onPracticeAgain,
}: DebriefScreenProps) {
  const showSupport = feedback.support_required || Boolean(manualSupport);
  const nextTip = selectNextTip(feedback);
  const contextLabel = source === "demo" ? "Guided demo debrief" : "Live practice debrief";

  return (
    <div className="relative min-h-dvh" data-testid="debrief-screen">
      <StudioHeader
        context={contextLabel}
        onExit={onPracticeAgain}
        exitLabel="Start over"
      />

      <main
        id="main-content"
        className="mx-auto w-full max-w-[88rem] px-4 pb-4 pt-3 sm:px-7 lg:px-10"
      >
        {showSupport ? <SupportBanner feedback={feedback} manualSupport={manualSupport} /> : null}

        <div className="grid items-stretch gap-5 lg:grid-cols-[minmax(0,1.2fr)_minmax(0,0.8fr)]">
          <section className="paper-panel relative overflow-hidden p-6 sm:p-8 lg:p-10">
            <div
              aria-hidden="true"
              className="pointer-events-none absolute -right-14 -top-16 h-56 w-56 rounded-full border border-terracotta/15"
            />
            <div
              aria-hidden="true"
              className="pointer-events-none absolute -right-4 -top-8 h-36 w-36 rounded-full border border-terracotta/15"
            />
            <p className="eyebrow text-terracotta">{contextLabel}</p>
            <p className="mt-2 flex flex-wrap items-center gap-2 text-xs font-medium text-ink/50">
              {scenarioLabel ? <span>{scenarioLabel}</span> : null}
              {scenarioLabel ? <span aria-hidden="true">·</span> : null}
              <span>Fictional practice · Not a clinical assessment</span>
            </p>
            <h1 className="mt-5 max-w-3xl font-display text-[2.5rem] leading-[1.02] tracking-[-0.025em] text-forest-deep sm:text-5xl">
              {feedback.headline}
            </h1>
            <p className="mt-5 max-w-3xl text-base leading-relaxed text-ink/74 sm:text-[1.05rem]">
              {feedback.summary}
            </p>
          </section>

          <aside className="relative flex flex-col justify-between overflow-hidden rounded-[1.65rem] bg-forest p-6 text-paper-light shadow-[0_30px_60px_-38px_rgba(23,51,38,0.85)] sm:p-7">
            <div
              aria-hidden="true"
              className="pointer-events-none absolute -right-12 -top-12 h-44 w-44 rounded-full bg-terracotta/35 blur-2xl"
            />
            <div className="relative">
              <p className="eyebrow text-[#e8c9a8]">Take this forward</p>
              <h2 className="mt-3 font-display text-3xl leading-tight text-paper-light">
                Next-time tip
              </h2>
              <p className="mt-1.5 text-xs font-semibold uppercase tracking-[0.16em] text-paper-light/80">
                {nextTip.label}
              </p>
              <p className="mt-4 text-[0.98rem] leading-relaxed text-paper-light/88">
                {nextTip.tip}
              </p>
            </div>
            <div className="relative mt-7 border-t border-paper-light/15 pt-4">
              <p className="flex items-start gap-2.5 text-xs leading-relaxed text-paper-light/70">
                <Sparkles aria-hidden="true" className="mt-0.5 h-4 w-4 shrink-0 text-[#e8c9a8]" />
                One small change is enough. A respectful pause is a good outcome, even when the
                shower doesn&apos;t happen today.
              </p>
            </div>
          </aside>
        </div>

        <section aria-labelledby="dimensions-heading" className="mt-9">
          <div className="mb-4 flex flex-wrap items-end justify-between gap-3">
            <div>
              <p className="eyebrow text-terracotta">Three lenses</p>
              <h2
                id="dimensions-heading"
                className="mt-1 font-display text-3xl leading-tight text-forest-deep sm:text-4xl"
              >
                How the conversation felt
              </h2>
            </div>
            <p className="max-w-md text-xs leading-relaxed text-ink/50">
              Scores are coaching prompts, not a grade. Each card names what went well and one thing
              to try next time.
            </p>
          </div>

          <div className="grid gap-5 md:grid-cols-3">
            {DIMENSIONS.map(({ key, label, number, Icon }) => {
              const dimension = feedback[key];
              return (
                <article
                  key={key}
                  className="paper-panel flex flex-col p-5 sm:p-6"
                  aria-labelledby={`dimension-${key}`}
                >
                  <div className="flex items-start justify-between gap-3">
                    <span className="flex h-10 w-10 items-center justify-center rounded-full border border-forest/20 bg-forest/[0.06] text-forest">
                      <Icon aria-hidden="true" className="h-5 w-5" />
                    </span>
                    <div className="text-right">
                      <p className="font-mono text-[0.65rem] font-semibold uppercase tracking-[0.16em] text-ink/35">
                        Lens {number}
                      </p>
                      <p className="mt-0.5 font-display text-xl leading-none text-forest-deep">
                        {dimension.score}
                        <span className="text-sm text-ink/45"> / 5</span>
                      </p>
                    </div>
                  </div>

                  <h3
                    id={`dimension-${key}`}
                    className="mt-4 font-display text-2xl leading-tight text-forest-deep"
                  >
                    {label}
                  </h3>
                  <div
                    className="mt-2.5 flex items-center gap-1.5"
                    role="img"
                    aria-label={`${label} score: ${dimension.score} out of 5`}
                  >
                    {[1, 2, 3, 4, 5].map((dot) => (
                      <span
                        key={dot}
                        className="score-dot"
                        data-filled={dot <= dimension.score ? "true" : "false"}
                      />
                    ))}
                  </div>

                  <p className="mt-4 flex-1 text-sm leading-relaxed text-ink/75">
                    {dimension.observation}
                  </p>

                  <div className="mt-5 border-t border-forest/10 pt-3.5">
                    <p className="eyebrow text-[0.6rem] text-ink/42">Try next time</p>
                    <p className="mt-1.5 text-sm leading-relaxed text-forest-deep">
                      {dimension.tip}
                    </p>
                  </div>
                </article>
              );
            })}
          </div>
        </section>

        <section aria-labelledby="moments-heading" className="mt-9">
          <div className="mb-4">
            <p className="eyebrow text-terracotta">Moments that mattered</p>
            <h2
              id="moments-heading"
              className="mt-1 font-display text-3xl leading-tight text-forest-deep sm:text-4xl"
            >
              Words that changed the room
            </h2>
          </div>

          {feedback.moments.length > 0 ? (
            <ol className="grid gap-4 lg:grid-cols-3">
              {feedback.moments.map((moment, index) => (
                <li key={`${moment.quote}-${index}`} className="paper-panel p-5 sm:p-6">
                  <blockquote className="font-display text-[1.35rem] leading-[1.35] text-forest-deep">
                    &ldquo;{moment.quote}&rdquo;
                  </blockquote>
                  <div className="mt-4 flex flex-wrap items-center gap-2">
                    <span className="tag-chip" data-tone="forest">
                      {speakerLabel(moment.speaker)}
                    </span>
                  </div>
                  <p className="mt-2.5 flex items-start gap-2 text-sm leading-relaxed text-ink/68">
                    <ArrowRight
                      aria-hidden="true"
                      className="mt-0.5 h-4 w-4 shrink-0 text-terracotta"
                    />
                    {moment.why}
                  </p>
                </li>
              ))}
            </ol>
          ) : (
            <div className="paper-panel p-5 text-sm leading-relaxed text-ink/65 sm:p-6">
              No specific quotes surfaced this time. Your conversation is still a useful starting
              point — notice what you would like to try differently in the next practice.
            </div>
          )}
        </section>

        <section className="mt-9 flex flex-col gap-5 rounded-[1.65rem] border border-forest/12 bg-paper-light/65 p-5 sm:flex-row sm:items-center sm:justify-between sm:p-6">
          <div className="max-w-xl">
            <p className="eyebrow text-ink/45">
              {source === "demo" ? "From the guided demo" : "From your live practice"}
            </p>
            <p className="mt-2 text-sm leading-relaxed text-ink/68">
              {source === "demo"
                ? "This replay used a scripted conversation. When you're ready, try the live practice or replay another scenario and notice how the lens shifts."
                : "This feedback comes from the conversation you just had. A dignified conversation can end without agreement — practising again is how the pacing becomes natural."}
            </p>
          </div>
          <button type="button" className="btn-primary shrink-0" onClick={onPracticeAgain}>
            <RotateCcw aria-hidden="true" className="h-4 w-4" />
            Practise again
          </button>
        </section>
      </main>

      <StudioFooter />
    </div>
  );
}

function PendingDebrief({
  sessionId,
  pendingReason,
  manualSupport,
  onPracticeAgain,
}: {
  sessionId: string;
  pendingReason?: string;
  manualSupport?: boolean;
  onPracticeAgain: () => void;
}) {
  const [feedback, setFeedback] = useState<FeedbackReport | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [attemptKey, setAttemptKey] = useState(0);

  useEffect(() => {
    let cancelled = false;
    let timer: ReturnType<typeof setTimeout> | undefined;
    let controller: AbortController | null = null;

    setLoading(true);
    setError(null);

    const run = async (remaining: number) => {
      if (cancelled) return;
      controller = new AbortController();
      try {
        const result = await finishSession(
          sessionId,
          pendingReason ?? "student_ended",
          controller.signal,
        );
        if (!cancelled) {
          setFeedback(result.feedback);
          setLoading(false);
        }
        return;
      } catch (finishError) {
        if (cancelled || (finishError instanceof DOMException && finishError.name === "AbortError")) {
          return;
        }

        try {
          const existing = await getFeedback(sessionId, controller.signal);
          if (!cancelled) {
            setFeedback(existing.feedback);
            setLoading(false);
          }
          return;
        } catch (pollError) {
          if (cancelled || (pollError instanceof DOMException && pollError.name === "AbortError")) {
            return;
          }
          if (remaining > 1) {
            timer = setTimeout(() => void run(remaining - 1), 1400);
          } else {
            setLoading(false);
            setError(
              "We couldn't prepare your debrief yet. Your conversation is saved — try again in a moment, or return to the welcome page.",
            );
          }
        }
      }
    };

    void run(5);

    return () => {
      cancelled = true;
      if (timer) clearTimeout(timer);
      controller?.abort();
    };
  }, [sessionId, pendingReason, attemptKey]);

  if (feedback) {
    return (
      <DebriefScreen
        feedback={feedback}
        source="live"
        manualSupport={manualSupport}
        onPracticeAgain={onPracticeAgain}
      />
    );
  }

  return (
    <div className="relative min-h-dvh" data-testid="debrief-pending">
      <StudioHeader context="Live practice · Preparing debrief" />
      <main
        id="main-content"
        className="mx-auto flex w-full max-w-[88rem] flex-col items-center px-4 pb-4 pt-10 sm:px-7 lg:px-10"
      >
        <section
          className="paper-panel w-full max-w-2xl p-6 text-center sm:p-9"
          aria-labelledby="debrief-pending-heading"
          aria-busy={loading}
        >
          {loading ? (
            <>
              <span className="mx-auto flex h-14 w-14 items-center justify-center rounded-full border border-forest/20 bg-forest/[0.06] text-forest">
                <Loader2 aria-hidden="true" className="h-6 w-6 animate-spin" />
              </span>
              <p className="eyebrow mt-5 text-terracotta">One moment</p>
              <h1
                id="debrief-pending-heading"
                className="mt-2 font-display text-3xl leading-tight text-forest-deep sm:text-4xl"
              >
                Preparing your debrief…
              </h1>
              <p className="mx-auto mt-3 max-w-lg text-sm leading-relaxed text-ink/68" role="status">
                We&apos;re gathering the conversation and writing short feedback on communication,
                consent and dignity. This usually takes a few seconds.
              </p>
            </>
          ) : (
            <>
              <span className="mx-auto flex h-14 w-14 items-center justify-center rounded-full border border-terracotta/30 bg-terracotta/10 text-terracotta-deep">
                <UserRound aria-hidden="true" className="h-6 w-6" />
              </span>
              <p className="eyebrow mt-5 text-terracotta">Your conversation is saved</p>
              <h1
                id="debrief-pending-heading"
                className="mt-2 font-display text-3xl leading-tight text-forest-deep sm:text-4xl"
              >
                We couldn&apos;t prepare your debrief yet.
              </h1>
              <p className="mx-auto mt-3 max-w-lg text-sm leading-relaxed text-ink/68" role="alert">
                {error}
              </p>
              <div className="mt-6 flex flex-col justify-center gap-3 sm:flex-row">
                <button
                  type="button"
                  className="btn-primary"
                  onClick={() => setAttemptKey((key) => key + 1)}
                >
                  <RotateCcw aria-hidden="true" className="h-4 w-4" />
                  Try again
                </button>
                <button type="button" className="btn-secondary" onClick={onPracticeAgain}>
                  Back to welcome
                </button>
              </div>
            </>
          )}
          <div className="mt-6 border-t border-forest/10 pt-4 text-xs leading-relaxed text-ink/55">
            Need to talk now? Contact {TRAINER_NAME} ({TRAINER_CONTACT}). {EMERGENCY_NOTE}
          </div>
        </section>
      </main>
      <StudioFooter />
    </div>
  );
}

export function DebriefGate({
  feedback,
  source,
  sessionId,
  pendingReason,
  scenarioLabel,
  manualSupport,
  onPracticeAgain,
}: DebriefGateProps) {
  if (feedback) {
    return (
      <DebriefScreen
        feedback={feedback}
        source={source}
        scenarioLabel={scenarioLabel}
        manualSupport={manualSupport}
        onPracticeAgain={onPracticeAgain}
      />
    );
  }

  if (sessionId) {
    return (
      <PendingDebrief
        sessionId={sessionId}
        pendingReason={pendingReason}
        manualSupport={manualSupport}
        onPracticeAgain={onPracticeAgain}
      />
    );
  }

  return (
    <div className={cn("min-h-dvh")}>
      <StudioHeader context="Debrief unavailable" onExit={onPracticeAgain} exitLabel="Start over" />
      <main className="mx-auto flex w-full max-w-[88rem] justify-center px-4 py-12 sm:px-7 lg:px-10">
        <section className="paper-panel w-full max-w-xl p-6 text-center sm:p-9">
          <p className="eyebrow text-terracotta">Debrief</p>
          <h1 className="mt-2 font-display text-3xl text-forest-deep">
            This debrief isn&apos;t ready yet.
          </h1>
          <p className="mt-3 text-sm leading-relaxed text-ink/68">
            Return to the welcome page to begin another practice or watch the guided demo.
          </p>
          <button type="button" className="btn-primary mt-6" onClick={onPracticeAgain}>
            Back to welcome
          </button>
        </section>
      </main>
      <StudioFooter />
    </div>
  );
}
