"""Shared domain logic for Margaret."""

from margaret_core.classifier import classify_approach
from margaret_core.config import ConfigurationError, Settings, get_settings, load_settings
from margaret_core.directives import build_turn_directive
from margaret_core.distress import StudentDistressDetector, detect_student_distress
from margaret_core.feedback import build_fallback_feedback, build_feedback_messages
from margaret_core.memory import extract_memory, merge_memory, update_memory
from margaret_core.models import (
    Approach,
    Classification,
    ConsentStage,
    ConversationState,
    DimensionFeedback,
    DistressAssessment,
    DistressEvidence,
    FeedbackReport,
    MemoryLedger,
    Moment,
    Speaker,
    StudentTurnAnalysis,
    TranscriptTurn,
    TurnCounts,
)
from margaret_core.persona import (
    OPENING_LINE,
    PERSONA_AGE,
    PERSONA_NAME,
    build_out_of_character_reply,
    build_system_prompt,
)
from margaret_core.state import reduce_student_turn, with_consent_stage

__all__ = [
    "Approach",
    "Classification",
    "ConfigurationError",
    "ConsentStage",
    "ConversationState",
    "DimensionFeedback",
    "DistressAssessment",
    "DistressEvidence",
    "FeedbackReport",
    "MemoryLedger",
    "Moment",
    "OPENING_LINE",
    "PERSONA_AGE",
    "PERSONA_NAME",
    "Settings",
    "Speaker",
    "StudentDistressDetector",
    "StudentTurnAnalysis",
    "TranscriptTurn",
    "TurnCounts",
    "build_fallback_feedback",
    "build_feedback_messages",
    "build_out_of_character_reply",
    "build_system_prompt",
    "build_turn_directive",
    "classify_approach",
    "detect_student_distress",
    "extract_memory",
    "get_settings",
    "load_settings",
    "merge_memory",
    "reduce_student_turn",
    "update_memory",
    "with_consent_stage",
]
