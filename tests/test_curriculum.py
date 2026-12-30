"""A teacher should get the same tier rules when searching and saving a question."""

import pytest
from pydantic import ValidationError

from app.curriculum.catalogue import Catalogue, Tier, load_catalogue
from app.curriculum.search import search_skills


@pytest.fixture(scope="module")
def catalogue() -> Catalogue:
    return load_catalogue()


def test_released_catalogue_counts(catalogue):
    assert catalogue.version == "1MA1-I2-1.0.0"
    assert len(catalogue.references) == 97
    assert len(catalogue.skills) == 416
    assert len(catalogue.subtopics) == 99
    assert len({s.area_id for s in catalogue.subtopics}) == 6
    assert sum(s.foundation for s in catalogue.skills) == 309
    assert len({s.reference for s in catalogue.skills if s.foundation}) == 86


def test_same_pearson_code_different_tier(catalogue):
    (shared,) = catalogue.validate_tags(Tier.FOUNDATION, ["ALG-002"])
    (higher,) = catalogue.validate_tags(Tier.HIGHER, ["ALG-003"])
    assert shared.reference == higher.reference == "A4"
    with pytest.raises(ValueError, match="ALG-003"):
        catalogue.validate_tags(Tier.FOUNDATION, ["ALG-002", "ALG-003"])


def test_two_tags_preserve_the_teachers_choice(catalogue):
    tags = ["ALG-011", "NUM-013"]
    selected = catalogue.validate_tags(Tier.FOUNDATION, tags)
    assert [s.skill_id for s in selected] == tags


@pytest.mark.parametrize("ids, error", [
    ([], "at least one"),
    (["ALG-002", "ALG-002"], "duplicate"),
    (["ALG-999"], "unknown"),
    (["A4"], "unknown"),
])
def test_reject_invalid_question_tags(catalogue, ids, error):
    with pytest.raises(ValueError, match=error):
        catalogue.validate_tags(Tier.HIGHER, ids)


@pytest.mark.parametrize("tier, count", [(Tier.FOUNDATION, 87), (Tier.HIGHER, 99)])
def test_subtopic_menu_contains_only_eligible_choices(catalogue, tier, count):
    menu = catalogue.subtopics_for(tier)
    assert len(menu) == count
    assert {t.subtopic_id for t in menu} == {
        s.subtopic_id for s in search_skills(catalogue, tier, "")
    }


@pytest.mark.parametrize("query, expected", [
    ("IQR", "STA-032"),
    ("capture recapture", "STA-004"),
    ("triple brackets", "ALG-003"),
    ("quadratic formula", "ALG-006"),
])
def test_higher_only_search_terms(catalogue, query, expected):
    assert search_skills(catalogue, Tier.FOUNDATION, query) == []
    assert [s.skill_id for s in search_skills(catalogue, Tier.HIGHER, query)] == [expected]


@pytest.mark.parametrize("query, expected", [
    ("adding fractions", "NUM-013"),
    ("fraction addition", "NUM-013"),
    ("reverse percentage", "RAT-031"),
    ("double brackets", "ALG-002"),
    ("alg002", "ALG-002"),
    ("ALG-002", "ALG-002"),
])
def test_teacher_searches(catalogue, query, expected):
    assert search_skills(catalogue, Tier.FOUNDATION, query)[0].skill_id == expected


def test_trigonometry_mnemonic_excludes_pythagoras(catalogue):
    matches = search_skills(catalogue, Tier.FOUNDATION, "SOHCAHTOA")
    assert {s.skill_id for s in matches} == {"GEO-095", "GEO-096", "GEO-097"}


def test_reference_lookup_keeps_paper_tier(catalogue):
    assert len(search_skills(catalogue, Tier.FOUNDATION, "a4")) == 8
    assert len(search_skills(catalogue, Tier.HIGHER, "a4")) == 14


def test_unknown_tier_cannot_default_to_higher(catalogue):
    with pytest.raises(ValueError):
        catalogue.validate_tags("Unspecified", ["ALG-003"])


def test_subtopic_filter_does_not_leak_other_algebra_skills(catalogue):
    matches = search_skills(catalogue, Tier.FOUNDATION, "A4", subtopic_id="ALG-T04")
    assert {s.skill_id for s in matches} == {"ALG-023", "ALG-024"}


def test_proportion_search_distinguishes_two_skills_in_one_subtopic(catalogue):
    direct = search_skills(catalogue, Tier.FOUNDATION, "direct proportion")
    inverse = search_skills(catalogue, Tier.FOUNDATION, "inverse proportion")
    assert "RAT-034" not in {s.skill_id for s in direct}
    assert "RAT-033" not in {s.skill_id for s in inverse}
    assert direct[0].skill_id == "RAT-033"
    assert inverse[0].skill_id == "RAT-034"


def test_all_skill_labels_are_searchable_including_superscripts(catalogue):
    for skill in catalogue.skills:
        matches = search_skills(catalogue, Tier.HIGHER, skill.skill)
        assert matches and matches[0] == skill, skill.skill_id


@pytest.mark.parametrize("field, value", [
    ("catalogue_version", "wrong-release"),
    ("subtopic_id", "ALG-T01"),
    ("reference", "N99"),
    ("foundation", False),
    ("higher", False),
    ("higher_page", 500),
])
def test_invalid_release_is_rejected(catalogue, field, value):
    payload = catalogue.model_dump()
    payload["skills"][0][field] = value
    with pytest.raises(ValidationError):
        Catalogue.model_validate(payload)


def test_duplicate_ids_are_rejected(catalogue):
    payload = catalogue.model_dump()
    payload["skills"][1]["skill_id"] = payload["skills"][0]["skill_id"]
    with pytest.raises(ValidationError, match="duplicate"):
        Catalogue.model_validate(payload)
