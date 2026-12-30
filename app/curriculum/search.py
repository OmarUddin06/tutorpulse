"""Match teacher searches within the paper's tier."""

import re
import unicodedata
from functools import lru_cache

from app.curriculum.catalogue import Catalogue, Skill, Tier


# Aliases describe one skill. Attaching IQR to all of S4 would also find the mean.
ALIASES = {
    "NUM-013": "fraction addition subtraction",
    "NUM-017": "bidmas bodmas pemdas",
    "ALG-002": "double brackets foil",
    "ALG-003": "triple brackets",
    "RAT-031": "reverse percentage",
    "RAT-044": "direct inverse proportion",
    "GEO-095": "sohcahtoa",
    "GEO-096": "sohcahtoa",
    "GEO-097": "sohcahtoa",
    "STA-032": "iqr",
}

WORD_FORMS = {
    "adding": "add", "addition": "add", "subtracting": "subtract",
    "subtraction": "subtract", "expanding": "expand", "expansion": "expand",
    "brackets": "bracket", "fractions": "fraction", "percentages": "percentage",
    "factorising": "factorise", "factorisation": "factorise",
    "factoring": "factorise", "factorizing": "factorise",
    "indices": "index", "solving": "solve", "equations": "equation",
    "graphs": "graph", "quadratics": "quadratic", "surds": "surd",
    "angles": "angle", "triangles": "triangle", "ratios": "ratio",
    "trigonometry": "trig", "trigonometric": "trig", "sin": "sine",
    "cos": "cosine", "tan": "tangent", "pi": "π",
}


def _terms(text: str) -> frozenset[str]:
    normal = unicodedata.normalize("NFKC", text).casefold()
    words = re.findall(r"\w+", normal.replace("’", "").replace("'", ""))
    return frozenset(WORD_FORMS.get(word, word) for word in words)


@lru_cache(maxsize=1024)
def _keywords(skill: Skill) -> tuple[frozenset[str], frozenset[str]]:
    specific = _terms(skill.skill) | _terms(ALIASES.get(skill.skill_id, ""))
    return specific, specific | _terms(skill.subtopic) | _terms(skill.main_topic)


def search_skills(
    catalogue: Catalogue,
    tier: Tier,
    query: str = "",
    *,
    subtopic_id: str | None = None,
) -> list[Skill]:
    """Prefer the exact label, then matches in the skill, then the parent topic."""
    candidates = [
        skill for skill in catalogue.skills
        if (subtopic_id is None or skill.subtopic_id == subtopic_id)
        and skill.eligible(tier)
    ]
    query = query.strip()
    if not query:
        return candidates

    # Only a whole query is a code. In x² + y² = r² the r² is mathematical text.
    if re.fullmatch(r"[NARGPS][0-9]+", query, re.IGNORECASE):
        return [s for s in candidates if s.reference == query.upper()]
    if re.fullmatch(r"[A-Z]{3}[- ]?[0-9]{3}", query, re.IGNORECASE):
        key = query.upper().replace("-", "").replace(" ", "")
        return [s for s in candidates if s.skill_id.replace("-", "") == key]

    terms = _terms(query)
    if not terms:
        return []
    exact, direct, related = [], [], []
    for skill in candidates:
        specific, all_terms = _keywords(skill)
        if query.casefold() == skill.skill.casefold():
            exact.append(skill)
        elif terms <= specific:
            direct.append(skill)
        # "Direct and inverse proportion" is one subtopic. A search for just
        # one relationship should not return a skill about the other.
        elif terms <= all_terms and (terms & {"direct", "inverse"}) <= specific:
            related.append(skill)
    return exact + direct + related
