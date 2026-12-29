-- Genealogy tables. Enable foreign keys on every connection.
PRAGMA foreign_keys = ON;

CREATE TABLE people (
 person_id TEXT PRIMARY KEY NOT NULL, viewer_key TEXT NOT NULL UNIQUE,
 preferred_label TEXT NOT NULL CHECK(length(preferred_label)>0), generation INTEGER NOT NULL,
 branch TEXT NOT NULL CHECK(branch IN ('m','f','self')), living_status TEXT NOT NULL,
 names_as_written TEXT NOT NULL DEFAULT '', normalized_name_variants TEXT NOT NULL DEFAULT '',
 places TEXT NOT NULL DEFAULT '', historical_jurisdictions TEXT NOT NULL DEFAULT '',
 relatives_as_reported TEXT NOT NULL DEFAULT '', occupation_or_status TEXT NOT NULL DEFAULT '',
 confession_or_community_as_recorded TEXT NOT NULL DEFAULT '', candidate_status TEXT NOT NULL,
 merge_or_split_rationale TEXT NOT NULL DEFAULT '', notes TEXT NOT NULL DEFAULT ''
);

CREATE TABLE evidence_groups(group_name TEXT PRIMARY KEY NOT NULL);

CREATE TABLE sources (
 source_id TEXT PRIMARY KEY NOT NULL, captured_at TEXT, source_title TEXT NOT NULL,
 source_url_or_path TEXT NOT NULL DEFAULT '', source_type TEXT NOT NULL, repository_or_archive TEXT,
 archival_reference TEXT, record_date TEXT, place_as_written TEXT, language_script TEXT,
 names_as_written TEXT, summary TEXT, provenance_level TEXT, directness TEXT, originality TEXT,
 independence_group TEXT NOT NULL REFERENCES evidence_groups(group_name), legibility TEXT,
 access_notes TEXT, sha256 TEXT CHECK(sha256 IS NULL OR length(sha256)=64), reliability_notes TEXT, status TEXT NOT NULL,
 viewer_index INTEGER UNIQUE CHECK(viewer_index >= 0), viewer_path TEXT, preview_path TEXT, page_path TEXT,
 transcription TEXT NOT NULL DEFAULT '',
 CHECK(viewer_index IS NULL OR viewer_path IS NOT NULL), CHECK(preview_path IS NULL OR page_path IS NOT NULL)
);

CREATE TABLE claims (
 claim_id TEXT PRIMARY KEY NOT NULL, claim_text TEXT NOT NULL, claim_type TEXT NOT NULL,
 status TEXT NOT NULL, confidence TEXT NOT NULL, rationale TEXT NOT NULL, next_action TEXT NOT NULL DEFAULT ''
);

CREATE TABLE relationships (
 relationship_id TEXT PRIMARY KEY NOT NULL, person_a_id TEXT NOT NULL REFERENCES people(person_id),
 relationship_type TEXT NOT NULL CHECK(relationship_type IN ('parent','spouse','sibling','stepparent','other')),
 person_b_id TEXT NOT NULL REFERENCES people(person_id), biological_legal_household TEXT NOT NULL,
 status TEXT NOT NULL, confidence TEXT NOT NULL, rationale TEXT NOT NULL DEFAULT '', display_note TEXT NOT NULL DEFAULT '', role_a TEXT NOT NULL DEFAULT '', role_b TEXT NOT NULL DEFAULT '',
 CHECK(person_a_id<>person_b_id), UNIQUE(person_a_id,relationship_type,person_b_id)
);

CREATE TABLE person_sources (
 person_id TEXT NOT NULL REFERENCES people, source_id TEXT NOT NULL REFERENCES sources,
 PRIMARY KEY(person_id,source_id)
) WITHOUT ROWID;

CREATE TABLE claim_subjects (
 claim_id TEXT NOT NULL REFERENCES claims, person_id TEXT NOT NULL REFERENCES people,
 PRIMARY KEY(claim_id,person_id)
) WITHOUT ROWID;

