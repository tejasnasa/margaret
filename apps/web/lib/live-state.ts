import { isApproach, isConsentStage, trustLabelFor } from "@/lib/format";
import type {
  ConversationState,
  LivePracticeState,
  Mode,
  StudentFacts,
} from "@/lib/types";

export const STATE_TOPIC = "margaret.state" as const;

export function memoryChipsFromFacts(facts: StudentFacts): string[] {
  const chips: string[] = [];
  if (facts.name) chips.push(`Name: ${facts.name}`);
  if (facts.role) chips.push(`Role: ${facts.role}`);
  for (const preference of facts.preferences) chips.push(`Prefers: ${preference}`);
  for (const offer of facts.offers) chips.push(`Offered: ${offer}`);
  for (const commitment of facts.commitments) chips.push(`Committed: ${commitment}`);
  return chips.slice(0, 8);
}

export function initialLiveState(sessionId: string): LivePracticeState {
  return {
    type: "margaret.state",
    version: 1,
    session_id: sessionId,
    mode: "in_character",
    in_character: true,
    approach: "neutral",
    trust: 0,
    trust_label: trustLabelFor(0),
    consent_stage: "not_ready",
    student_turns: 0,
    support_required: false,
    memory_chips: [],
  };
}

export function liveStateFromConversationState(
  state: ConversationState,
  sessionId: string,
): LivePracticeState {
  const mode: Mode = state.mode === "out_of_character" ? "out_of_character" : "in_character";
  return {
    type: "margaret.state",
    version: 1,
    session_id: sessionId,
    mode,
    in_character: mode === "in_character",
    approach: isApproach(state.approach) ? state.approach : "neutral",
    trust: state.trust,
    trust_label: trustLabelFor(state.trust),
    consent_stage: isConsentStage(state.consent_stage)
      ? state.consent_stage
      : "not_ready",
    student_turns: state.student_turns,
    support_required: state.support_triggered_turn !== null,
    memory_chips: memoryChipsFromFacts(state.student_facts),
  };
}

function decodePayload(raw: string | Uint8Array): string | null {
  if (typeof raw === "string") return raw;
  if (ArrayBuffer.isView(raw)) {
    try {
      const bytes = new Uint8Array(raw.buffer, raw.byteOffset, raw.byteLength);
      return new TextDecoder().decode(bytes);
    } catch {
      return null;
    }
  }
  return null;
}

/**
 * Parse only the public, allow-listed fields of a `margaret.state` room message.
 * Anything hidden from the practice lens is dropped rather than rendered.
 */
export function parseLiveState(
  raw: string | Uint8Array,
  expectedSessionId?: string,
): LivePracticeState | null {
  const text = decodePayload(raw);
  if (!text) return null;

  let parsed: unknown;
  try {
    parsed = JSON.parse(text);
  } catch {
    return null;
  }

  if (typeof parsed !== "object" || parsed === null) return null;
  const record = parsed as Record<string, unknown>;

  if (record.type !== STATE_TOPIC || record.version !== 1) return null;
  if (typeof record.session_id !== "string" || record.session_id.length === 0) return null;
  if (expectedSessionId && record.session_id !== expectedSessionId) return null;
  if (!isApproach(record.approach)) return null;
  if (!isConsentStage(record.consent_stage)) return null;
  if (typeof record.trust !== "number" || !Number.isFinite(record.trust)) return null;
  if (record.mode !== "in_character" && record.mode !== "out_of_character") return null;

  const trust = Math.max(-5, Math.min(5, Math.round(record.trust)));
  const memoryChips = Array.isArray(record.memory_chips)
    ? record.memory_chips.filter((chip): chip is string => typeof chip === "string").slice(0, 8)
    : [];

  return {
    type: STATE_TOPIC,
    version: 1,
    session_id: record.session_id,
    mode: record.mode,
    in_character: typeof record.in_character === "boolean" ? record.in_character : record.mode === "in_character",
    approach: record.approach,
    trust,
    trust_label: trustLabelFor(trust),
    consent_stage: record.consent_stage,
    student_turns:
      typeof record.student_turns === "number" && Number.isFinite(record.student_turns)
        ? Math.max(0, Math.floor(record.student_turns))
        : 0,
    support_required: Boolean(record.support_required),
    memory_chips: memoryChips,
  };
}
