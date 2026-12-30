-- Every key includes the release so a new edition can reuse a skill ID.
-- Run the file in one transaction (psql -1). The old topics table stays intact.

CREATE TABLE curriculum_releases (
    catalogue_version TEXT PRIMARY KEY,
    metadata JSONB NOT NULL,
    CHECK (metadata ? 'catalogue_version'
           AND metadata->>'catalogue_version' = catalogue_version)
);

CREATE TABLE curriculum_areas (
    catalogue_version TEXT REFERENCES curriculum_releases,
    area_id TEXT,
    main_topic TEXT NOT NULL,
    PRIMARY KEY (catalogue_version, area_id),
    UNIQUE (catalogue_version, main_topic)
);

CREATE TABLE curriculum_subtopics (
    catalogue_version TEXT,
    area_id TEXT NOT NULL,
    subtopic_id TEXT,
    subtopic TEXT NOT NULL,
    position INTEGER NOT NULL CHECK (position > 0),
    PRIMARY KEY (catalogue_version, subtopic_id),
    FOREIGN KEY (catalogue_version, area_id) REFERENCES curriculum_areas,
    UNIQUE (catalogue_version, area_id, subtopic),
    UNIQUE (catalogue_version, position)
);

CREATE TABLE curriculum_references (
    catalogue_version TEXT,
    area_id TEXT NOT NULL,
    reference TEXT,
    tier_scope TEXT NOT NULL CHECK (tier_scope IN ('Shared', 'Mixed', 'Higher only')),
    foundation_page INTEGER CHECK (foundation_page > 0),
    higher_page INTEGER NOT NULL CHECK (higher_page > 0),
    guide_page INTEGER NOT NULL CHECK (guide_page > 0),
    tagging_note TEXT NOT NULL,
    position INTEGER NOT NULL CHECK (position > 0),
    PRIMARY KEY (catalogue_version, reference),
    FOREIGN KEY (catalogue_version, area_id) REFERENCES curriculum_areas,
    UNIQUE (catalogue_version, position),
    CHECK ((tier_scope = 'Higher only') = (foundation_page IS NULL))
);

CREATE TABLE curriculum_skills (
    catalogue_version TEXT,
    skill_id TEXT,
    subtopic_id TEXT NOT NULL,
    reference TEXT NOT NULL,
    skill TEXT NOT NULL CHECK (btrim(skill) <> ''),
    -- All 1MA1 skills are eligible on Higher. Foundation is a subset.
    foundation BOOLEAN NOT NULL,
    position INTEGER NOT NULL CHECK (position > 0),
    PRIMARY KEY (catalogue_version, skill_id),
    FOREIGN KEY (catalogue_version, subtopic_id) REFERENCES curriculum_subtopics,
    FOREIGN KEY (catalogue_version, reference) REFERENCES curriculum_references,
    UNIQUE (catalogue_version, position)
);