CREATE TABLE claim_sources (
 claim_id TEXT NOT NULL REFERENCES claims, source_id TEXT NOT NULL REFERENCES sources,
 role TEXT NOT NULL CHECK(role IN ('support','contradiction')), PRIMARY KEY(claim_id,source_id,role)
) WITHOUT ROWID;

CREATE TABLE relationship_sources (
 relationship_id TEXT NOT NULL REFERENCES relationships, source_id TEXT NOT NULL REFERENCES sources,
 role TEXT NOT NULL CHECK(role IN ('support','contradiction')), PRIMARY KEY(relationship_id,source_id,role)
) WITHOUT ROWID;

CREATE TABLE relationship_claims (
 relationship_id TEXT NOT NULL REFERENCES relationships, claim_id TEXT NOT NULL REFERENCES claims,
 PRIMARY KEY(relationship_id,claim_id)
) WITHOUT ROWID;

CREATE TABLE claim_groups (
 claim_id TEXT NOT NULL REFERENCES claims, group_name TEXT NOT NULL REFERENCES evidence_groups,
 PRIMARY KEY(claim_id,group_name)
) WITHOUT ROWID;

CREATE TABLE relationship_groups (
 relationship_id TEXT NOT NULL REFERENCES relationships, group_name TEXT NOT NULL REFERENCES evidence_groups,
 PRIMARY KEY(relationship_id,group_name)
) WITHOUT ROWID;

CREATE TABLE chart_lineages(
   lineage_id TEXT PRIMARY KEY NOT NULL CHECK(length(trim(lineage_id))>0),
   label TEXT NOT NULL CHECK(length(trim(label))>0),
   side TEXT NOT NULL CHECK(side IN ('m','f')),
   tone INTEGER NOT NULL CHECK(typeof(tone)='integer' AND tone BETWEEN 0 AND 5),
   display_order INTEGER NOT NULL UNIQUE CHECK(typeof(display_order)='integer' AND display_order>=0),
   UNIQUE(side,tone)
 );

CREATE TABLE chart_lineage_anchors(
   lineage_id TEXT NOT NULL REFERENCES chart_lineages(lineage_id) ON DELETE CASCADE,
   person_id TEXT NOT NULL PRIMARY KEY REFERENCES people(person_id)
 ) WITHOUT ROWID;

CREATE TABLE person_events (
 event_id INTEGER PRIMARY KEY, person_id TEXT NOT NULL REFERENCES people(person_id),
 event_type TEXT NOT NULL CHECK(event_type IN ('birth','death')), date_as_written TEXT NOT NULL,
 year INTEGER, month INTEGER CHECK(month BETWEEN 1 AND 12), day INTEGER CHECK(day BETWEEN 1 AND 31),
 date_precision TEXT NOT NULL CHECK(date_precision IN ('day','year','text','month-day')), uncertain_reading INTEGER NOT NULL CHECK(uncertain_reading IN (0,1)),
 UNIQUE(person_id,event_type),
 CHECK((date_precision='day' AND year IS NOT NULL AND month IS NOT NULL AND day IS NOT NULL)
 OR (date_precision='month-day' AND year IS NULL AND month IS NOT NULL AND day IS NOT NULL)
 OR (date_precision='year' AND year IS NOT NULL AND month IS NULL AND day IS NULL)
 OR (date_precision='text' AND year IS NULL AND month IS NULL AND day IS NULL))
);

CREATE TABLE person_card_facts (
            person_id TEXT NOT NULL,
            fact_type TEXT NOT NULL CHECK(fact_type IN ('birth_locality','nationality','ancestry','maiden_surname')),
            value TEXT NOT NULL CHECK(length(trim(value)) > 0 AND value=trim(value)),
            claim_id TEXT NOT NULL,
            PRIMARY KEY(person_id, fact_type, value),
            FOREIGN KEY(claim_id, person_id) REFERENCES claim_subjects(claim_id, person_id)
        ) WITHOUT ROWID;

