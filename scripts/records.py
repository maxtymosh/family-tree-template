"""Small parameterized writes shared by the wizard, CLI and demo loader."""
import datetime
import json
import re

from build import ROOT, validate


def next_id(db, table, column, prefix):
    # Identifiers are constants supplied only by this module.
    largest = db.execute(f"SELECT max(CAST(substr({column},3) AS INTEGER)) FROM {table}").fetchone()[0]
    return f"{prefix}-{(largest or 0)+1:04d}"


def required(value):
    if not value.strip():
        raise ValueError("Заповніть обов’язкове поле")
    return value.strip()


def person(db, name, level, branch, pid=None, key=None):
    pid = pid or next_id(db, "people", "person_id", "P")
    db.execute("""INSERT INTO people(person_id,viewer_key,preferred_label,generation,branch,living_status,candidate_status)
                  VALUES(?,?,?,?,?,'unknown','reported')""", (pid, key or pid, required(name), level, branch))
    return pid


def source(db, title, text, kind="family-testimony", sid=None, group=None, url="", path="", reference=""):
    sid = sid or next_id(db, "sources", "source_id", "A")
    group = group or sid
    db.execute("INSERT OR IGNORE INTO evidence_groups VALUES(?)", (group,))
    db.execute("""INSERT INTO sources(source_id,source_title,source_type,transcription,independence_group,
                status,source_url_or_path,viewer_path,archival_reference,captured_at)
                VALUES(?,?,?,?,?,'recorded',?,?,?,CURRENT_TIMESTAMP)""",
               (sid, required(title), kind, text, group, url, path, reference))
    return sid


def assertion(db, people, text, kind, sids, status, reason):
    cid = next_id(db, "claims", "claim_id", "C")
    db.execute("INSERT INTO claims VALUES(?,?,?,?,?,?,?)",
               (cid, required(text), kind, status, "unrated", reason, ""))
    for pid in people:
        db.execute("INSERT INTO claim_subjects VALUES(?,?)", (cid, pid))
        db.executemany("INSERT OR IGNORE INTO person_sources VALUES(?,?)", [(pid, sid) for sid in sids])
    for sid in sids:
        db.execute("INSERT INTO claim_sources VALUES(?,?,'support')", (cid, sid))
        db.execute("INSERT OR IGNORE INTO claim_groups SELECT ?,independence_group FROM sources WHERE source_id=?", (cid, sid))
    return cid


def connect_people(db, a, kind, b, sids, status, reason="", role="", rid=None, role_b="", note="", confidence="unrated"):
    rid = rid or next_id(db, "relationships", "relationship_id", "R")
    db.execute("INSERT INTO relationships VALUES(?,?,?,?,?,?,?,?,?,?,?)",
               (rid, a, kind, b, "unspecified", status, confidence, reason, note, role, role_b))
    cid = assertion(db, [a, b], f"{a} {kind} {b}", "relationship", sids, status, reason)
    db.execute("INSERT INTO relationship_claims VALUES(?,?)", (rid, cid))
    db.execute("INSERT INTO relationship_groups SELECT ?,group_name FROM claim_groups WHERE claim_id=?", (rid, cid))
    db.executemany("INSERT INTO relationship_sources VALUES(?,?,'support')", [(rid, sid) for sid in sids])
    return rid


def life_event(db, pid, kind, value):
    value = required(value)
    precision, year, month, day = "text", None, None, None
    if re.fullmatch(r"[0-9]{4}", value):
        precision, year = "year", int(value)
    elif re.fullmatch(r"[0-9]{1,2}\.[0-9]{1,2}(\.[0-9]{4})?", value):
        parts = list(map(int, value.split(".")))
        day, month = parts[:2]
        if len(parts) == 3:
            year = parts[2]
        datetime.date(year if year is not None else 2000, month, day)
        precision = "day" if year else "month-day"
    db.execute("""INSERT INTO person_events VALUES(NULL,?,?,?,?,?,?,?,?)
                  ON CONFLICT(person_id,event_type) DO UPDATE SET date_as_written=excluded.date_as_written,
                  year=excluded.year,month=excluded.month,day=excluded.day,date_precision=excluded.date_precision,
                  uncertain_reading=excluded.uncertain_reading""",
               (pid, kind, value, year, month, day, precision, int("?" in value)))


def paragraph(db, pid, text, section, citations):
    i = db.execute("INSERT INTO paragraphs VALUES(NULL,?,?,?)", (pid, section, required(text))).lastrowid
    for sid, seconds in citations:
        db.execute("INSERT OR IGNORE INTO person_sources VALUES(?,?)", (pid, sid))
        db.execute("INSERT INTO paragraph_sources VALUES(?,?,?)", (i, sid, seconds))


def load_demo(db):
    """Seed only the shipped example. Existing custom JSON trees keep their legacy builder."""
    data = json.loads((ROOT / "data/family.json").read_text(encoding="utf-8"))
    validate(data)
    if data["photos"] or any(p.get("professions") for p in data["people"]):
        raise ValueError("Use scripts/build.py for customized legacy catalogues")
    ids = {p["key"]: p["id"] for p in data["people"]}
    sources = [source(db, s["title"], s["text"], s["kind"], s["id"], path=s["path"]) for s in data["sources"]]
    for p in data["people"]:
        pid = person(db, p["name"], p["level"], p["branch"], p["id"], p["key"])
        db.execute("""UPDATE people SET places=?,notes=?,normalized_name_variants=?,living_status=? WHERE person_id=?""",
                   (p["place"], p["notes"], p["alias"], p["livingStatus"], pid))
        for kind, value in [("birth", p["born"]), ("death", p["died"])]:
            if value:
                life_event(db, pid, kind, value)
        refs = [sources[n] for n in p["refs"]]
        db.executemany("INSERT INTO person_sources VALUES(?,?)", [(pid, sid) for sid in refs])
        if p["birthLocality"]:
            cid = assertion(db, [pid], p["birthLocality"], "birth_locality", refs, "single-source", "Demo")
            db.execute("INSERT INTO person_card_facts VALUES(?,'birth_locality',?,?)", (pid, p["birthLocality"], cid))
        h = p["history"]
        for section in [dict(title="", paragraphs=h["summary"]), *h["sections"]]:
            for part in section["paragraphs"]:
                paragraph(db, pid, part["text"], section["title"], [(sources[r["source"]], r.get("seconds")) for r in part["refs"]])
    for e in data["edges"]:
        connect_people(db, ids[e["a"]], e["type"], ids[e["b"]], [sources[i] for i in e["refs"]],
                       e["status"], e["rationale"], e["roleA"], e["id"], e["roleB"], e["note"], e["confidence"])
    for i, group in enumerate(data["lineages"]):
        db.execute("INSERT INTO chart_lineages VALUES(?,?,?,?,?)", (group["id"], group["label"], group["side"], group["tone"], i))
        db.executemany("INSERT INTO chart_lineage_anchors VALUES(?,?)", [(group["id"], ids[k]) for k in group["anchors"]])
    for p in data["geography"]["places"]:
        db.execute("INSERT INTO map_places VALUES(?,?,?,?,?,?)", (p["id"], p["name"], p["lat"], p["lon"], p["precision"], p["reference"] or "Demo"))
    for e in data["geography"]["events"]:
        i = db.execute("INSERT INTO map_events VALUES(NULL,?,?,?,?,?,?,?,?,?)",
                       tuple(e[k] for k in ("personId","placeId","kind","period","year","endYear","duration","certainty","note"))).lastrowid
        db.executemany("INSERT INTO map_event_sources VALUES(?,?)", [(i, sid) for sid in e["sourceIds"]])
