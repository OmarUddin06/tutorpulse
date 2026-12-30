# GCSE Maths curriculum

A teacher can set a two-bracket expansion on either tier. Expanding three
brackets belongs to Higher. Pearson lists both under A4, so a paper needs to
store the specific skills the teacher chose.

## Try it in VS Code

Run these commands from the TutorPulse folder in PowerShell. The preview reads
the bundled catalogue and needs no database or prediction model.

```powershell
.\.venv\Scripts\python.exe -m app.curriculum
.\.venv\Scripts\python.exe -m app.curriculum search Foundation "adding fractions"
.\.venv\Scripts\python.exe -m app.curriculum search Higher "IQR"
.\.venv\Scripts\python.exe -m app.curriculum check Foundation ALG-011 NUM-013
```

The last command checks one question where a pupil substitutes a fraction into
an expression and adds another fraction. Saving both skill IDs keeps both
links. The question still has a single mark total.

Try a Higher-only skill alongside an eligible one.

```powershell
.\.venv\Scripts\python.exe -m app.curriculum check Foundation ALG-002 ALG-003
```

This command should fail and name ALG-003. Changing the tier to Higher should
accept both IDs. A paper editor will need to repeat the same check against its
own tier and catalogue version when saving.

## How the catalogue works

[The release file](../app/curriculum/1MA1-I2-1.0.0.json) contains the skill
labels, main topics, subtopics, source codes and printed page numbers. The
TutorPulse release number is separate from Pearson's specification issue.

| Tier | Main topics | Eligible subtopics | Eligible skills |
| --- | ---: | ---: | ---: |
| Foundation | 6 | 87 | 309 |
| Higher | 6 | 99 | 416 |

Higher includes the shared skills. The subtopic list comes from the eligible
skills, so a Foundation teacher does not get a menu full of empty categories.

- [Catalogue rules](../app/curriculum/catalogue.py) check relationships and tier flags when reading a release. The same code checks a question's tags as a group.
- [Search](../app/curriculum/search.py) recognises a whole code such as A4 or a specific ID such as ALG-002. Shortcuts like IQR belong to the individual skill. Page references and formulae keep their original text.
- [Database import](../app/curriculum/storage.py) stores separate releases. A repeat import checks the saved content and refuses changes under an existing version.

For a new version, keep the ID of any skill that still means the same thing.
Give new concepts new IDs. Keep the old release available to earlier papers.
The original prototype's topic totals cannot tell us which individual
questions a pupil answered, so they stay in the original tables.

## Optional PostgreSQL setup

The [second migration](../database/migrations/002_create_curriculum.sql) adds
five tables for releases, subject areas, subtopics, Pearson references and
skills. It can run on an empty database or alongside the prototype. Apply it
once per development database. Use the same connection settings for psql and
TutorPulse. This example assumes a **local development database** called
`tutorpulse` on port 5432.

```powershell
psql -h localhost -p 5432 -U postgres -d tutorpulse -1 -v ON_ERROR_STOP=1 -f database/migrations/002_create_curriculum.sql
.\.venv\Scripts\python.exe -m app.curriculum install --database tutorpulse
```

The install command uses the existing TutorPulse database configuration.
The name following `--database` is a check against the connected database.
It does not pick a connection. Read-only demo mode blocks installation.

## Tests

```powershell
.\.venv\Scripts\python.exe -m pytest -q tests/test_curriculum.py
```

With a separate PostgreSQL test database configured in `.env.test`, run
the migration and import checks too. The tests use a temporary schema
inside a transaction that rolls back.

```powershell
.\.venv\Scripts\python.exe -m pytest -q tests/integration/test_curriculum.py
```

The next database test will save and reopen a versioned paper. It should
recover the same skill IDs on each question, even after a later catalogue
release changes a label. Paper storage, marking and the teacher interface
are still to come.

## Sources

Pearson Edexcel [GCSE Mathematics 1MA1, Issue 2](https://qualifications.pearson.com/content/dam/pdf/GCSE/mathematics/2015/specification-and-sample-assesment/gcse-maths-2015-specification.pdf),
printed pages 5–20, and [Teaching Guidance, Issue 4](https://qualifications.pearson.com/content/dam/pdf/GCSE/mathematics/2015/teaching-and-learning-materials/GCSE-9-1-Mathematics-Teaching-Guidance-Issue-4.pdf)
provide the content references and guidance on tier boundaries.
TutorPulse groups the content into assessable skills. The number of skills
does not indicate how often a topic appears in exams.

One point to review is N10. The specification places standalone recurring
decimal conversion on Higher. The guidance on printed page 24 also gives
simple examples for Foundation. This release uses Higher for standalone
conversion. Compare the task being assessed with those examples before
revising the tag.
