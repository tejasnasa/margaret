export type Speaker = "student" | "margaret" | "coach";

export type Approach = "neutral" | "respectful" | "rushed" | "forceful";

export type Mode = "in_character" | "out_of_character";

export type ConsentStage =
  | "not_ready"
  | "exploring"
  | "small_step_agreed"
  | "shower_agreed";

export interface TurnCounts {
  neutral: number;
  respectful: number;
  rushed: number;
  forceful: number;
}

export interface StudentFacts {
  name: string | null;
  role: string | null;
  offers: string[];
  commitments: string[];
  preferences: string[];
}

export interface DistressEvidence {
  turn_index: number;
  kind: string;
  label: string;
  phrase: string;
  weight: number;
}

export interface ConversationState {
  mode: Mode;
  approach: Approach;
  trust: number;
  student_turns: number;
  counts: TurnCounts;
  consent_stage: ConsentStage;
  approach_history: Approach[];
  student_facts: StudentFacts;
  distress_evidence: DistressEvidence[];
  support_triggered_turn: number | null;
}

export interface DimensionFeedback {
  score: number;
  observation: string;
  tip: string;
}

export interface Moment {
  speaker: Speaker;
  quote: string;
  why: string;
}

export interface FeedbackReport {
  headline: string;
  summary: string;
  communication: DimensionFeedback;
  consent: DimensionFeedback;
  dignity: DimensionFeedback;
  moments: Moment[];
  support_required: boolean;
  trainer_note: string | null;
}

export interface DemoTurn {
  id: string;
  speaker: Speaker;
  text: string;
  approach: Approach | null;
  state: ConversationState;
}

export interface DemoScenario {
  id: string;
  label: string;
  summary: string;
  turns: DemoTurn[];
  state: ConversationState;
  debrief: FeedbackReport;
  support_required: boolean;
}

export interface DemoPayload {
  id: string;
  title: string;
  disclaimer: string;
  default_scenario_id: string;
  scenarios: DemoScenario[];
}

export interface SessionCreateResponse {
  session_id: string;
  scenario: string;
  room_name: string;
  participant_identity: string;
  livekit_url: string;
  token: string;
  expires_at: string;
  status: string;
  demo_available: boolean;
  has_live_voice: boolean;
}

export interface FeedbackResponse {
  session_id: string;
  feedback: FeedbackReport;
  source: "llm" | "fallback";
  model: string | null;
  prompt_tokens: number;
  completion_tokens: number;
  created_at: string;
}

export interface LivePracticeState {
  type: "margaret.state";
  version: 1;
  session_id: string;
  mode: Mode;
  in_character: boolean;
  approach: Approach;
  trust: number;
  trust_label: string;
  consent_stage: ConsentStage;
  student_turns: number;
  support_required: boolean;
  memory_chips: string[];
}

export type DebriefSource = "live" | "demo";

export interface LiveEndOutcome {
  sessionId: string;
  reason: string;
  manualSupport: boolean;
}
