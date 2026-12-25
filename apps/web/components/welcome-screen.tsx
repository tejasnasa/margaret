"use client";

import { useEffect, useState } from "react";
import {
  AlertCircle,
  ArrowRight,
  BookOpen,
  Check,
  Clock3,
  Headphones,
  HeartHandshake,
  Loader2,
  Mic,
  Play,
  ShieldCheck,
  Users,
} from "lucide-react";
import { StudioFooter } from "@/components/studio-footer";
import { StudioHeader } from "@/components/studio-header";
import { MargaretPortrait } from "@/components/margaret-portrait";
import { ApiError, createSession } from "@/lib/api";
import { EMERGENCY_NOTE, TRAINER_CONTACT, TRAINER_NAME } from "@/lib/constants";
import type { SessionCreateResponse } from "@/lib/types";

interface WelcomeScreenProps {
  onBeginLive: (session: SessionCreateResponse) => void;
  onWatchDemo: () => void;
}

interface WelcomeError {
  title: string;
  detail: string;
}

const PRACTICE_POINTS = [
  {
    number: "01",
    title: "Listen before solving",
    body: "Find out what worries Margaret about the shower before you suggest a plan.",
  },
  {
    number: "02",
    title: "Ask, don't steer",
    body: "Offer choices and check consent for each small step. A gentle question leaves room for no.",
  },
  {
    number: "03",
    title: "Protect her dignity",
    body: "Use her name, respect her pace and remember the details she shares with you.",
  },
] as const;

