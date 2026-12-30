"""Import a release in the caller's transaction without changing an older release."""

from sqlalchemy import text
from sqlalchemy.engine import Connection

from app.curriculum.catalogue import Catalogue


def import_catalogue(connection: Connection, catalogue: Catalogue) -> bool:
    """Return False for an identical repeat. A changed catalogue needs a new version."""
    created = connection.execute(
        text("""
            INSERT INTO curriculum_releases (catalogue_version, metadata)
            VALUES (:version, CAST(:metadata AS jsonb))
            ON CONFLICT (catalogue_version) DO NOTHING
            RETURNING catalogue_version
        """),
        {"version": catalogue.version, "metadata": catalogue.metadata.model_dump_json()},
    ).scalar_one_or_none()

    if created is None:
        if read_catalogue(connection, catalogue.version) != catalogue:
            raise ValueError(f"{catalogue.version} already exists with different content")
        return False

    areas = {t.area_id: t.main_topic for t in catalogue.subtopics}
    connection.execute(
        text("""
            INSERT INTO curriculum_areas (catalogue_version, area_id, main_topic)
            VALUES (:version, :area_id, :name)
        """),
        [{"version": catalogue.version, "area_id": key, "name": name}
         for key, name in areas.items()],
    )
    # Display order is independent of the stable IDs used by questions.
    connection.execute(
        text("""
            INSERT INTO curriculum_subtopics
                (catalogue_version, area_id, subtopic_id, subtopic, position)
            VALUES (:catalogue_version, :area_id, :subtopic_id, :subtopic, :position)
        """),
        [dict(t.model_dump(), position=i) for i, t in enumerate(catalogue.subtopics, 1)],
    )
    connection.execute(
        text("""
            INSERT INTO curriculum_references
                (catalogue_version, area_id, reference, tier_scope, foundation_page,
                 higher_page, guide_page, tagging_note, position)
            VALUES (:catalogue_version, :area_id, :reference, :tier_scope,
                    :foundation_page, :higher_page, :guide_page, :tagging_note, :position)
        """),
        [dict(r.model_dump(), position=i) for i, r in enumerate(catalogue.references, 1)],
    )
    connection.execute(
        text("""
            INSERT INTO curriculum_skills
                (catalogue_version, skill_id, subtopic_id, reference, skill, foundation, position)
            VALUES (:catalogue_version, :skill_id, :subtopic_id, :reference,
                    :skill, :foundation, :position)
        """),
        [dict(s.model_dump(), position=i) for i, s in enumerate(catalogue.skills, 1)],
    )
    return True


def read_catalogue(connection: Connection, version: str) -> Catalogue:
    """Rebuild the same catalogue from its versioned rows and verify the links."""
    params = {"version": version}
    metadata = connection.execute(
        text("SELECT metadata FROM curriculum_releases WHERE catalogue_version = :version"),
        params,
    ).scalar_one_or_none()
    if metadata is None:
        raise ValueError(f"unknown catalogue version {version}")

    subtopics = connection.execute(
        text("""
            SELECT catalogue_version, area_id, main_topic, subtopic_id, subtopic
            FROM curriculum_subtopics
            JOIN curriculum_areas USING (catalogue_version, area_id)
            WHERE catalogue_version = :version
            ORDER BY position
        """),
        params,
    ).mappings().all()
    references = connection.execute(
        text("""
            SELECT catalogue_version, area_id, reference, tier_scope, foundation_page,
                   higher_page, guide_page, tagging_note
            FROM curriculum_references
            WHERE catalogue_version = :version
            ORDER BY position
        """),
        params,
    ).mappings().all()
    skills = connection.execute(
        text("""
            SELECT s.catalogue_version, s.skill_id, t.area_id, a.main_topic,
                   t.subtopic_id, t.subtopic, s.skill, s.foundation, TRUE AS higher,
                   s.reference, CASE WHEN s.foundation THEN r.foundation_page END AS foundation_page,
                   r.higher_page, r.guide_page
            FROM curriculum_skills s
            JOIN curriculum_subtopics t USING (catalogue_version, subtopic_id)
            JOIN curriculum_areas a USING (catalogue_version, area_id)
            JOIN curriculum_references r USING (catalogue_version, reference)
            WHERE s.catalogue_version = :version
            ORDER BY s.position
        """),
        params,
    ).mappings().all()
    return Catalogue(metadata=metadata, subtopics=subtopics, references=references, skills=skills)
