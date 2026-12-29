#!/usr/bin/env python3
"""Local family tree. No server, account, network access or external packages."""
import argparse
from collections import deque
from contextlib import closing
from datetime import datetime
import hashlib
import json
import re
import shutil
import sqlite3
import sys
from pathlib import Path

from build import ROOT, render, validate
from catalogue import catalogue
from records import assertion, next_id, connect_people, life_event, load_demo, paragraph, person, required, source

HOME = ROOT / "private"
DB = HOME / "family-tree.sqlite"
VIEW = HOME / "viewer"
KIN = {"mother": ("parent", -1, "мати"), "father": ("parent", -1, "батько"),
       "child": ("parent", 1, ""), "spouse": ("spouse", 0, ""),
       "sibling": ("sibling", 0, ""), "stepparent": ("stepparent", -1, "")}


def add(db, name, to, relation, side, title, uncertain, born=None):
    anchor = db.execute("SELECT generation,branch,viewer_key FROM people WHERE person_id=?", (to,)).fetchone()
    if not anchor:
        raise ValueError("Немає такої людини")
    kind, delta, role = KIN[relation]
    branch = side or anchor["branch"]
    if not side and anchor["viewer_key"] == "root":
        branch = {"mother": "m", "father": "f"}.get(relation, "self")
    pid = person(db, name, anchor["generation"] + delta, branch)
    a, b = (to, pid) if relation == "child" else (pid, to)
    sid = source(db, title, f"{a} · {kind} · {b}") if title else None
    status = "hypothesis" if uncertain else "single-source" if sid else "unresolved"
    connect_people(db, a, kind, b, [sid] if sid else [], status, role=role)
    if born:
        life_event(db, pid, "birth", born)
    return pid


def show_people(db):
    for pid, name, born in db.execute("""SELECT p.person_id,preferred_label,date_as_written FROM people p
            LEFT JOIN person_events e ON p.person_id=e.person_id AND event_type='birth' ORDER BY p.person_id"""):
        print(pid, name, born or "")


def wizard(db, creating):
    if creating:
        name = input("З кого почнемо дерево? Введіть ім’я або псевдонім: ")
        person(db, name, 0, "self", key="root")
    show_people(db)
    while True:
        to = input("До кого додати родича? Введіть номер людини або Enter, щоб зберегти: ").strip()
        if not to:
            return
        if to.isdigit():
            to = f"P-{int(to):04d}"
        option = input("Кого додаємо? 1 мама, 2 тато, 3 дитина, 4 подружжя, 5 брат чи сестра, 6 вітчим чи мачуха: ")
        if option not in ("1","2","3","4","5","6"):
            print("Оберіть число від 1 до 6.")
            continue
        name = input("Ім’я: ")
        born = input("Коли народилися? Enter, якщо невідомо: ").strip()
        title = input("Звідки це відомо? Наприклад, «Розповідь тітки». Enter, якщо невідомо: ").strip()
        certain = input("Упевнені у зв’язку? Введіть «так», інакше позначимо для перевірки: ").strip().lower()
        db.execute("SAVEPOINT relative")
        try:
            pid = add(db, name, to, list(KIN)[int(option)-1], None, title, certain != "так", born)
            print("Додано", pid, name)
        except (ValueError, sqlite3.IntegrityError) as exc:
            db.execute("ROLLBACK TO relative")
            print("Спробуйте ще раз.", exc)
        db.execute("RELEASE relative")


def path(data, start, end, strict):
    ids = {p["key"]: p["id"] for p in data["people"]}
    names = {p["id"]: p["name"] for p in data["people"]}
    if start not in names or end not in names:
        raise ValueError("Unknown person")
    links = {pid: [] for pid in names}
    for e in data["edges"]:
        if strict and e["uncertain"]:
            continue
        a, b = ids[e["a"]], ids[e["b"]]
        links[a].append((b, e))
        links[b].append((a, e))
    visit, seen = deque([(start, [names[start]])]), {start}
    while visit:
        pid, chain = visit.popleft()
        if pid == end:
            return " · ".join(chain)
        for other, e in links[pid]:
            if other not in seen:
                seen.add(other)
                roles = {"parent": ("дитина", "хтось із батьків"),
                         "stepparent": ("пасинок або падчерка", "вітчим або мачуха"),
                         "spouse": ("подружжя",) * 2, "sibling": ("брат або сестра",) * 2,
                         "other": ("інший зв’язок",) * 2}
                label = roles[e["type"]][int(pid == ids[e["b"]])]
                visit.append((other, chain + [e["id"] + " " + label + (" ?" if e["uncertain"] else ""), names[other]]))
    return "Зв’язку не знайдено"


