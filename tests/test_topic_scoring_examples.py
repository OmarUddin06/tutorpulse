"""Compare the example answers to the scorer without deriving them from its code."""

import json
from fractions import Fraction
from pathlib import Path

import pytest

from app.curriculum.catalogue import Tier, load_catalogue
from app.topic_scoring import CURRENT_RULE, MULTIPLIERS, Paper, Question, calculate

EXAMPLES = json.loads(
    (Path(__file__).parent / "fixtures" / "topic_scoring.json").read_text(encoding="utf-8")
)


@pytest.fixture(scope="module")
def catalogue():
    release = load_catalogue()
    assert release.version == EXAMPLES["catalogue_version"]
    assert EXAMPLES["rule"] == CURRENT_RULE
    assert {k: Fraction(v) for k, v in EXAMPLES["multipliers"].items()} == MULTIPLIERS
    return release


def example_paper(catalogue, case):
    items = EXAMPLES["papers"][case["paper"]]
    questions = tuple(
        Question(number, q["max"], q["difficulty"], tuple(q["skills"]))
        for number, q in items.items()
    )
    return Paper(case["paper"], catalogue, Tier(EXAMPLES["tier"]), questions)


def check_answers(paper, marks, expected):
    for method in ("weighted", "marks_only"):
        result = calculate(paper, marks, marks_only=method == "marks_only")
        assert result.total == sum(marks.values())
        assert result.maximum == sum(q.maximum for q in paper.questions)
        for key, answer in expected.items():
            ratio = None if answer is None else Fraction(answer[method])
            assert result.topic(key).ratio == ratio, (method, key)


@pytest.mark.parametrize("case", EXAMPLES["cases"], ids=lambda case: case["id"])
def test_worked_scores(catalogue, case):
    paper = example_paper(catalogue, case)
    check_answers(paper, case["marks"], case["expected"])


def test_corrected_mark_replaces_original_in_the_calculation(catalogue):
    case = next(c for c in EXAMPLES["cases"] if c["id"] == "shared_original")
    change = case["correction"]
    number = change["question"]
    assert case["marks"][number] == change["old"]
    revised = {**case["marks"], number: change["new"]}
    check_answers(example_paper(catalogue, case), revised, change["expected"])
