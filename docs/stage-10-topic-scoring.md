# How a mark contributes to a topic score

Steps 10.4 and 10.5 · `topic-score-v2` · Fictional Foundation examples

A teacher enters 3/4 for an Algebra question. The pupil has 75% for that
question. If the question is the only evidence for Algebra, the topic score
is 75% at any difficulty. Difficulty changes how much a question counts
when combining results. It never awards bonus marks.

## Who chooses the difficulty?

The teacher or tutor selects a level for each separately marked question or
part before publishing the paper. Use the method the question requires at
the intended tier, regardless of the marks pupils later receive.

| Level | How to choose | Multiplier |
| --- | --- | ---: |
| Easy | A familiar method is clear from the question. | 1.00 |
| Medium | The pupil links several familiar steps. | 1.25 |
| Hard | The pupil has to choose and combine methods. | 1.50 |

The maximum mark already gives a longer question more influence. These
provisional multipliers limit the extra influence of difficulty to 50% for
the same maximum and tags. Teachers may disagree on difficulty. Comparing
the same marks with every multiplier set to 1 shows the effect of that
choice. These weights are TutorPulse design choices. Their educational
value has not been established.

Keep the difficulty, maximum, skill IDs and scoring rule with the published
paper version. Each attempt must point to that version and its curriculum
release. A later edit must leave earlier attempts reproducible.

## Calculation

1. Divide the earned mark by the maximum and multiply by 100.
2. Multiply the maximum mark by the difficulty multiplier. Divide the weight
   equally between distinct subtopics. Within each subtopic, divide its share
   equally between the selected skills. Reject a repeated skill ID.
3. For a topic, sum each contributing question percentage times its share
   of the weight. Divide by the sum of the corresponding weights.

A topic with no contributing weight shows **Not yet assessed**. A recorded
zero on an assessed question is evidence. Keep exact values through the
calculation. Round only for display, half up to two decimal places. For example,
1/32 is exactly 3.125% and displays as 3.13%.

For a separately marked part, use that part once. Never add its parent
question total as another mark. For an area such as Algebra, combine the
original contributions of its skills. Averaging already displayed subtopic
percentages would discard the weights.

## Why subtopics get an equal share

Consider a six-mark Easy question tagged with three skills.

| Subtopic | Skill | Share | Weight |
| --- | --- | ---: | ---: |
| Expressions | ALG-001 · Collect like terms | 25% | 1.5 |
| Expressions | ALG-015 · Expand a single bracket | 25% | 1.5 |
| Fractions | NUM-013 · Add or subtract fractions | 50% | 3 |

Both subtopics receive a weight of three and one assessed question. A pupil
who scores 4/6 gets 66.67% on both. The paper still has only six marks.
Adding detail to Expressions should not dilute the evidence for Fractions.

The earlier `topic-score-v1` divided weight equally among skill IDs. Replay
that rule only when the paper specifies it. With the three tags above it
would give Expressions four units and Fractions two. On a paper with one
skill per subtopic, both versions give the same answers.

## Worked example

The [curriculum](stage-10-curriculum.md) groups Expressions and Substitution
under Algebra. Fractions is a subtopic of Number. The examples use release
`1MA1-I2-1.0.0`.

| Question | Mark | Difficulty | Skills | Percentage | Weight per skill |
| --- | ---: | --- | --- | ---: | ---: |
| Q1 | 3/4 | Easy | ALG-002 · Expand two brackets | 75% | 4 × 1 ÷ 1 = 4 |
| Q2 | 2/4 | Hard | ALG-011 · Substitution and NUM-013 · Adding or subtracting fractions | 50% | 4 × 1.5 ÷ 2 = 3 |

On the one-question paper, Algebra is 75% and Fractions is unassessed.
On the two-question paper, the pupil earned 5/8 (62.5%) overall. Q2 supplies
50% to both linked skills. Each receives half of Q2's weight. The skill
links do not indicate which specific part of the pupil's method went wrong.

| Result | Calculation | With difficulty | Marks only |
| --- | --- | ---: | ---: |
| Algebra | (75 × 4 + 50 × 3) ÷ 7 | 64.29% | (75 × 4 + 50 × 2) ÷ 6 = 66.67% |
| Fractions | (50 × 3) ÷ 3 | 50% | 50% |