CREATE TABLE source_contributors (
        source_id TEXT NOT NULL,
        person_id TEXT NOT NULL,
        role TEXT NOT NULL CHECK(role IN ('narrator','primary_informant','informant')),
        claim_id TEXT NOT NULL,
        PRIMARY KEY(source_id,person_id,role),
        FOREIGN KEY(person_id,source_id) REFERENCES person_sources(person_id,source_id),
        FOREIGN KEY(claim_id,person_id) REFERENCES claim_subjects(claim_id,person_id)
    ) WITHOUT ROWID;

CREATE TABLE interview_moments(
        claim_id TEXT NOT NULL, source_id TEXT NOT NULL,
        source_role TEXT NOT NULL DEFAULT 'support' CHECK(source_role='support'),
        start_seconds INTEGER NOT NULL CHECK(typeof(start_seconds)='integer' AND start_seconds>=0),
        PRIMARY KEY(claim_id, source_id, start_seconds),
        FOREIGN KEY(claim_id,source_id,source_role) REFERENCES claim_sources(claim_id,source_id,role)
    ) WITHOUT ROWID;

CREATE TABLE family_photos (
    photo_id TEXT PRIMARY KEY NOT NULL,
    source_id TEXT NOT NULL UNIQUE REFERENCES sources(source_id),
    title TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    sender_id TEXT REFERENCES people(person_id),
    channel TEXT NOT NULL DEFAULT '',
    message_id TEXT,
    catalogued_at TEXT NOT NULL,
    received_at TEXT,
    taken_date TEXT,
    date_precision TEXT NOT NULL CHECK(date_precision IN ('day','month','year','approximate-year','approximate','unknown')),
    date_basis TEXT NOT NULL DEFAULT '',
    identification TEXT NOT NULL DEFAULT '',
    CHECK ((taken_date IS NULL) = (date_precision='unknown')),
    UNIQUE(channel, sender_id, message_id)
);

CREATE TABLE photo_sides (
    photo_id TEXT NOT NULL REFERENCES family_photos(photo_id),
    side TEXT NOT NULL CHECK(side IN ('front','back')),
    caption TEXT NOT NULL DEFAULT '',
    path TEXT NOT NULL UNIQUE,
    sha256 TEXT NOT NULL CHECK(length(sha256)=64),
    preview_path TEXT NOT NULL UNIQUE,
    preview_sha256 TEXT NOT NULL CHECK(length(preview_sha256)=64),
    width INTEGER NOT NULL CHECK(width>0),
    height INTEGER NOT NULL CHECK(height>0),
    rotation INTEGER NOT NULL DEFAULT 0 CHECK(rotation IN (0,90,-90,180)),
    PRIMARY KEY(photo_id,side)
);

CREATE TABLE photo_people (
    photo_id TEXT NOT NULL REFERENCES family_photos(photo_id),
    person_id TEXT NOT NULL REFERENCES people(person_id),
    display_order INTEGER NOT NULL,
    position TEXT NOT NULL DEFAULT '',
    avatar_path TEXT,
    avatar_sha256 TEXT CHECK(avatar_sha256 IS NULL OR length(avatar_sha256)=64),
    CHECK ((avatar_path IS NULL) = (avatar_sha256 IS NULL)),
    PRIMARY KEY(photo_id,person_id),
    UNIQUE(photo_id,display_order)
);

CREATE TABLE map_places (
 place_id INTEGER PRIMARY KEY, label TEXT NOT NULL UNIQUE, latitude REAL NOT NULL CHECK(latitude BETWEEN -90 AND 90),
 longitude REAL NOT NULL CHECK(longitude BETWEEN -180 AND 180),
 precision TEXT NOT NULL CHECK(precision IN ('locality','region','country')), reference TEXT NOT NULL CHECK(length(trim(reference)) > 0)
);

