"""Calculate progress from marked parts on a fixed paper and catalogue version."""

from collections import Counter, defaultdict
from collections.abc import Mapping
from dataclasses import dataclass, field
from enum import Enum
from fractions import Fraction
from types import MappingProxyType

from app.curriculum.catalogue import Catalogue, Skill, Tier


class MarkStatus(Enum):
    SKIPPED = "not_attempted"


SKIPPED = MarkStatus.SKIPPED
Mark = int | MarkStatus
MULTIPLIERS = MappingProxyType({
    "Easy": Fraction(1), "Medium": Fraction(5, 4), "Hard": Fraction(3, 2)
})
CURRENT_RULE = "topic-score-v2"


def percentage(ratio: Fraction) -> str:
    """Round half up to a hundredth of a percentage point, once, for display."""
    units, remainder = divmod(ratio.numerator * 10_000, ratio.denominator)
    if 2 * remainder >= ratio.denominator:
        units += 1
    whole, decimals = divmod(units, 100)
    return f"{whole}.{decimals:02d}".rstrip("0").rstrip(".") + "%"


@dataclass(frozen=True)
class Question:
    """One marked question or part. Its parent total is never a second input."""

    number: str
    maximum: int
    difficulty: str
    skill_ids: tuple[str, ...]

    def __post_init__(self):
        if not self.number.strip() or self.number != self.number.strip():
            raise ValueError("invalid question number")
        if type(self.maximum) is not int or self.maximum <= 0:
            raise ValueError("maximum must be a positive whole number")
        if self.difficulty not in MULTIPLIERS:
            raise ValueError("unknown difficulty")
        object.__setattr__(self, "skill_ids", tuple(self.skill_ids))

    def check_mark(self, mark: Mark) -> None:
        if mark is SKIPPED:
            return
        # bool is an int subclass. A checkbox must never award a mark.
        if type(mark) is not int or not 0 <= mark <= self.maximum:
            raise ValueError(f"{self.number} needs a whole mark from 0 to {self.maximum}")


@dataclass(frozen=True)
class Paper:
    version: str
    catalogue: Catalogue = field(repr=False)
    tier: Tier
    questions: tuple[Question, ...]
    rule: str = CURRENT_RULE
    _skills: Mapping[str, tuple[Skill, ...]] = field(init=False, repr=False, compare=False)

    def __post_init__(self):
        if self.rule not in ("topic-score-v1", CURRENT_RULE):
            raise ValueError("unknown scoring rule")
        object.__setattr__(self, "questions", tuple(self.questions))
        if not self.version.strip() or not self.questions:
            raise ValueError("a paper needs a version and at least one marked part")
        tags = {}
        for q in self.questions:
            if q.number in tags:
                raise ValueError(f"duplicate question {q.number}")
            tags[q.number] = tuple(self.catalogue.validate_tags(self.tier, list(q.skill_ids)))
        object.__setattr__(self, "_skills", MappingProxyType(tags))

    def question(self, number: str) -> Question:
        for question in self.questions:
            if question.number == number:
                return question
        raise ValueError(f"unknown question {number}")

    def shares(self, number: str) -> dict[str, Fraction]:
        """Allocate one question once at each level of the curriculum."""
        skills = self._skills[number]
        counts = Counter(skill.subtopic_id for skill in skills)
        shares = defaultdict(Fraction)
        for skill in skills:
            if self.rule == "topic-score-v1":
                share = Fraction(1, len(skills))
            else:
                share = Fraction(1, len(counts) * counts[skill.subtopic_id])
            for key in (skill.skill_id, skill.subtopic_id, skill.area_id):
                shares[key] += share
        return dict(shares)


@dataclass(frozen=True)
class TopicScore:
    earned: Fraction = Fraction(0)
    available: Fraction = Fraction(0)
    questions: int = 0
    skipped: int = 0

    @property
    def ratio(self) -> Fraction | None:
        return self.earned / self.available if self.available else None

    @property
    def label(self) -> str:
        if self.ratio is None:
            return "Not yet assessed"
        if self.skipped == self.questions:
            return "0% – All questions skipped"
        return percentage(self.ratio)

    def __add__(self, other: "TopicScore") -> "TopicScore":
        return TopicScore(
            self.earned + other.earned,
            self.available + other.available,
            self.questions + other.questions,
            self.skipped + other.skipped,
        )


@dataclass(frozen=True)
class Result:
    marks: Mapping[str, Mark]
    total: int
    maximum: int
    topics: Mapping[str, TopicScore]

    def topic(self, key: str) -> TopicScore:
        return self.topics.get(key, TopicScore())


def calculate(paper: Paper, marks: Mapping[str, Mark], *, marks_only: bool = False) -> Result:
    """Score a complete attempt. The comparison keeps the same topic allocations."""
    if set(marks) != {q.number for q in paper.questions}:
        raise ValueError("marks must match the paper's questions")
    topics = defaultdict(TopicScore)
    total = maximum = 0
    for q in paper.questions:
        mark = marks[q.number]
        q.check_mark(mark)
        points = 0 if mark is SKIPPED else mark
        total += points
        maximum += q.maximum
        factor = 1 if marks_only else MULTIPLIERS[q.difficulty]
        # Combine shares before counting so two skills in one subtopic
        # contribute one assessed question to that subtopic.
        for key, share in paper.shares(q.number).items():
            weight = share * factor
            topics[key] += TopicScore(
                points * weight, q.maximum * weight, 1, int(mark is SKIPPED)
            )
    return Result(
        MappingProxyType(dict(marks)), total, maximum, MappingProxyType(dict(topics))
    )