Q2 has the lower percentage, so giving it more weight reduces the Algebra
score by 2.38 percentage points. Expressions stays at 75% and Substitution
at 50%. The Fractions score comes from one question.

### Correct Q2 from 2/4 to 4/4

Use the replacement mark once. The attempt now totals 7/8 (87.5%).

| Result | Calculation | With difficulty | Marks only |
| --- | --- | ---: | ---: |
| Algebra | (75 × 4 + 100 × 3) ÷ 7 | 85.71% | (75 × 4 + 100 × 2) ÷ 6 = 83.33% |
| Fractions | (100 × 3) ÷ 3 | 100% | 100% |

Substitution becomes 100%. Expressions stays at 75%. This time the harder
question raises the Algebra score. There is still one attempt with two
questions. Keep the old mark, new mark, editor, time and reason in a
correction record. Saving the history and mark should succeed or fail
together. The in-memory checks cover recalculation. Database transactions
and simultaneous edits will be tested when the storage layer is connected.

## Marking and visibility

| Entry | Teacher action | Effect |
| --- | --- | --- |
| Blank | Leave the field pending or clear an entry. | Keep the draft. List missing question numbers and block finalisation. |
| Zero | Enter 0 for an attempted answer. | Keep the full available weight and award zero. |
| Not attempted | Choose the separate skipped option. | Count zero with full weight. Record a skip on each affected subtopic once. |
| Absent | Set attendance once for the paper. | Disable mark entry. Exclude the attempt from topic scores and class averages. |

Accept whole marks from zero to the maximum. If all the questions for a
topic were skipped, show **0% – All questions skipped**. Where there is a
mix, show the score and the number skipped out of the questions assessed.
A teacher can clear an absence for a later sitting. Changing attendance
cannot discard entered marks. A class with 4/5, 3/5 and an absence averages
70%. With no finalised results there is no average.

An authorised teacher will be able to preview a correction with a reason.
The old release stays visible until the teacher explicitly confirms the
correction and re-releases it. Cancelling a preview leaves the current
result alone. A correction before the first release stays private.
Pupil summaries use only their own released attempts. After re-release
the pupil gets an updated indicator. The reason and editor stay in the
teacher's history.

The [marking rules](../app/marking.py) work on one attempt in memory.
Use `save_draft()` and `Attempt.resume(draft)` to keep a snapshot of entered
marks and attendance. `attempt.missing` lists blanks in paper order so a
teacher can jump to the first one.
The [score calculation](../app/topic_scoring.py) uses exact fractions.
Connecting a signed-in teacher, saving drafts and history to PostgreSQL,
and building the website are separate steps.

## Other checks

- The seven-mark database example is a separate paper. Q1 is still 3/4.
  Q2 is 2/3 and each of its two tags gets 3 × 1.5 ÷ 2 = 2.25.
  Algebra is (3 + 2 × 0.75) ÷ (4 + 3 × 0.75) = 72%. Marks alone give
  4 ÷ 5.5 = 72.73%. Fractions is exactly 2/3 before display.
- Changing only Q2's difficulty to Medium in a separate eight-mark example
  gives it weight 2.5 per tag. Algebra is (75 × 4 + 50 × 2.5) ÷ 6.5 = 65.38%.
- Two 50% answers must still give 50%. Zero marks must give 0% and full
  marks must give 100% for each assessed topic.

## Reuse the examples

The [example data](../tests/fixtures/topic_scoring.json) stores hand-worked
answers as exact fractions of one. A null answer means no evidence.
The [score checks](../tests/test_topic_scoring_examples.py) compare the code
with those fixed answers. The [marking checks](../tests/test_marking.py)
exercise drafts, absence, corrections, release and pupil summaries.
Run both from the project root.

```powershell
.\.venv\Scripts\python.exe -m pytest -q tests/test_topic_scoring_examples.py tests/test_marking.py
```

In Stage 15, run the same inputs through the API and compare its responses
with the saved answers. Keep the examples independent of the implementation.