CREATE TABLE map_events (
 event_id INTEGER PRIMARY KEY, person_id TEXT NOT NULL REFERENCES people(person_id),
 place_id INTEGER NOT NULL REFERENCES map_places(place_id), kind TEXT NOT NULL
 CHECK(kind IN ('birth','residence','study','work','service','visit','death','burial','marriage','baptism')),
 period TEXT NOT NULL, start_year INTEGER, end_year INTEGER, duration TEXT NOT NULL CHECK(duration IN ('short','long','unknown')),
 certainty TEXT NOT NULL CHECK(certainty IN ('documented','reported','possible')), note TEXT NOT NULL,
 CHECK(end_year IS NULL OR start_year IS NULL OR end_year>=start_year)
);

CREATE TABLE map_event_sources (
 event_id INTEGER NOT NULL REFERENCES map_events(event_id), source_id TEXT NOT NULL REFERENCES sources(source_id),
 PRIMARY KEY(event_id,source_id)
) WITHOUT ROWID;

CREATE TABLE person_professions (
  profession_id INTEGER PRIMARY KEY, person_id TEXT NOT NULL REFERENCES people(person_id),
  display_order INTEGER NOT NULL, tag TEXT NOT NULL, summary TEXT NOT NULL,
  narrative TEXT NOT NULL CHECK(length(trim(narrative)) > 0), UNIQUE(person_id,display_order)
);

CREATE TABLE profession_sources (
  id INTEGER PRIMARY KEY, profession_id INTEGER NOT NULL REFERENCES person_professions(profession_id),
  source_id TEXT NOT NULL REFERENCES sources(source_id), start_seconds INTEGER CHECK(start_seconds IS NULL OR start_seconds >= 0)
);

CREATE TABLE photo_video_frames (
    photo_id TEXT PRIMARY KEY NOT NULL REFERENCES family_photos(photo_id),
    video_source_id TEXT NOT NULL REFERENCES sources(source_id),
    timestamp_ms INTEGER NOT NULL CHECK(timestamp_ms >= 0),
    UNIQUE(video_source_id, timestamp_ms)
);

-- In a local tree the research journal and narratives live beside their sources.
CREATE TABLE archive_assessments (
 person_id TEXT NOT NULL, source_id TEXT NOT NULL,
 assessment TEXT NOT NULL CHECK(assessment IN ('identified','possible','context')),
 reason TEXT NOT NULL CHECK(length(trim(reason)) > 0),
 PRIMARY KEY(person_id,source_id),
 FOREIGN KEY(person_id,source_id) REFERENCES person_sources
);

CREATE TABLE search_log (
 search_id INTEGER PRIMARY KEY, person_id TEXT NOT NULL REFERENCES people,
 title TEXT NOT NULL, query TEXT NOT NULL, scope TEXT NOT NULL,
 status TEXT NOT NULL CHECK(status IN ('not-found','partial','access-blocked','catalog-only','found')),
 result TEXT NOT NULL, limitation TEXT NOT NULL DEFAULT '', checked_at TEXT DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE paragraphs (
 paragraph_id INTEGER PRIMARY KEY, person_id TEXT NOT NULL REFERENCES people,
 section TEXT NOT NULL DEFAULT '', body TEXT NOT NULL CHECK(length(trim(body))>0)
);

CREATE TABLE paragraph_sources (
 paragraph_id INTEGER NOT NULL REFERENCES paragraphs, source_id TEXT NOT NULL REFERENCES sources,
 start_seconds INTEGER CHECK(start_seconds >= 0)
);

CREATE UNIQUE INDEX symmetric_pair ON relationships(
 min(person_a_id,person_b_id), relationship_type, max(person_a_id,person_b_id)
) WHERE relationship_type IN ('spouse','sibling');
CREATE INDEX by_relative ON relationships(person_b_id);
CREATE INDEX by_subject ON claim_subjects(person_id);
PRAGMA user_version = 1;
