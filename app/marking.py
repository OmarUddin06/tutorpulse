"""Mark a single pupil's paper. Storage and teacher authorisation belong to the caller."""

from collections.abc import Iterable, Mapping
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from fractions import Fraction
from types import MappingProxyType

from app.topic_scoring import Mark, Paper, Result, TopicScore, calculate


@dataclass(frozen=True)
class Draft:
    pupil_id: str
    paper: Paper
    absent: bool
    entries: tuple[tuple[str, Mark], ...]


@dataclass(frozen=True)
class Correction:
    question: str
    old: Mark
    new: Mark
    editor: str
    reason: str
    confirmed_at: datetime
    re_released: bool


@dataclass(frozen=True)
class Preview:
    question: str
    editor: str
    reason: str
    result: Result


@dataclass(frozen=True)
class PupilResult:
    result: Result
    updated: bool


@dataclass(frozen=True)
class _Final:
    result: Result
    released: bool = False
    history: tuple[Correction, ...] = ()


class Attempt:
    """Keep a draft and a private correction preview separate from the current result."""

    def __init__(self, pupil_id: str, paper: Paper):
        if not pupil_id.strip():
            raise ValueError("a pupil is required")
        self._pupil_id = pupil_id
        self._paper = paper
        self._draft: dict[str, Mark] = {}
        self._absent = False
        self._final: _Final | None = None
        self._pending: Preview | None = None

    @property
    def paper(self) -> Paper:
        return self._paper

    @property
    def pupil_id(self) -> str:
        return self._pupil_id

    @property
    def absent(self) -> bool:
        return self._absent

    @property
    def marks(self) -> Mapping[str, Mark]:
        return self._final.result.marks if self._final else MappingProxyType(self._draft)

    @property
    def missing(self) -> tuple[str, ...]:
        if self.absent or self._final:
            return ()
        return tuple(q.number for q in self.paper.questions if q.number not in self._draft)

    @property
    def result(self) -> Result | None:
        return self._final.result if self._final else None

    @property
    def history(self) -> tuple[Correction, ...]:
        return self._final.history if self._final else ()

    def pupil_result(self, pupil_id: str) -> PupilResult | None:
        if pupil_id != self.pupil_id or not self._final or not self._final.released:
            return None
        updated = any(change.re_released for change in self._final.history)
        return PupilResult(self._final.result, updated)

    def set_absent(self, absent: bool) -> None:
        if type(absent) is not bool:
            raise ValueError("attendance must be true or false")
        if self._final or self._draft:
            raise ValueError("cannot change attendance while there are marks")
        self._absent = absent

    def enter(self, number: str, mark: Mark | None) -> None:
        if self.absent:
            raise ValueError("the pupil is absent")
        if self._final:
            raise ValueError("use a correction for a finalised attempt")
        question = self.paper.question(number)
        if mark is None:
            self._draft.pop(number, None)
        else:
            question.check_mark(mark)
            self._draft[number] = mark

    def save_draft(self) -> Draft:
        """Take a snapshot for storage. Missing fields have no entry."""
        if self._final:
            raise ValueError("a finalised attempt cannot become a draft")
        return Draft(self.pupil_id, self.paper, self.absent, tuple(self._draft.items()))

    @classmethod
    def resume(cls, draft: Draft) -> "Attempt":
        attempt = cls(draft.pupil_id, draft.paper)
        attempt.set_absent(draft.absent)
        for number, mark in draft.entries:
            if number in attempt.marks:
                raise ValueError(f"duplicate draft mark for {number}")
            attempt.enter(number, mark)
        return attempt

    def finalise(self) -> Result:
        if self._final or self.absent:
            raise ValueError("only a present pupil's draft can be finalised")
        if self.missing:
            raise ValueError("still to mark: " + ", ".join(self.missing))
        self._final = _Final(calculate(self.paper, self._draft))
        return self._final.result

    def release(self) -> None:
        if not self._final:
            raise ValueError("finalise before releasing")
        if self._pending:
            raise ValueError("confirm or cancel the correction before releasing")
        self._final = replace(self._final, released=True)

    def preview_correction(
        self, number: str, new: Mark, *, editor: str, reason: str
    ) -> Preview:
        if not self._final:
            raise ValueError("only a finalised attempt can be corrected")
        if not editor.strip() or not reason.strip():
            raise ValueError("an editor and reason are required")
        self.paper.question(number).check_mark(new)
        if self.marks[number] == new:
            raise ValueError("the mark has not changed")
        revised = calculate(self.paper, {**self.marks, number: new})
        self._pending = Preview(number, editor.strip(), reason.strip(), revised)
        return self._pending

    def cancel_correction(self) -> None:
        self._pending = None

    def confirm_correction(self, preview: Preview, *, re_release: bool = False) -> Result:
        """Accept only the latest preview. A released result needs explicit confirmation."""
        if not self._final or preview is None or preview is not self._pending:
            raise ValueError("this preview is no longer current")
        if re_release is not self._final.released:
            raise ValueError("confirm re-release only for a previously released result")
        change = Correction(
            question=preview.question,
            old=self.marks[preview.question],
            new=preview.result.marks[preview.question],
            editor=preview.editor,
            reason=preview.reason,
            confirmed_at=datetime.now(UTC),
            re_released=re_release,
        )
        self._final = _Final(preview.result, re_release, self.history + (change,))
        self._pending = None
        return self._final.result


def class_average(attempts: Iterable[Attempt]) -> Fraction | None:
    """Teacher view of one assignment. Each finalised pupil contributes once."""
    ratios = {}
    paper = None
    for attempt in attempts:
        if attempt.result is None:
            continue
        if paper is not None and attempt.paper != paper:
            raise ValueError("use one paper version per class average")
        paper = attempt.paper
        if attempt.pupil_id in ratios:
            raise ValueError("duplicate pupil in the assignment")
        ratios[attempt.pupil_id] = Fraction(attempt.result.total, attempt.result.maximum)
    return sum(ratios.values()) / len(ratios) if ratios else None


def pupil_progress(attempts: Iterable[Attempt], pupil_id: str, key: str) -> TopicScore:
    """Combine only results the pupil can already see, using their original weights."""
    total = TopicScore()
    for attempt in attempts:
        visible = attempt.pupil_result(pupil_id)
        if visible:
            total += visible.result.topic(key)
    return total
