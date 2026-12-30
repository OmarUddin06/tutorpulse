"""Load a curriculum release and check the tags on a marked question."""

from enum import StrEnum
from pathlib import Path
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, PositiveInt, model_validator


RELEASE_FILE = Path(__file__).with_name("1MA1-I2-1.0.0.json")


class Tier(StrEnum):
    FOUNDATION = "Foundation"
    HIGHER = "Higher"


class Record(BaseModel):
    model_config = ConfigDict(
        frozen=True, extra="forbid", str_strip_whitespace=True, str_min_length=1
    )
    catalogue_version: str


class Source(Record):
    qualification_code: Literal["1MA1"]
    specification: str
    spec_issue: PositiveInt
    spec_date: str
    guidance_issue: PositiveInt
    guidance_year: PositiveInt
    owner: str
    compiled_on: str
    spec_url: str
    guidance_url: str
    context_url: str
    spec_sha256: str
    guidance_sha256: str
    spec_pdf_offset: int
    guidance_pdf_offset: int


class Subtopic(Record):
    area_id: str = Field(pattern=r"^[A-Z]{3}$")
    main_topic: str
    subtopic_id: str = Field(pattern=r"^[A-Z]{3}-T\d{2}$")
    subtopic: str


class Reference(Record):
    reference: str = Field(pattern=r"^[NARGPS][1-9]\d?$")
    area_id: str
    tier_scope: Literal["Shared", "Mixed", "Higher only"]
    foundation_page: PositiveInt | None
    higher_page: PositiveInt
    guide_page: PositiveInt
    tagging_note: str


class Skill(Subtopic):
    skill_id: str = Field(pattern=r"^[A-Z]{3}-\d{3}$")
    skill: str
    reference: str
    foundation: bool = Field(strict=True)
    higher: bool = Field(strict=True)
    foundation_page: PositiveInt | None
    higher_page: PositiveInt
    guide_page: PositiveInt

    def eligible(self, tier: Tier) -> bool:
        # A malformed tier must never fall through to Higher.
        return self.foundation if Tier(tier) == Tier.FOUNDATION else self.higher


class Catalogue(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    metadata: Source
    subtopics: tuple[Subtopic, ...] = Field(min_length=1)
    references: tuple[Reference, ...] = Field(min_length=1)
    skills: tuple[Skill, ...] = Field(min_length=1)

    @property
    def version(self) -> str:
        return self.metadata.catalogue_version

    @model_validator(mode="after")
    def check_links(self) -> Self:
        topics = {t.subtopic_id: t for t in self.subtopics}
        refs = {r.reference: r for r in self.references}
        if len(topics) != len(self.subtopics) or len(refs) != len(self.references):
            raise ValueError("duplicate subtopic or reference")
        if len({s.skill_id for s in self.skills}) != len(self.skills):
            raise ValueError("duplicate skill ID")
        rows = (*self.subtopics, *self.references, *self.skills)
        if any(row.catalogue_version != self.version for row in rows):
            raise ValueError("mixed catalogue versions")

        areas = {}
        for topic in self.subtopics:
            name = areas.setdefault(topic.area_id, topic.main_topic)
            if (
                name != topic.main_topic
                or not topic.subtopic_id.startswith(topic.area_id)
            ):
                raise ValueError(f"inconsistent parent for {topic.subtopic_id}")

        # A4, for example, contains shared skills as well as Higher-only ones.
        scopes = {code: set() for code in refs}
        for skill in self.skills:
            topic = topics.get(skill.subtopic_id)
            ref = refs.get(skill.reference)
            if (
                topic is None
                or ref is None
                or skill.area_id != topic.area_id
                or skill.area_id != ref.area_id
                or skill.main_topic != topic.main_topic
                or skill.subtopic != topic.subtopic
                or not skill.skill_id.startswith(skill.area_id)
            ):
                raise ValueError(f"invalid topic or reference for {skill.skill_id}")
            if (
                not skill.higher
                or skill.higher_page != ref.higher_page
                or skill.guide_page != ref.guide_page
                or skill.foundation != (skill.foundation_page is not None)
                or (skill.foundation and skill.foundation_page != ref.foundation_page)
            ):
                raise ValueError(f"inconsistent tier or page for {skill.skill_id}")
            scopes[skill.reference].add(skill.foundation)

        if set(topics) != {s.subtopic_id for s in self.skills}:
            raise ValueError("subtopic without skills")
        expected = {"Mixed": {True, False}, "Shared": {True}, "Higher only": {False}}
        for code, ref in refs.items():
            if (
                scopes[code] != expected[ref.tier_scope]
                or (ref.foundation_page is None) != (ref.tier_scope == "Higher only")
            ):
                raise ValueError(f"inconsistent tier coverage for {code}")
        return self

    def subtopics_for(self, tier: Tier) -> list[Subtopic]:
        eligible = {s.subtopic_id for s in self.skills if s.eligible(tier)}
        return [t for t in self.subtopics if t.subtopic_id in eligible]

    def validate_tags(self, tier: Tier, skill_ids: list[str]) -> list[Skill]:
        """Check the whole selection again when saving, even if search filtered it."""
        if not skill_ids:
            raise ValueError("choose at least one skill")
        if len(skill_ids) != len(set(skill_ids)):
            raise ValueError("duplicate skill on the same question")

        by_id = {s.skill_id: s for s in self.skills}
        chosen = []
        for key in skill_ids:
            if key not in by_id:
                raise ValueError(f"unknown skill {key} in {self.version}")
            if not by_id[key].eligible(tier):
                raise ValueError(f"{key} is unavailable on {tier}")
            chosen.append(by_id[key])
        return chosen


def load_catalogue(path: Path = RELEASE_FILE) -> Catalogue:
    return Catalogue.model_validate_json(path.read_bytes())
