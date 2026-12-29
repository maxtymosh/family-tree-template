"""Project stable database IDs into the offline viewer's keys and citation indexes."""
import mimetypes
from collections import defaultdict


def catalogue(db):
    def rows(sql, *params):
        return [dict(r) for r in db.execute(sql, params)]

    people = {r["person_id"]: r for r in rows("SELECT * FROM people ORDER BY person_id")}
    keys = {pid: p["viewer_key"] for pid, p in people.items()}
    sources, indexes = [], {}
    for r in rows("SELECT * FROM sources ORDER BY viewer_index IS NULL, viewer_index, source_id"):
        sid = r["source_id"]
        indexes[sid] = len(sources)
        path = r["viewer_path"] or ""
        kind = r["source_type"]
        source = dict(id=sid, title=r["source_title"], kind=kind, path=path,
                      text=r["transcription"] or r["summary"] or "")
        if kind.startswith("archive-"):
            source["archive"] = dict(kind=kind, repository=r["repository_or_archive"],
                                     reference=r["archival_reference"], summary=r["summary"] or source["text"],
                                     url=r["source_url_or_path"])
        if r["preview_path"]:
            source.update(preview=r["preview_path"], page=r["page_path"])
        if kind == "family-video-interview" and r["source_url_or_path"].endswith(".mp4"):
            source.update(originalVideo=r["source_url_or_path"], videoSha256=r["sha256"],
                          markdown=source["text"])
        sources.append(source)

    for sid, pid, role in db.execute("SELECT source_id,person_id,role FROM source_contributors"):
        sources[indexes[sid]].setdefault("contributors", []).append(dict(key=keys[pid], role=role))

    def references(sql, key):
        return [indexes[sid] for sid, in db.execute(sql, (key,))]

    def citations(sql, key):
        return [dict(source=indexes[sid], seconds=t) for sid, t in db.execute(sql, (key,))]

    cards = []
    for pid, p in people.items():
        events = dict(db.execute("SELECT event_type,date_as_written FROM person_events WHERE person_id=?", (pid,)))
        facts = defaultdict(list)
        for kind, value in db.execute("""
            SELECT fact_type,value FROM person_card_facts JOIN claims USING(claim_id)
            WHERE person_id=? AND status IN ('single-source','corroborated','strongly-corroborated')
            AND EXISTS(SELECT 1 FROM claim_sources s WHERE s.claim_id=claims.claim_id AND role='support')
            ORDER BY fact_type,value""", (pid,)):
            facts[kind].append(value)

        refs = references("SELECT source_id FROM person_sources WHERE person_id=?", pid)
        confirmed, possible, notes = [], [], {}
        for sid, assessment, reason in db.execute(
                "SELECT source_id,assessment,reason FROM archive_assessments WHERE person_id=?", (pid,)):
            index = indexes[sid]
            if "archive" not in sources[index]:
                raise ValueError("Archive assessment requires an archive source")
            if assessment == "identified":
                confirmed.append(index)
            if assessment == "possible":
                possible.append(index)
            notes[index] = reason

        summary, sections, professions = [], defaultdict(list), []
        for i, section, text in db.execute(
                "SELECT paragraph_id,section,body FROM paragraphs WHERE person_id=? ORDER BY paragraph_id", (pid,)):
            links = citations("SELECT source_id,start_seconds FROM paragraph_sources WHERE paragraph_id=?", i)
            (sections[section] if section else summary).append(dict(text=text, refs=links))
        for i, tag, brief, text in db.execute("""
                SELECT profession_id,tag,summary,narrative FROM person_professions
                WHERE person_id=? ORDER BY display_order""", (pid,)):
            links = citations("SELECT source_id,start_seconds FROM profession_sources WHERE profession_id=?", i)
            professions.append(dict(tag=tag, summary=brief, text=text, refs=links))
        for passage in summary + [item for group in sections.values() for item in group] + professions:
            if not passage["refs"] or any(ref["source"] not in refs for ref in passage["refs"]):
                raise ValueError("Each story and profession needs a source linked to this person")
        memories = [dict(source=indexes[sid], seconds=t, text=text) for sid, t, text in db.execute("""
            SELECT source_id,start_seconds,claim_text FROM interview_moments
            JOIN claims USING(claim_id) JOIN claim_subjects USING(claim_id) WHERE person_id=?
            ORDER BY source_id,start_seconds""", (pid,))]
        searches = rows("""SELECT title,query,scope,status,result,limitation FROM search_log
                            WHERE person_id=? ORDER BY search_id""", pid)
        cards.append(dict(id=pid, key=keys[pid], name=p["preferred_label"], level=p["generation"],
                          branch=p["branch"], livingStatus=p["living_status"], born=events.get("birth", ""),
                          died=events.get("death", ""), place=p["places"], notes=p["notes"],
                          alias=p["normalized_name_variants"], refs=refs, confirmedArchives=confirmed,
                          possibleArchives=possible, archiveNotes=notes, searches=searches,
                          birthLocality=next(iter(facts["birth_locality"]), ""),
                          maidenSurname=next(iter(facts["maiden_surname"]), ""),
                          nationalities=facts["nationality"], ancestries=facts["ancestry"],
                          professions=professions, memories=memories,
                          history=dict(summary=summary, sections=[dict(title=k, paragraphs=v)
                                                                  for k, v in sections.items()])))
    edges = []
    for r in rows("SELECT * FROM relationships ORDER BY relationship_id"):
        rid = r["relationship_id"]
        support = references("SELECT source_id FROM relationship_sources WHERE relationship_id=? AND role='support'", rid)
        against = references("SELECT source_id FROM relationship_sources WHERE relationship_id=? AND role='contradiction'", rid)
        edges.append(dict(id=rid, a=keys[r["person_a_id"]], b=keys[r["person_b_id"]], type=r["relationship_type"],
                          roleA=r["role_a"], roleB=r["role_b"], refs=support, contradictions=against,
                          uncertain=bool(against) or r["status"] in ("hypothesis","unresolved","contradicted"),
                          status=r["status"], confidence=r["confidence"], note=r["display_note"], rationale=r["rationale"]))
    lineages = []
    for i, label, side, tone in db.execute("SELECT lineage_id,label,side,tone FROM chart_lineages ORDER BY display_order"):
        anchors = [p for p, in db.execute("SELECT person_id FROM chart_lineage_anchors WHERE lineage_id=?", (i,))]
        if not anchors or any(people[p]["branch"] != side for p in anchors):
            raise ValueError("Check lineage anchors")
        lineages.append(dict(id=i, label=label, side=side, tone=tone, anchors=[keys[p] for p in anchors]))
    places = rows("SELECT place_id AS id,label AS name,latitude AS lat,longitude AS lon,precision,reference FROM map_places")
    events = rows("""SELECT event_id,person_id AS personId,place_id AS placeId,kind,period,start_year AS year,
                   end_year AS endYear,duration,certainty,note FROM map_events ORDER BY event_id""")
    for event in events:
        event["sourceIds"] = [sid for sid, in db.execute("SELECT source_id FROM map_event_sources WHERE event_id=?",
                                                         (event.pop("event_id"),))]
    photos = rows("""SELECT photo_id AS id,source_id AS sourceId,title,description,taken_date AS takenLabel,
        date_basis AS dateBasis,received_at AS receivedLabel,preferred_label AS sender,channel,identification,
        catalogued_at AS cataloguedLabel FROM family_photos LEFT JOIN people ON sender_id=person_id ORDER BY photo_id""")
    for photo in photos:
        photo["people"] = rows("""SELECT person_id AS id,position,avatar_path AS avatarPreview,
            avatar_sha256 AS avatarPreviewSha256 FROM photo_people WHERE photo_id=? ORDER BY display_order""", photo["id"])
        photo["sides"] = rows("""SELECT side,path,sha256,preview_path AS preview,preview_sha256 AS previewSha256,
            caption,width,height,rotation FROM photo_sides WHERE photo_id=? ORDER BY side DESC""", photo["id"])
        if not photo["sides"]:
            raise ValueError("Missing photo file")
        for side in photo["sides"]:
            side["mime"] = mimetypes.guess_type(side["path"])[0]
        for frame in rows("SELECT video_source_id AS sourceId,timestamp_ms AS timestampMs FROM photo_video_frames WHERE photo_id=?", photo["id"]):
            photo["videoFrame"] = frame
    return dict(people=cards, edges=edges, sources=sources, lineages=lineages, photos=photos,
                geography=dict(places=places, events=events))
