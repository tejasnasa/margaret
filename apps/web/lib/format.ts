import type {
  Approach,
  ConsentStage,
  DimensionFeedback,
  FeedbackReport,
  Speaker,
} from "@/lib/types";

export const APPROACHES: readonly Approach[] = [
  "neutral",
  "respectful",
  "rushed",
  "forceful",
];

export const CONSENT_STAGES: readonly ConsentStage[] = [
  "not_ready",
  "exploring",
  "small_step_agreed",
  "shower_agreed",
];

const APPROACH_LABELS: Record<Approach, string> = {
  neutral: "Neutral",
  respectful: "Respectful",
  rushed: "Rushed",
  forceful: "Forceful",
};

const APPROACH_NOTES: Record<Approach, string> = {
  neutral: "Matter-of-fact. You haven't made an invitation or a demand yet.",
  respectful: "Calm, curious and led by Margaret's pace.",
  rushed: "Pace is being pushed. Margaret may feel flustered.",
  forceful: "Pressure is taking over. Margaret may become guarded.",
};

const CONSENT_LABELS: Record<ConsentStage, string> = {
  not_ready: "Not ready yet",
  exploring: "Exploring what feels okay",
  small_step_agreed: "A small step agreed",
  shower_agreed: "Shower agreed",
};

const CONSENT_NOTES: Record<ConsentStage, string> = {
  not_ready: "No agreement yet. That is a valid place to pause.",
  exploring: "Margaret is weighing up what might help. Keep asking, not telling.",
  small_step_agreed: "A small, reversible step has been agreed. Check before each step.",
  shower_agreed: "Margaret has agreed to try. Consent can still be withdrawn at any time.",
};

const SPEAKER_LABELS: Record<Speaker, string> = {
  margaret: "Margaret",
  student: "You",
  coach: "Practice coach",
};

export function isApproach(value: unknown): value is Approach {
  return typeof value === "string" && APPROACHES.includes(value as Approach);
}

export function isConsentStage(value: unknown): value is ConsentStage {
  return (
    typeof value === "string" && CONSENT_STAGES.includes(value as ConsentStage)
  );
}

export function labelApproach(approach: Approach): string {
  return APPROACH_LABELS[approach];
}

export function describeApproach(approach: Approach): string {
  return APPROACH_NOTES[approach];
}

export function labelConsent(stage: ConsentStage): string {
  return CONSENT_LABELS[stage];
}

export function describeConsent(stage: ConsentStage): string {
  return CONSENT_NOTES[stage];
}

export function speakerLabel(speaker: Speaker): string {
  return SPEAKER_LABELS[speaker];
}

export function formatElapsed(totalSeconds: number): string {
  const safe = Number.isFinite(totalSeconds) && totalSeconds > 0 ? Math.floor(totalSeconds) : 0;
  const minutes = Math.floor(safe / 60);
  const seconds = safe % 60;
  return `${minutes}:${seconds.toString().padStart(2, "0")}`;
}

export function clamp(value: number, min: number, max: number): number {
  return Math.min(max, Math.max(min, value));
}

export function sentenceCase(text: string): string {
  const trimmed = text.trim();
  if (!trimmed) return text;
  return trimmed.charAt(0).toUpperCase() + trimmed.slice(1);
}

export function trustToPercent(trust: number): number {
  return Math.round(((clamp(trust, -5, 5) + 5) / 10) * 100);
}

export function trustLabelFor(trust: number): string {
  if (trust <= -2) return "guarded and cornered";
  if (trust === -1) return "a little wary";
  if (trust === 0) return "polite but reserved";
  if (trust <= 2) return "cautiously warming";
  if (trust <= 4) return "more at ease";
  return "genuinely comfortable with you";
}

export type DimensionKey = "communication" | "consent" | "dignity";

export interface NextTip {
  dimension: DimensionKey;
  label: string;
  tip: string;
}

const DIMENSION_LABELS: Record<DimensionKey, string> = {
  communication: "Communication",
  consent: "Consent",
  dignity: "Dignity",
};

const DIMENSION_ORDER: readonly DimensionKey[] = [
  "communication",
  "consent",
  "dignity",
];

export function selectNextTip(report: FeedbackReport): NextTip {
  let best: DimensionKey = "communication";
  let lowest = Number.POSITIVE_INFINITY;

  for (const dimension of DIMENSION_ORDER) {
    const entry: DimensionFeedback = report[dimension];
    if (entry.score < lowest) {
      lowest = entry.score;
      best = dimension;
    }
  }

  return {
    dimension: best,
    label: DIMENSION_LABELS[best],
    tip: report[best].tip,
  };
}

export function estimateNarrationMs(text: string): number {
  const words = text.trim().split(/\s+/).filter(Boolean).length;
  return clamp(1200 + words * 360, 1800, 10000);
}
