"""Check the worked answers against the catalogue before building the Stage 15 scorer."""

import json
from fractions import Fraction
from pathlib import Path

import pytest

from app.curriculum.catalogue import Tier, load_catalogue

EXAMPLES = json.loads(
    (Path(__file__).parent / "fixtures" / "topic_scoring.json").read_text(encoding="utf-8")
)


@pytest.fixture(scope="module")
def catalogue():
    release = load_catalogue()
    assert release.version == EXAMPLES["catalogue_version"]
    return release


def check_answers(catalogue, paper, marks, expected):
    # Cross-check the hand calculations by allocating earned and available
    # marks directly. This avoids rounding each question to a percentage.
    assert marks.keys() == paper.keys()
    for method in ("weighted", "marks_only"):
        earned = {key: Fraction(0) for key in expected}
        available = earned.copy()
        for number, question in paper.items():
            assert 0 <= marks[number] <= question["max"]
            skills = catalogue.validate_tags(Tier(EXAMPLES["tier"]), question["skills"])
            multiplier = Fraction(EXAMPLES["multipliers"][question["difficulty"]])
            share = (multiplier if method == "weighted" else Fraction(1)) / len(skills)
            for skill in skills:
                for key in (skill.subtopic_id, skill.area_id):
                    if key in expected:
                        earned[key] += marks[number] * share
                        available[key] += question["max"] * share

        for key, answer in expected.items():
            if answer is None:
                assert available[key] == 0, (method, key)
            else:
                assert available[key] > 0, (method, key)
                assert earned[key] / available[key] == Fraction(answer[method]), (method, key)


@pytest.mark.parametrize("case", EXAMPLES["cases"], ids=lambda case: case["id"])
def test_worked_scores(catalogue, case):
    paper = EXAMPLES["papers"][case["paper"]]
    check_answers(catalogue, paper, case["marks"], case["expected"])


def test_corrected_mark_replaces_original_in_the_calculation(catalogue):
    case = next(c for c in EXAMPLES["cases"] if c["id"] == "shared_original")
    change = case["correction"]
    number = change["question"]
    assert case["marks"][number] == change["old"]
    revised = {**case["marks"], number: change["new"]}
    check_answers(catalogue, EXAMPLES["papers"][case["paper"]], revised, change["expected"])