def apply_rows(db, file):
    """Advanced, insert-only batch. Accept data, never executable SQL."""
    tables = {t for t, in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    batch = json.loads(file.read_text(encoding="utf-8"))
    if not isinstance(batch, dict) or not batch:
        raise ValueError("Expected a nonempty object")
    for table, records in batch.items():
        if table not in tables or not isinstance(records, list):
            raise ValueError("Expected table names and arrays of records")
        columns = {r[1] for r in db.execute(f"PRAGMA table_info({table})")}
        for row in records:
            if not isinstance(row, dict) or not row or not set(row) <= columns:
                raise ValueError(f"Unknown or empty fields in {table}")
            db.execute(f"INSERT INTO {table} ({','.join(row)}) VALUES ({','.join('?' for _ in row)})", tuple(row.values()))


def update(db, args, creating):
    op = args.op
    if op is None:
        wizard(db, creating)
    elif op == "init":
        if args.demo:
            load_demo(db)
        else:
            person(db, args.name, 0, "self", key="root")
    elif op == "add":
        return add(db, args.name, args.to, args.as_role, args.branch, args.source, args.uncertain, args.born)
    elif op == "link":
        sid = source(db, args.source, f"{args.a} {args.kind} {args.b}")
        return connect_people(db, args.a, args.kind, args.b, [sid], "hypothesis" if args.uncertain else "single-source")
    elif op == "edit":
        changes = {"preferred_label": args.name, "places": args.place, "notes": args.notes,
                   "living_status": args.status, "normalized_name_variants": args.alias}
        fields = {k: v for k, v in changes.items() if v is not None}
        fields.update({k: v for k,v in [("birth", args.born), ("death", args.died)] if v})
        if not fields:
            raise ValueError("No changes supplied")
        text = json.dumps(fields, ensure_ascii=False)
        sid = source(db, args.source, text)
        for key, value in fields.items():
            if key in ("birth", "death"):
                life_event(db, args.person, key, value)
            else:
                db.execute(f"UPDATE people SET {key}=? WHERE person_id=?", (value, args.person))
        return assertion(db, [args.person], text, "card", [sid], "single-source", args.source)
    elif op == "memory":
        sid = source(db, args.title, args.text, group=args.group)
        cid = assertion(db, [args.person], args.text, "memory", [sid], "single-source", args.title)
        if args.narrator:
            if args.narrator != args.person:
                db.execute("INSERT INTO person_sources VALUES(?,?)", (args.narrator, sid))
                db.execute("INSERT INTO claim_subjects VALUES(?,?)", (cid, args.narrator))
            db.execute("INSERT INTO source_contributors VALUES(?,?,'narrator',?)", (sid, args.narrator, cid))
        return sid
    elif op == "photo":
        sid = source(db, args.title, args.caption, kind="family-photograph")
        fid = next_id(db, "family_photos", "photo_id", "F")
        db.execute("""INSERT INTO family_photos(photo_id,source_id,title,description,catalogued_at,date_precision)
                      VALUES(?,?,?,?,CURRENT_TIMESTAMP,'unknown')""", (fid, sid, args.title, args.caption))
        for i, pid in enumerate(args.people):
            db.execute("INSERT INTO photo_people(photo_id,person_id,display_order) VALUES(?,?,?)", (fid, pid, i))
            db.execute("INSERT INTO person_sources VALUES(?,?)", (pid, sid))
        for side, filename in [("front", args.front), ("back", args.back)]:
            if not filename:
                continue
            file = (VIEW / filename).resolve()
            if not file.is_relative_to((VIEW / "media").resolve()) or file.suffix.lower() not in (".jpg",".jpeg",".png",".webp"):
                raise ValueError("Use an image inside private/viewer/media/")
            local = file.relative_to(VIEW.resolve()).as_posix()
            digest = hashlib.sha256(file.read_bytes()).hexdigest()
            db.execute("""INSERT INTO photo_sides(photo_id,side,path,sha256,preview_path,preview_sha256,width,height)
                          VALUES(?,?,?,?,?,?,?,?)""", (fid, side, local, digest, local, digest, *args.size))
        return fid
    elif op == "finding":
        sid = source(db, args.title, args.text, "archive-record", group=args.group, url=args.url, reference=args.reference)
        status = "single-source" if args.identified else "hypothesis"
        assertion(db, [args.person], args.text, "archive", [sid], status, args.reason)
        db.execute("INSERT INTO archive_assessments VALUES(?,?,?,?)",
                   (args.person, sid, "identified" if args.identified else "possible", required(args.reason)))
        return sid
    elif op == "story":
        paragraph(db, args.person, args.text, args.section, [(sid,None) for sid in args.sources])
    elif op == "log":
        db.execute("""INSERT INTO search_log(person_id,title,query,scope,status,result,limitation)
                      VALUES(?,?,?,?,?,?,?)""", (args.person, args.title, args.query, args.scope, args.status, args.result, args.limit))
    elif op == "apply":
        apply_rows(db, args.file)


def inspect_db(db):
    if db.execute("PRAGMA foreign_key_check").fetchone() or db.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
        raise ValueError("SQLite integrity check failed")
    data = catalogue(db)
    validate(data)
    for p in data["people"]:
        if not re.fullmatch(r"P-[0-9]{4,}", p["id"]) or not p["name"].strip() or not p["key"].strip():
            raise ValueError("Check ID, name and viewer key")
        if p["livingStatus"] not in ("living","deceased","unknown") or (p["died"] and p["livingStatus"] == "living"):
            raise ValueError("Check living status and death date")
    for photo in data["photos"]:
        for side in photo["sides"]:
            for field, checksum in (("path", "sha256"), ("preview", "previewSha256")):
                local = (VIEW / side[field]).resolve()
                if not local.is_relative_to((VIEW / "media").resolve()) or not local.is_file():
                    raise ValueError("Missing local photo in private/viewer/media/")
                if hashlib.sha256(local.read_bytes()).hexdigest() != side[checksum]:
                    raise ValueError("Photo checksum mismatch")
    for src in data["sources"]:
        for field in ("path", "preview", "page", "originalVideo"):
            value = src.get(field)
            if value and not re.match(r"^https?://", value, re.I):
                if not value.startswith("media/") or ".." in Path(value).parts or "\\" in value:
                    raise ValueError("Use media/ paths or HTTP(S) links")
    return data


def write_viewer(data):
    app = VIEW / "app"
    app.mkdir(parents=True, exist_ok=True)
    (VIEW / "media").mkdir(exist_ok=True)
    for src in (ROOT / "app").iterdir():
        if src.suffix in (".js", ".css") and src.name != "tree-data.js":
            shutil.copyfile(src, app / src.name)
    html = (ROOT / "index.html").read_text(encoding="utf-8")
    (VIEW / "index.html").write_text(html.replace(" демонстраційної родини", ""), encoding="utf-8")
    render(data, app / "tree-data.js")


def run(args):
    creating = args.op == "init" or (args.op is None and not DB.exists())
    if creating:
        HOME.mkdir(mode=0o700, exist_ok=True)
        if DB.exists():
            raise ValueError("Дерево вже існує. Запустіть без init.")
        DB.touch(mode=0o600, exist_ok=False)
    elif not DB.is_file():
        raise ValueError("Спочатку запустіть python3 scripts/family.py")
    saved = False
    try:
        with closing(sqlite3.connect(DB)) as db:
            db.row_factory = sqlite3.Row
            db.execute("PRAGMA foreign_keys=ON")
            if creating:
                db.executescript((ROOT / "data/schema.sql").read_text(encoding="utf-8"))
            db.execute("BEGIN IMMEDIATE")
            if args.op == "list":
                show_people(db)
                for row in db.execute("SELECT source_id,source_title FROM sources ORDER BY source_id"):
                    print(*row)
                return
            if args.op not in ("check","build","path") and not creating:
                folder = HOME / "backups"
                folder.mkdir(exist_ok=True)
                backup = folder / datetime.now().strftime("%Y%m%d-%H%M%S-%f.sqlite")
                with closing(sqlite3.connect(DB)) as original, closing(sqlite3.connect(backup)) as copy:
                    original.backup(copy)
            result = update(db, args, creating)
            data = inspect_db(db)
            if args.op == "path":
                print(path(data, args.start, args.end, args.strict))
                return
            if args.op != "check":
                db.commit()
                saved = True
                write_viewer(data)
                print("Збережено.", result or "", "Відкрийте private/viewer/index.html")
            print("Людей:", len(data["people"]), "Зв’язків:", len(data["edges"]), "Джерел:", len(data["sources"]))
    except BaseException:
        if creating and not saved:
            DB.unlink(missing_ok=True)
        if saved:
            print("База збережена. Повторіть оновлення перегляду командою build.", file=sys.stderr)
        raise


def arguments():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="op")
    init = commands.add_parser("init").add_mutually_exclusive_group(required=True)
    init.add_argument("--name")
    init.add_argument("--demo", action="store_true")
    for op in ("list", "check", "build"):
        commands.add_parser(op)
    add_cmd = commands.add_parser("add")
    add_cmd.add_argument("name")
    add_cmd.add_argument("--to", required=True)
    add_cmd.add_argument("--as", dest="as_role", choices=KIN, required=True)
    add_cmd.add_argument("--branch", choices=["m","f","self"])
    add_cmd.add_argument("--born")
    add_cmd.add_argument("--source")
    link = commands.add_parser("link")
    link.add_argument("a")
    link.add_argument("kind", choices=["parent","spouse","sibling","stepparent","other"])
    link.add_argument("b")
    link.add_argument("--source", required=True)
    for cmd in (add_cmd, link):
        cmd.add_argument("--uncertain", action="store_true")
    edit = commands.add_parser("edit")
    edit.add_argument("person")
    for field in ("name","place","notes","born","died","alias","source"):
        edit.add_argument("--"+field, required=field == "source")
    edit.add_argument("--status", choices=["living","deceased","unknown"])
    memory = commands.add_parser("memory")
    memory.add_argument("person")
    memory.add_argument("--title", required=True)
    memory.add_argument("--text", required=True)
    memory.add_argument("--narrator")
    memory.add_argument("--group")
    photo = commands.add_parser("photo")
    photo.add_argument("people", nargs="+")
    photo.add_argument("--title", required=True)
    photo.add_argument("--caption", default="")
    photo.add_argument("--front", required=True)
    photo.add_argument("--back")
    photo.add_argument("--size", nargs=2, type=int, metavar=("WIDTH", "HEIGHT"), required=True)
    finding = commands.add_parser("finding")
    finding.add_argument("person")
    for field in ("title","text","reason","reference"):
        finding.add_argument("--"+field, required=True)
    finding.add_argument("--url", default="")
    finding.add_argument("--group")
    finding.add_argument("--identified", action="store_true")
    story = commands.add_parser("story")
    story.add_argument("person")
    story.add_argument("text")
    story.add_argument("--sources", nargs="+", required=True)
    story.add_argument("--section", default="")
    log = commands.add_parser("log")
    log.add_argument("person")
    for field in ("title","query","scope","result"):
        log.add_argument("--"+field, required=True)
    log.add_argument("--status", choices=["found","not-found","partial","catalog-only","access-blocked"], required=True)
    log.add_argument("--limit", default="")
    route = commands.add_parser("path")
    route.add_argument("start")
    route.add_argument("end")
    route.add_argument("--strict", action="store_true")
    commands.add_parser("apply").add_argument("file", type=Path)
    return parser.parse_args()


if __name__ == "__main__":
    try:
        run(arguments())
    except (ValueError, OSError, sqlite3.Error, KeyError, TypeError, EOFError, KeyboardInterrupt) as exc:
        sys.exit(f"Не вдалося завершити дію. {exc}")
