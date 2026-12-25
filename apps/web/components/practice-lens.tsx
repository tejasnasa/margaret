"use client";

import { EyeOff, HeartHandshake, ShieldCheck, Sparkles } from "lucide-react";
import {
  CONSENT_STAGES,
  describeApproach,
  describeConsent,
  labelApproach,
  labelConsent,
  sentenceCase,
  trustToPercent,
} from "@/lib/format";
import type { LivePracticeState } from "@/lib/types";
import { cn } from "@/lib/utils";

interface PracticeLensProps {
  state: LivePracticeState;
  onClose?: () => void;
  className?: string;
}

export function PracticeLens({ state, onClose, className }: PracticeLensProps) {
  const approachTone =
    state.approach === "respectful" || state.approach === "neutral" ? "forest" : "terracotta";
  const consentIndex = CONSENT_STAGES.indexOf(state.consent_stage);
  const trustPercent = trustToPercent(state.trust);

  return (
    <aside
      aria-label="Practice lens"
      className={cn("paper-panel p-5 sm:p-6", className)}
      data-testid="practice-lens"
    >
      <div className="flex items-start justify-between gap-3">
        <div>
          <p className="eyebrow text-terracotta">Practice lens</p>
          <h2 className="mt-1 font-display text-2xl leading-tight text-forest-deep">
            What Margaret is showing you
          </h2>
          <p className="mt-2 max-w-2xl text-sm leading-relaxed text-ink/65">
            Coaching cues from this conversation only. The lens never shows Margaret&apos;s private
            instructions.
          </p>
          {!state.in_character || state.support_required ? (
            <p className="mt-2.5">
              <span className="tag-chip" data-tone="terracotta">
                Coach mode · out of role-play
              </span>
            </p>
          ) : null}
        </div>
        {onClose ? (
          <button
            type="button"
            className="btn-quiet -mr-2 -mt-1 shrink-0"
            onClick={onClose}
            aria-label="Hide practice lens"
          >
            <EyeOff aria-hidden="true" className="h-4 w-4" />
            <span className="hidden sm:inline">Hide</span>
          </button>
        ) : null}
      </div>

      <div className="mt-5 grid gap-3 sm:grid-cols-2">
        <section className="paper-panel-soft p-4" aria-labelledby="lens-approach-heading">
          <div className="flex items-center justify-between gap-2">
            <p id="lens-approach-heading" className="eyebrow text-ink/55">
              Your approach
            </p>
            <HeartHandshake aria-hidden="true" className="h-4 w-4 text-forest/70" />
          </div>
          <div className="mt-2 flex flex-wrap items-center gap-2">
            <span className="tag-chip" data-tone={approachTone}>
              {labelApproach(state.approach)}
            </span>
            <span className="text-xs font-medium text-ink/50">
              {state.student_turns} {state.student_turns === 1 ? "turn" : "turns"} so far
            </span>
          </div>
          <p className="mt-2 text-sm leading-relaxed text-ink/72">
            {describeApproach(state.approach)}
          </p>
        </section>

        <section className="paper-panel-soft p-4" aria-labelledby="lens-trust-heading">
          <div className="flex items-center justify-between gap-2">
            <p id="lens-trust-heading" className="eyebrow text-ink/55">
              Trust
            </p>
            <Sparkles aria-hidden="true" className="h-4 w-4 text-gold" />
          </div>
          <p className="mt-2 font-display text-xl leading-tight text-forest-deep">
            {sentenceCase(state.trust_label)}
          </p>
          <div
            className="meter-track mt-3"
            role="progressbar"
            aria-label="Margaret's trust"
            aria-valuemin={-5}
            aria-valuemax={5}
            aria-valuenow={state.trust}
            aria-valuetext={`${state.trust > 0 ? "+" : ""}${state.trust} out of 5 — ${sentenceCase(state.trust_label)}`}
          >
            <div className="meter-fill" style={{ width: `${trustPercent}%` }} />
          </div>
          <div className="mt-1.5 flex justify-between text-[0.68rem] font-medium tracking-wide text-ink/45">
            <span>Guarded</span>
            <span>
              {state.trust > 0 ? `+${state.trust}` : state.trust} of 5
            </span>
            <span>At ease</span>
          </div>
        </section>

        <section className="paper-panel-soft p-4" aria-labelledby="lens-consent-heading">
          <div className="flex items-center justify-between gap-2">
            <p id="lens-consent-heading" className="eyebrow text-ink/55">
              Consent
            </p>
            <ShieldCheck aria-hidden="true" className="h-4 w-4 text-forest/70" />
          </div>
          <p className="mt-2 font-display text-xl leading-tight text-forest-deep">
            {labelConsent(state.consent_stage)}
          </p>
          <div className="mt-3 flex items-center gap-1.5" aria-hidden="true">
            {CONSENT_STAGES.map((stage, index) => (
              <span
                key={stage}
                className={cn(
                  "h-1.5 flex-1 rounded-full",
                  index <= consentIndex ? "bg-forest" : "bg-forest/12",
                )}
              />
            ))}
          </div>
          <p className="mt-2 text-sm leading-relaxed text-ink/72">
            {describeConsent(state.consent_stage)}
          </p>
        </section>

        <section className="paper-panel-soft p-4" aria-labelledby="lens-memory-heading">
          <p id="lens-memory-heading" className="eyebrow text-ink/55">
            Remembered details
          </p>
          {state.memory_chips.length > 0 ? (
            <ul className="mt-2.5 flex flex-wrap gap-1.5">
              {state.memory_chips.map((chip) => (
                <li key={chip} className="tag-chip">
                  {chip}
                </li>
              ))}
            </ul>
          ) : (
            <p className="mt-2 text-sm leading-relaxed text-ink/65">
              Nothing shared yet. Introduce yourself and notice what Margaret remembers later.
            </p>
          )}
        </section>
      </div>
    </aside>
  );
}
