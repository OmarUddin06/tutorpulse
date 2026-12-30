"""Exercise the real migration inside the test suite's rollback transaction."""

from pathlib import Path
from uuid import uuid4

import pytest
from sqlalchemy import text

from app.curriculum.catalogue import Catalogue, Tier, load_catalogue
from app.curriculum.storage import import_catalogue, read_catalogue


pytestmark = pytest.mark.integration
MIGRATION = (
    Path(__file__).resolve().parents[2]
    / "database/migrations/002_create_curriculum.sql"
)


@pytest.fixture
def connection(db_session):
    connection = db_session.connection()
    schema = f"curriculum_test_{uuid4().hex}"
    connection.exec_driver_sql(f"CREATE SCHEMA {schema}")
    connection.exec_driver_sql(f"SET LOCAL search_path TO {schema}")
    connection.exec_driver_sql(MIGRATION.read_text(encoding="utf-8"))
    return connection


def test_round_trip_and_repeat_import(connection):
    original = load_catalogue()
    assert import_catalogue(connection, original)
    assert not import_catalogue(connection, original)
    restored = read_catalogue(connection, original.version)
    assert restored == original
    assert len(restored.subtopics_for(Tier.FOUNDATION)) == 87
    with pytest.raises(ValueError, match="ALG-003"):
        restored.validate_tags(Tier.FOUNDATION, ["ALG-003"])


def test_changed_content_requires_a_new_release(connection):
    original = load_catalogue()
    import_catalogue(connection, original)
    payload = original.model_dump()
    payload["skills"][0]["skill"] = "An amended description"
    with pytest.raises(ValueError, match="different content"):
        import_catalogue(connection, Catalogue.model_validate(payload))

    new_version = "1MA1-I2-test-revision"
    payload["metadata"]["catalogue_version"] = new_version
    for collection in ("subtopics", "references", "skills"):
        for record in payload[collection]:
            record["catalogue_version"] = new_version
    revised = Catalogue.model_validate(payload)
    assert import_catalogue(connection, revised)
    assert read_catalogue(connection, original.version) == original
    assert read_catalogue(connection, new_version) == revised


def test_missing_version_does_not_fall_back_to_current(connection):
    import_catalogue(connection, load_catalogue())
    with pytest.raises(ValueError, match="unknown catalogue"):
        read_catalogue(connection, "missing")


def test_caller_can_roll_back_the_entire_import(connection):
    with connection.begin_nested() as savepoint:
        import_catalogue(connection, load_catalogue())
        savepoint.rollback()
    assert connection.scalar(text("SELECT count(*) FROM curriculum_releases")) == 0
    assert connection.scalar(text("SELECT count(*) FROM curriculum_skills")) == 0
