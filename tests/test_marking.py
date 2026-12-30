"""Fictional marking tasks for the Stage 10 rules."""

from dataclasses import FrozenInstanceError, replace
from datetime import UTC, datetime
from fractions import Fraction
from itertools import permutations

import pytest

from app.curriculum.catalogue import Tier, load_catalogue
from app.marking import Attempt, class_average, pupil_progress
from app.topic_scoring import SKIPPED, Paper, Question, calculate, percentage


@pytest.fixture(scope="module")
def paper():
    return Paper(
        "example-v1", load_catalogue(), Tier.FOUNDATION,
        (
            Question("Q1", 4, "Easy", ("ALG-002",)),
            Question("Q2", 4, "Hard", ("ALG-001", "ALG-015", "NUM-013")),
        ),
    )


def completed(paper, first=3, second=2, pupil="P01"):
    attempt = Attempt(pupil, paper)
    attempt.enter("Q1", first)
    attempt.enter("Q2", second)
    attempt.finalise()
    return attempt


def correction(attempt, mark=4):
    return attempt.preview_correction(
        "Q2", mark, editor="T01", reason="Rechecked the working"
    )


def test_unresolved_marks_block_finalisation_in_paper_order(paper):
    attempt = Attempt("P01", paper)
    assert attempt.missing == ("Q1", "Q2")
    attempt.enter("Q1", 0)
    attempt.enter("Q2", 3)
    attempt.enter("Q2", None)
    assert attempt.missing == ("Q2",)
    with pytest.raises(ValueError, match="still to mark: Q2"):
        attempt.finalise()
    with pytest.raises(ValueError, match="finalise"):
        attempt.release()
    assert attempt.result is None
    assert attempt.marks == {"Q1": 0}
    assert class_average([attempt]) is None
    attempt.enter("Q2", SKIPPED)
    assert attempt.finalise().total == 0


@pytest.mark.parametrize("mark", [-1, 5, 2.5, 2.0, True, False, "", "2", "skipped"])
def test_invalid_draft_marks_leave_the_saved_value_intact(paper, mark):
    a = Attempt("P01", paper)
    a.enter("Q1", 2)
    with pytest.raises(ValueError, match="whole mark"):
        a.enter("Q1", mark)
    assert a.marks == {"Q1": 2}


def test_saved_draft_is_a_snapshot_and_resume_checks_the_original_paper(paper):
    draft = Attempt("P02", paper)
    draft.enter("Q1", 0)
    saved = draft.save_draft()
    draft.enter("Q1", 3)
    restored = Attempt.resume(saved)
    assert restored.missing == ("Q2",)
    assert restored.pupil_id == "P02" and restored.marks == {"Q1": 0}
    restored.enter("Q2", SKIPPED)
    assert Attempt.resume(restored.save_draft()).marks["Q2"] is SKIPPED
    with pytest.raises(ValueError, match="duplicate"):
        Attempt.resume(replace(saved, entries=saved.entries * 2))
    with pytest.raises(ValueError, match="whole mark"):
        Attempt.resume(replace(saved, entries=(("Q2", 5),)))
    restored.finalise()
    with pytest.raises(ValueError, match="finalised"):
        restored.save_draft()


def test_an_absence_survives_resuming_a_draft(paper):
    absent = Attempt("P01", paper)
    absent.set_absent(True)
    restored = Attempt.resume(absent.save_draft())
    assert restored.absent and restored.missing == ()
    with pytest.raises(ValueError, match="absent"):
        restored.enter("Q1", 4)


def test_zero_and_skip_have_equal_weight_but_different_labels(paper):
    zero = completed(paper, second=0).result
    skip = completed(paper, second=SKIPPED).result
    assert skip.total == zero.total == 3
    assert skip.maximum == zero.maximum == 8
    for key in ("ALG", "ALG-T03", "NUM-T04", "NUM-013"):
        assert zero.topic(key).ratio == skip.topic(key).ratio
        assert zero.topic(key).skipped == 0
        assert skip.topic(key).skipped == 1
    assert zero.topic("NUM-T04").label == "0%"
    assert skip.topic("NUM-T04").label == "0% – All questions skipped"
    assert skip.topic("ALG").label == "42.86%"
    assert skip.topic("ALG").questions == 2
    assert skip.topic("ALG-T02").label == "Not yet assessed"


def test_no_credit_is_distinct_from_no_evidence(paper):
    result = completed(paper, SKIPPED, SKIPPED).result
    assert result.topic("ALG").skipped == result.topic("ALG").questions == 2
    assert result.topic("ALG").ratio == 0
    assert result.topic("GEO").ratio is None
    assert result.topic("GEO").questions == 0