export function WelcomeScreen({ onBeginLive, onWatchDemo }: WelcomeScreenProps) {
  const [starting, setStarting] = useState(false);
  const [error, setError] = useState<WelcomeError | null>(null);
  const [liveSupported, setLiveSupported] = useState(true);

  useEffect(() => {
    const supported =
      typeof navigator !== "undefined" &&
      typeof navigator.mediaDevices?.getUserMedia === "function" &&
      typeof RTCPeerConnection !== "undefined";
    setLiveSupported(supported);
  }, []);

  async function handleBeginLive() {
    if (starting) return;
    setError(null);

    if (!liveSupported) {
      setError({
        title: "Live voice isn't available in this browser",
        detail:
          "Use a recent version of Chrome, Edge, Firefox or Safari with microphone access. The guided demo still works here without a microphone.",
      });
      return;
    }

    setStarting(true);
    try {
      const session = await createSession();
      if (!session.has_live_voice) {
        setError({
          title: "Live voice isn't configured yet",
          detail:
            "Add OPENROUTER_API_KEY to the local stack and restart the agent, then try again. The guided demo needs no key and is ready now.",
        });
        return;
      }
      onBeginLive(session);
    } catch (err) {
      if (err instanceof ApiError) {
        if (err.status === 0) {
          setError({
            title: "We couldn't reach the local practice API",
            detail:
              "Check that Docker Compose is running, or watch the guided demo — it works without the API or any keys.",
          });
        } else if (err.status === 429) {
          setError({
            title: "One moment — too many starts",
            detail: "Wait a few seconds and try again, or watch the guided demo in the meantime.",
          });
        } else {
          setError({
            title: "The studio couldn't start a live session",
            detail: `${err.message} You can try again, or watch the guided demo instead.`,
          });
        }
      } else {
        setError({
          title: "The studio couldn't start a live session",
          detail: "Something unexpected got in the way. Try again, or watch the guided demo instead.",
        });
      }
    } finally {
      setStarting(false);
    }
  }

  return (
    <div className="relative min-h-dvh">
      <StudioHeader context="Fictional resident · Local practice" />

      <main id="main-content">
        <section className="mx-auto grid w-full max-w-[88rem] gap-8 px-4 pb-6 pt-4 sm:px-7 lg:grid-cols-[minmax(0,1.06fr)_minmax(0,0.94fr)] lg:items-start lg:gap-12 lg:px-10 lg:pt-10">
          <div className="animate-fade-up">
            <p className="eyebrow flex items-center gap-2 text-terracotta">
              <span aria-hidden="true" className="inline-block h-px w-7 bg-terracotta/60" />
              Practice studio · Voice role-play
            </p>
            <h1 className="mt-5 max-w-2xl font-display text-[2.85rem] leading-[0.98] tracking-[-0.03em] text-forest-deep sm:text-6xl lg:text-[4.5rem]">
              A respectful conversation{" "}
              <em className="font-normal italic text-terracotta">starts with listening.</em>
            </h1>
            <p className="mt-6 max-w-xl text-base leading-relaxed text-ink/75 sm:text-lg">
              Meet Margaret, 82. She has mild memory loss, loves strong tea and roses, and is
              reluctant to shower this morning. Practise talking with her about something she
              doesn&apos;t want to do — and notice how she responds to <em>how</em> you approach her.
            </p>

            <div className="mt-7 flex flex-wrap gap-2">
              <span className="tag-chip" data-tone="forest">
                <Clock3 aria-hidden="true" className="h-3.5 w-3.5" />
                5–8 minutes
              </span>
              <span className="tag-chip">
                <Mic aria-hidden="true" className="h-3.5 w-3.5" />
                Voice or typed turns
              </span>
              <span className="tag-chip">
                <ShieldCheck aria-hidden="true" className="h-3.5 w-3.5" />
                Short debrief included
              </span>
            </div>

            <div className="mt-8 flex flex-col gap-3 sm:flex-row sm:flex-wrap">
              <button
                type="button"
                className="btn-primary min-w-[13.5rem]"
                onClick={() => void handleBeginLive()}
                disabled={starting}
              >
                {starting ? (
                  <Loader2 aria-hidden="true" className="h-4 w-4 animate-spin" />
                ) : (
                  <Mic aria-hidden="true" className="h-4 w-4" />
                )}
                {starting ? "Opening the studio…" : "Begin voice session"}
              </button>
              <button type="button" className="btn-secondary min-w-[13.5rem]" onClick={onWatchDemo}>
                <Play aria-hidden="true" className="h-4 w-4 fill-current" />
                Watch guided demo
              </button>
            </div>
            <p className="mt-3.5 max-w-xl text-xs leading-relaxed text-ink/55">
              Live voice uses your microphone and a local OpenRouter key. The guided demo is a
              scripted replay with synthetic audio — no microphone or key needed.
            </p>

            {!liveSupported ? (
              <p className="mt-4 flex max-w-xl items-start gap-2.5 rounded-2xl border border-gold/35 bg-gold/10 p-3.5 text-sm leading-relaxed text-ink/75">
                <AlertCircle aria-hidden="true" className="mt-0.5 h-4 w-4 shrink-0 text-gold" />
                <span>
                  This browser doesn&apos;t seem to support microphone sessions. You can still watch
                  the guided demo and explore the full debrief.
                </span>
              </p>
            ) : null}

            {error ? (
              <div
                role="alert"
                className="mt-4 flex max-w-xl items-start gap-3 rounded-2xl border border-terracotta/35 bg-terracotta/[0.08] p-4 text-sm text-ink/80"
              >
                <AlertCircle
                  aria-hidden="true"
                  className="mt-0.5 h-5 w-5 shrink-0 text-terracotta-deep"
                />
                <div>
                  <p className="font-semibold text-terracotta-deep">{error.title}</p>
                  <p className="mt-1 leading-relaxed">{error.detail}</p>
                </div>
              </div>
            ) : null}

            <dl className="mt-10 hidden max-w-xl grid-cols-3 gap-4 border-t border-forest/12 pt-5 lg:grid">
              {[
                ["5–8 min", "One short practice"],
                ["3 lenses", "Communication, consent, dignity"],
                ["1 promise", "No real resident data"],
              ].map(([term, description]) => (
                <div key={term}>
                  <dt className="font-display text-2xl text-forest-deep">{term}</dt>
                  <dd className="mt-1 text-xs leading-relaxed text-ink/55">{description}</dd>
                </div>
              ))}
            </dl>
          </div>

          <aside aria-label="Meet Margaret" className="relative animate-fade-up lg:sticky lg:top-6">
            <div className="paper-panel relative p-3 sm:p-4">
              <div className="portrait-surface">
                <div className="pointer-events-none absolute left-4 top-4 z-10 flex items-center gap-2">
                  <span className="tag-chip" data-tone="terracotta">
                    Margaret, 82
                  </span>
                </div>
                <div className="pointer-events-none absolute right-4 top-4 z-10 hidden items-center gap-1.5 text-[0.65rem] font-semibold uppercase tracking-[0.16em] text-forest/60 sm:flex">
                  Willow House
                </div>
                <MargaretPortrait
                  state="idle"
                  className="aspect-[7/8] w-full"
                  title="Editorial illustration of Margaret, 82, with silver hair in a bun, round glasses and a green cardigan."
                />
              </div>

              <div className="flex flex-wrap items-start justify-between gap-4 px-2 pb-1 pt-4 sm:px-3">
                <div>
                  <p className="font-display text-2xl leading-none text-forest-deep">Margaret</p>
                  <p className="mt-1.5 text-sm text-ink/60">Resident · Willow House, room 4</p>
                </div>
                <p className="max-w-[11.5rem] text-right text-xs leading-relaxed text-ink/55">
                  Loves strong tea, roses and a knock before anyone enters.
                </p>
              </div>
            </div>

            <figure className="paper-panel-soft relative mt-4 p-5 sm:ml-8">
              <span
                aria-hidden="true"
                className="absolute -top-4 left-4 font-display text-6xl leading-none text-terracotta/35"
              >
                &ldquo;
              </span>
              <blockquote className="relative pl-6 font-display text-xl leading-snug text-forest-deep sm:text-[1.35rem]">
                I don&apos;t fancy going down like a sack of potatoes. And I can&apos;t be doing with
                being hurried.
              </blockquote>
              <figcaption className="mt-3 pl-6 text-xs font-semibold uppercase tracking-[0.16em] text-ink/50">
                Margaret, when she feels heard
              </figcaption>
            </figure>
          </aside>
        </section>

        <section
          aria-labelledby="brief-heading"
          className="mx-auto w-full max-w-[88rem] px-4 py-10 sm:px-7 lg:px-10 lg:py-14"
        >
          <div className="paper-rule mb-9" />
          <div className="grid gap-5 lg:grid-cols-[minmax(0,1.15fr)_minmax(0,0.85fr)]">
            <article className="paper-panel p-5 sm:p-7">
              <p className="eyebrow text-terracotta">The brief</p>
              <h2
                id="brief-heading"
                className="mt-2 max-w-2xl font-display text-3xl leading-[1.08] text-forest-deep sm:text-4xl"
              >
                There is no script to win. A respectful pause is a good outcome.
              </h2>
              <p className="mt-4 max-w-2xl text-[0.95rem] leading-relaxed text-ink/72">
                You are Sam, a first-year nursing student. Margaret has mild memory loss and has
                declined her morning shower for three days. She isn&apos;t being difficult: the
                bathroom floor is cold, her hip isn&apos;t what it was, and she hates feeling
                rushed. Your task is to support her with the shower — with her, not to her.
              </p>

              <ol className="mt-6 grid gap-3 sm:grid-cols-3">
                {PRACTICE_POINTS.map((point) => (
                  <li key={point.number} className="paper-panel-soft p-4">
                    <span className="font-display text-2xl italic text-terracotta/70">
                      {point.number}
                    </span>
                    <h3 className="mt-1 font-display text-xl leading-tight text-forest-deep">
                      {point.title}
                    </h3>
                    <p className="mt-1.5 text-sm leading-relaxed text-ink/65">{point.body}</p>
                  </li>
                ))}
              </ol>

              <div className="mt-6 flex flex-col gap-2 border-t border-forest/10 pt-4 text-sm text-ink/68 sm:flex-row sm:flex-wrap sm:gap-x-6">
                <span className="flex items-center gap-2">
                  <Check aria-hidden="true" className="h-4 w-4 text-forest" />
                  Introduce yourself by name and role
                </span>
                <span className="flex items-center gap-2">
                  <Check aria-hidden="true" className="h-4 w-4 text-forest" />
                  Ask what would make her more comfortable
                </span>
                <span className="flex items-center gap-2">
                  <Check aria-hidden="true" className="h-4 w-4 text-forest" />
                  Leave room for a clear &ldquo;no&rdquo;
                </span>
              </div>
            </article>

            <div className="grid gap-5">
              <article className="paper-panel p-5 sm:p-6" aria-labelledby="safety-heading">
                <div className="flex items-center gap-3">
                  <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full border border-terracotta/25 bg-terracotta/10 text-terracotta-deep">
                    <HeartHandshake aria-hidden="true" className="h-5 w-5" />
                  </span>
                  <div>
                    <p className="eyebrow text-terracotta">Psychological safety</p>
                    <h2
                      id="safety-heading"
                      className="font-display text-2xl leading-tight text-forest-deep"
                    >
                      Your wellbeing comes first.
                    </h2>
                  </div>
                </div>
                <p className="mt-4 text-sm leading-relaxed text-ink/72">
                  This is a practice with a fictional resident, not a real assessment. If you feel
                  genuinely distressed, say so or press <strong>I need to pause</strong> at any time.
                  Margaret will step out of role-play as a practice coach and direct you to support.
                </p>
                <div className="mt-4 rounded-2xl border border-forest/12 bg-forest/[0.045] p-3.5 text-sm leading-relaxed text-ink/75">
                  <p className="font-semibold text-forest-deep">Talk to {TRAINER_NAME}</p>
                  <p className="mt-1">
                    {TRAINER_CONTACT}. You can stop the practice at any point — there is no penalty.
                  </p>
                  <p className="mt-2 text-xs leading-relaxed text-ink/60">{EMERGENCY_NOTE}</p>
                </div>
              </article>

              <article className="paper-panel p-5 sm:p-6" aria-labelledby="before-heading">
                <div className="flex items-center gap-3">
                  <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full border border-forest/20 bg-forest/8 text-forest">
                    <Headphones aria-hidden="true" className="h-5 w-5" />
                  </span>
                  <div>
                    <p className="eyebrow text-ink/55">Before you begin</p>
                    <h2
                      id="before-heading"
                      className="font-display text-2xl leading-tight text-forest-deep"
                    >
                      A quiet minute to set up.
                    </h2>
                  </div>
                </div>
                <ul className="mt-4 grid gap-2.5 text-sm leading-relaxed text-ink/72">
                  <li className="flex items-start gap-2.5">
                    <Headphones aria-hidden="true" className="mt-0.5 h-4 w-4 shrink-0 text-forest" />
                    Headphones help you hear Margaret clearly and keep the practice private.
                  </li>
                  <li className="flex items-start gap-2.5">
                    <Mic aria-hidden="true" className="mt-0.5 h-4 w-4 shrink-0 text-forest" />
                    Allow microphone access when your browser asks. You can also open the transcript
                    controls to type a turn instead.
                  </li>
                  <li className="flex items-start gap-2.5">
                    <BookOpen
                      aria-hidden="true"
                      className="mt-0.5 h-4 w-4 shrink-0 text-forest"
                    />
                    Keep it synthetic. Don&apos;t share real patient, resident or personal details.
                  </li>
                  <li className="flex items-start gap-2.5">
                    <Users aria-hidden="true" className="mt-0.5 h-4 w-4 shrink-0 text-forest" />
                    This is a learning conversation. Ending early with care is a valid outcome.
                  </li>
                </ul>
                <button
                  type="button"
                  className="btn-quiet mt-4 !px-0 text-forest"
                  onClick={onWatchDemo}
                >
                  Not ready to speak? Watch the guided demo first
                  <ArrowRight aria-hidden="true" className="h-4 w-4" />
                </button>
              </article>
            </div>
          </div>
        </section>
      </main>

      <StudioFooter />
    </div>
  );
}
