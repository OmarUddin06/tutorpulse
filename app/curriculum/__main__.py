"""Preview the local catalogue, check tags or explicitly import a release."""

import argparse
from pathlib import Path

from app.curriculum.catalogue import RELEASE_FILE, Catalogue, Tier, load_catalogue
from app.curriculum.search import search_skills


def preview(catalogue: Catalogue) -> None:
    print(f"TutorPulse | {catalogue.version}")
    for tier in Tier:
        topics = catalogue.subtopics_for(tier)
        skills = search_skills(catalogue, tier)
        print(f"{tier}: {len(topics)} subtopics, {len(skills)} skills")

    print("\nWhich brackets can I use on a Foundation paper?")
    for skill in search_skills(catalogue, Tier.HIGHER, "expand brackets"):
        label = "Both tiers" if skill.foundation else "Higher only"
        print(f"{skill.skill_id}  {label:11}  {skill.skill}")


def install(catalogue: Catalogue, database: str) -> None:
    # Keep preview and tag checks usable without database credentials.
    from sqlalchemy import text

    from app.config import settings
    from app.database import engine
    from app.curriculum.storage import import_catalogue

    if settings.demo_read_only:
        raise ValueError("the demo database is read-only")
    with engine.begin() as connection:
        if connection.scalar(text("SELECT current_database()")) != database:
            raise ValueError("the connected database does not match the requested name")
        added = import_catalogue(connection, catalogue)
    print(f"{catalogue.version}: {'imported' if added else 'already present'}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--file", type=Path, default=RELEASE_FILE)
    commands = parser.add_subparsers(dest="command")
    search = commands.add_parser("search", help="find skills on a paper tier")
    check = commands.add_parser("check", help="check one question's skill IDs")
    for command in (search, check):
        command.add_argument("tier", type=str.title, choices=list(Tier))
    search.add_argument("query")
    check.add_argument("skill_ids", nargs="+")
    store = commands.add_parser("install", help="load a release into the configured database")
    store.add_argument("--database", required=True, help="expected database name")
    args = parser.parse_args()

    try:
        catalogue = load_catalogue(args.file)
        if args.command == "install":
            install(catalogue, args.database)
        elif args.command == "search":
            skills = search_skills(catalogue, Tier(args.tier), args.query)
            for skill in skills:
                print(f"{skill.skill_id}  {skill.reference:4}  {skill.skill}")
            if not skills:
                print(f"No matching skills on {args.tier}.")
        elif args.command == "check":
            skills = catalogue.validate_tags(Tier(args.tier), args.skill_ids)
            print(f"Valid on {args.tier}: " + ", ".join(s.skill_id for s in skills))
        else:
            preview(catalogue)
    except (ValueError, OSError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