def test_absence_excludes_entire_paper_and_allows_later_sitting(paper):
    paper = replace(paper, questions=(Question("Q1", 5, "Easy", ("ALG-002",)),))
    attempts = [Attempt(pupil, paper) for pupil in ("P01", "P02", "P03")]
    absent = attempts[-1]
    absent.set_absent(True)
    assert absent.missing == ()
    assert class_average([absent]) is None
    for action in (lambda: absent.enter("Q1", 0), absent.finalise, absent.release):
        with pytest.raises(ValueError):
            action()
    for attempt, mark in zip(attempts[:2], [4, 3]):
        attempt.enter("Q1", mark)
        attempt.finalise()
    assert class_average(attempts) == Fraction(7, 10)
    absent.set_absent(False)
    assert absent.missing == ("Q1",)
    absent.enter("Q1", 0)
    absent.finalise()
    assert class_average(attempts) == Fraction(7, 15)


def test_switching_attendance_cannot_erase_existing_marks(paper):
    a = Attempt("P01", paper)
    a.enter("Q1", 0)
    with pytest.raises(ValueError):
        a.set_absent(True)
    assert not a.absent and a.marks["Q1"] == 0
    with pytest.raises(ValueError):
        completed(paper).set_absent(True)


def test_multiple_tags_do_not_change_the_subtopic_share(paper):
    # Six easy marks become three for Fractions and three for Expressions.
    for ids in permutations(paper.questions[1].skill_ids):
        question = Question("Q2", 6, "Easy", ids)
        single = replace(paper, questions=(question,))
        result = calculate(single, {"Q2": 4})
        assert result.total == 4 and result.maximum == 6
        for key in ("ALG-T03", "NUM-T04", "ALG", "NUM"):
            topic = result.topic(key)
            assert (topic.earned, topic.available, topic.questions) == (2, 3, 1)
        for key in ("ALG-001", "ALG-015"):
            assert result.topic(key).available == Fraction(3, 2)
        assert result.topic("NUM-013").available == 3


def test_adding_a_related_skill_does_not_change_topic_progress(paper):
    q1, q2 = paper.questions
    simpler = replace(paper, questions=(q1, replace(q2, skill_ids=("ALG-001", "NUM-013"))))
    for first in range(5):
        for second in range(5):
            marks = {"Q1": first, "Q2": second}
            before, after = (calculate(p, marks) for p in (simpler, paper))
            for key in ("ALG", "ALG-T03", "NUM", "NUM-T04"):
                assert before.topic(key) == after.topic(key)


def test_original_rule_can_still_be_replayed(paper):
    prior = replace(paper, rule="topic-score-v1")
    marks = {"Q1": 3, "Q2": 2}
    assert calculate(prior, marks).topic("ALG").ratio == Fraction(5, 8)
    assert calculate(paper, marks).topic("ALG").ratio == Fraction(9, 14)
    assert calculate(prior, marks).topic("ALG").ratio == Fraction(5, 8)
    with pytest.raises(ValueError, match="unknown scoring rule"):
        replace(paper, rule="unknown")


def test_no_duplicate_question_numbers_or_ineligible_tags(paper):
    q1 = paper.questions[0]
    with pytest.raises(ValueError, match="duplicate question"):
        replace(paper, questions=(q1, q1))
    for ids in ((), ("ALG-002", "ALG-002"), ("ALG-003",), ("ABC-999",)):
        with pytest.raises(ValueError):
            replace(paper, questions=(replace(q1, skill_ids=ids),))
    with pytest.raises(ValueError):
        replace(q1, difficulty="unrated")
    for value in (0, -1, 2.5, True):
        with pytest.raises(ValueError):
            replace(q1, maximum=value)
    for marks in ({"Q1": 1}, {"Q1": 1, "Q2": 2, "Q3": 0}):
        with pytest.raises(ValueError):
            calculate(paper, marks)


@pytest.mark.parametrize(("ratio", "label"), [
    (Fraction(0), "0%"), (Fraction(1), "100%"), (Fraction(5, 8), "62.5%"),
    (Fraction(2, 3), "66.67%"), (Fraction(1, 32), "3.13%"),
    (Fraction(1, 20_000), "0.01%"), (Fraction(19_999, 20_000), "100%"),
])
def test_round_half_up_only_for_display(ratio, label):
    assert percentage(ratio) == label


