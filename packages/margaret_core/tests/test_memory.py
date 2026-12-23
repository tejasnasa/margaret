from __future__ import annotations

from margaret_core.memory import extract_memory, merge_memory, update_memory
from margaret_core.models import MemoryLedger


def test_extracts_name_and_role_from_one_sentence() -> None:
    memory = extract_memory("I'm Sam, a first-year nursing student.")

    assert memory.name == "Sam"
    assert memory.role == "first-year nursing student"


def test_explicit_call_me_overrides_and_title_cases_name() -> None:
    memory = extract_memory("You can call me jo.")

    assert memory.name == "Jo"


def test_extracts_role_from_work_and_study_phrasings() -> None:
    assert extract_memory("I work as a healthcare assistant.").role == "healthcare assistant"
    assert extract_memory("I study nursing.").role == "nursing"
    assert extract_memory("My role is senior carer.").role == "senior carer"


def test_does_not_mistake_feeling_or_an_article_for_a_name() -> None:
    assert extract_memory("I'm just a bit nervous.").name is None
    assert extract_memory("I'm a student nurse.").name is None
    assert extract_memory("I'm ready.").name is None


def test_extracts_offer_without_capturing_empathy_statements() -> None:
    memory = extract_memory("I can get you a warm towel. I can see why you're worried.")

    assert memory.offers == ["get you a warm towel"]
    assert memory.commitments == []


def test_question_form_offer_is_extracted() -> None:
    memory = extract_memory("Would you like me to get you a warm blanket?")

    assert memory.offers == ["get you a warm blanket"]


def test_extracts_commitments_separately_from_offers() -> None:
    memory = extract_memory("I'll come back in ten minutes. I promise I'll knock first.")

    assert memory.commitments == ["come back in ten minutes", "knock first"]
    assert memory.offers == []


def test_extracts_preferences() -> None:
    memory = extract_memory("I prefer a quiet room, if that's okay.")

    assert memory.preferences == ["a quiet room"]


def test_contradictory_name_and_role_update_instead_of_duplicating() -> None:
    memory = MemoryLedger()
    memory = update_memory(memory, "My name is Sam. I'm a first-year nursing student.")
    memory = update_memory(memory, "Actually, my name is Alex. I'm a second-year nursing student.")

    assert memory.name == "Alex"
    assert memory.role == "second-year nursing student"


def test_same_name_stated_twice_is_not_appended() -> None:
    memory = update_memory(MemoryLedger(), "My name is Sam.")
    memory = update_memory(memory, "I'm Sam, by the way.")

    assert memory.name == "Sam"
    assert "Sam" in memory.summary_lines()[0]


def test_offers_deduplicate_and_keep_distinct_offers() -> None:
    memory = update_memory(MemoryLedger(), "I can get you a warm towel.")
    memory = update_memory(memory, "I can get you a warm towel.")
    memory = update_memory(memory, "Let me make you a cup of tea.")

    assert memory.offers == ["get you a warm towel", "make you a cup of tea"]


def test_updated_commitment_replaces_the_same_kind() -> None:
    memory = update_memory(MemoryLedger(), "I'll come back in ten minutes.")
    memory = update_memory(memory, "I'll come back in twenty minutes.")

    assert memory.commitments == ["come back in twenty minutes"]


def test_distinct_commitment_kinds_are_both_kept() -> None:
    memory = update_memory(MemoryLedger(), "I'll come back in ten minutes.")
    memory = update_memory(memory, "I promise I'll knock first.")

    assert memory.commitments == ["come back in ten minutes", "knock first"]


def test_merge_memory_does_not_mutate_the_input() -> None:
    original = MemoryLedger(name="Sam")
    merged = merge_memory(original, MemoryLedger(name="Alex", role="nursing student"))

    assert original.name == "Sam"
    assert original.role is None
    assert merged.name == "Alex"
    assert merged.role == "nursing student"


def test_summary_lines_include_all_populated_fields() -> None:
    memory = MemoryLedger(
        name="Sam",
        role="nursing student",
        offers=["get a warm towel"],
        commitments=["knock first"],
        preferences=["a quiet room"],
    )

    lines = memory.summary_lines()

    assert memory.is_empty() is False
    assert any("Sam" in line for line in lines)
    assert any("nursing student" in line for line in lines)
    assert any("warm towel" in line for line in lines)
    assert any("knock first" in line for line in lines)
    assert any("quiet room" in line for line in lines)
    assert MemoryLedger().is_empty() is True