def test_correction_is_private_until_confirmed_and_released(paper):
    a = completed(paper)
    before = a.result
    change = correction(a)
    assert before.total == 5 and change.result.total == 7
    assert not a.history and a.result is before
    assert a.pupil_result("P01") is None
    with pytest.raises(ValueError):
        a.release()
    with pytest.raises(ValueError):
        a.confirm_correction(change, re_release=True)
    a.confirm_correction(change)
    assert a.pupil_result("P01") is None
    a.release()
    assert a.pupil_result("P01").result.total == 7
    assert not a.pupil_result("P01").updated
    assert len(a.history) == 1


def test_released_correction_requires_confirmation_and_preserves_history(paper):
    a = completed(paper)
    a.release()
    original = a.pupil_result("P01")
    preview = correction(a)
    with pytest.raises(ValueError, match="re-release"):
        a.confirm_correction(preview)
    assert a.pupil_result("P01") == original
    assert not a.history
    assert class_average([a]) == Fraction(5, 8)
    assert pupil_progress([a], "P01", "ALG").ratio == Fraction(9, 14)
    start = datetime.now(UTC)
    a.confirm_correction(preview, re_release=True)
    updated = a.pupil_result("P01")
    assert updated.updated and updated.result.total == 7
    assert original.result.total == 5
    assert not hasattr(updated, "reason") and not hasattr(updated, "history")
    assert a.pupil_result("P02") is None
    assert pupil_progress([a], "P01", "ALG").ratio == Fraction(6, 7)
    assert class_average([a]) == Fraction(7, 8)
    first, = a.history
    assert (first.question, first.old, first.new) == ("Q2", 2, 4)
    assert (first.editor, first.reason) == ("T01", "Rechecked the working")
    assert start <= first.confirmed_at <= datetime.now(UTC)
    assert first.re_released
    a.confirm_correction(correction(a, SKIPPED), re_release=True)
    assert a.history[0] == first and a.history[1].old == 4
    assert a.result.topic("NUM-T04").skipped == 1
    a.confirm_correction(correction(a, 0), re_release=True)
    assert a.history[-1].old is SKIPPED
    assert a.result.topic("NUM-T04").label == "0%"
    assert a.result.topic("ALG").questions == 2


def test_invalid_corrections_and_repeated_finalisation_leave_result_intact(paper):
    attempt = completed(paper)
    original = attempt.result
    for mark in (None, 2, 2.5, True, 5, -1):
        with pytest.raises(ValueError):
            correction(attempt, mark)
    for editor, reason in ((" ", "check"), ("T01", "   ")):
        with pytest.raises(ValueError):
            attempt.preview_correction("Q1", 4, editor=editor, reason=reason)
    with pytest.raises(ValueError):
        attempt.enter("Q1", 4)
    with pytest.raises(ValueError):
        attempt.finalise()
    with pytest.raises(ValueError):
        attempt.preview_correction("Q3", 4, editor="T01", reason="mistake")
    assert attempt.result is original and not attempt.history
    with pytest.raises(TypeError):
        attempt.marks["Q1"] = 4
    with pytest.raises(FrozenInstanceError):
        attempt.paper.questions[0].maximum = 6


def test_stale_cancelled_or_foreign_previews_cannot_change_marks(paper):
    a, other = completed(paper), completed(paper, pupil="P02")
    cancelled = correction(a)
    a.cancel_correction()
    stale = correction(a)
    latest = correction(a, 1)
    for invalid in (cancelled, stale, correction(other)):
        with pytest.raises(ValueError, match="no longer current"):
            a.confirm_correction(invalid)
    assert not a.history
    a.confirm_correction(latest)
    with pytest.raises(ValueError):
        a.confirm_correction(latest)
    assert len(a.history) == 1 and a.result.total == 4


def test_progress_ignores_absence_drafts_hidden_results_and_other_pupils(paper):
    first, second = completed(paper), completed(paper, 0, 1)
    first.release()
    absent = Attempt("P01", paper)
    absent.set_absent(True)
    other = completed(paper, pupil="P02")
    other.release()
    attempts = [first, absent, second, other, Attempt("P01", paper)]
    assert pupil_progress(attempts, "P01", "ALG") == first.result.topic("ALG")
    second.release()
    score = pupil_progress(attempts, "P01", "ALG")
    assert score.questions == 4
    assert score.ratio == Fraction(3, 8)
    assert score.label == "37.5%"
    with pytest.raises(ValueError, match="duplicate pupil"):
        class_average([first, second])
    with pytest.raises(ValueError, match="one paper"):
        class_average([first, completed(replace(paper, version="other"), pupil="P03")])
