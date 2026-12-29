import io
import re
import shlex
import json
import sqlite3
import sys
import tempfile
import unittest
from contextlib import closing, redirect_stdout, redirect_stderr
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import family


class FamilyTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        home = Path(tmp.name) / "private"
        settings = patch.multiple(family, HOME=home, DB=home / "family-tree.sqlite", VIEW=home / "viewer")
        settings.start()
        self.addCleanup(settings.stop)

    def call(self, *args, answers=""):
        out = io.StringIO()
        with patch.object(sys, "argv", ["family.py", *args]), patch.object(sys, "stdin", io.StringIO(answers)), redirect_stdout(out):
            family.run(family.arguments())
        return out.getvalue()

    def data(self):
        js = (family.VIEW / "app/tree-data.js").read_text(encoding="utf-8")
        return json.loads(js.split("window.FAMILY_TREE = ")[1].rstrip(";\n"))

    def batch(self, rows):
        file = family.HOME / "records.json"
        file.write_text(json.dumps(rows))
        self.call("apply", str(file))

    def test_wizard_and_reopen(self):
        self.call(answers="Марта\n1\n1\nГанна\n1954\nСпогад\nтак\n\n")
        self.call(answers="2\n2\nІван\n\n\nні\n\n")
        data = self.data()
        self.assertEqual([p["level"] for p in data["people"]], [0,-1,-2])
        self.assertEqual([e["uncertain"] for e in data["edges"]], [False,True])
        self.assertIn("Ганна", self.call("path","P-0001","P-0003"))
        self.assertIn("не знайдено", self.call("path","P-0001","P-0003","--strict"))
        self.assertIn("1954", self.call("list"))
        self.assertNotIn("демонстраційної", (family.VIEW / "index.html").read_text())
        with self.assertRaises(ValueError):
            self.call("init","--demo")
        self.assertEqual(data,self.data())
        with closing(sqlite3.connect(next((family.HOME / "backups").glob("*.sqlite")))) as db:
            self.assertEqual(2, db.execute("SELECT count(*) FROM people").fetchone()[0])

    def test_documented_walkthrough(self):
        guide = (family.ROOT / "docs/database.md").read_text(encoding="utf-8")
        for command in re.findall(r"^python3 scripts/family.py (.+)$", guide, re.M):
            if command.startswith("photo "):
                (family.VIEW / "media/family.jpg").write_bytes(b"fixture")
            self.call(*shlex.split(command))
        self.batch(json.loads(guide.split("```json")[1].split("```")[0]))
        data = self.data()
        self.assertEqual(["A-0003"],data["geography"]["events"][0]["sourceIds"])
        self.assertEqual(3, len(data["people"]))
        self.assertEqual("Іван", data["people"][2]["name"])

    def test_demo(self):
        self.call("init","--demo")
        data = self.data()
        self.assertEqual((10,14,2,10), tuple(map(len, (data["people"],data["edges"],data["lineages"],data["geography"]["events"]))))
        self.assertIn("Дарина", self.call("path","P-0001","P-0010"))
        with closing(sqlite3.connect(family.DB)) as db:
            self.assertEqual(14,db.execute("SELECT count(*) FROM relationship_claims JOIN claim_sources USING(claim_id)").fetchone()[0])
        self.call("build")
        self.assertEqual(data,self.data())

    def test_invalid_graph_rollback(self):
        self.call("init","--name","Іван")
        self.call("add","Ліда","--to","P-0001","--as","mother","--source","Спогад")
        self.call("add","Марко","--to","P-0001","--as","sibling")
        self.call("link","P-0002","parent","P-0003","--source","Лист")
        before = self.data()
        for a, kind, b in [("1","parent","2"),("1","spouse","1"),("1","sibling","3"),("2","parent","9")]:
            with self.assertRaises((ValueError,sqlite3.IntegrityError)):
                self.call("link","P-000"+a,kind,"P-000"+b,"--source","Сумнів")
        with self.assertRaises(sqlite3.IntegrityError):
            self.call("story","P-0002","Текст","--sources","A-9999")
        self.call("build")
        self.assertEqual(before,self.data())

    def test_research(self):
        self.call("init","--name","Яна")
        self.call("edit","P-0001","--born","03.02.1980","--source","Лист","--alias","Янка")
        self.call("story","P-0001","Народилась узимку.","--sources","A-0001")
        self.call("log","P-0001","--title","Книга","--query","Яна","--scope","с. 1","--result","Збігів немає","--status","partial")
        finding = ("finding","P-0001","--title","Запис","--reference","арк. 2","--text","Яна","--reason","Оцінка")
        self.call(*finding)
        self.call(*finding,"--identified")
        p = self.data()["people"][0]
        self.assertEqual(([1],[2]), (p["possibleArchives"],p["confirmedArchives"]))
        self.assertEqual(0,p["history"]["summary"][0]["refs"][0]["source"])
        self.assertEqual("partial",p["searches"][0]["status"])
        self.assertEqual("03.02.1980",p["born"])
        with self.assertRaises(ValueError):
            self.call("edit","P-0001","--born","31.02.1999","--source","Описка")

    def test_extended_records(self):
        self.call("init","--demo")
        self.call("finding","P-0001","--title","Інша версія","--reference","арк. 3","--text","Згадка","--reason","Тезка")
        self.batch({"relationship_sources":[dict(relationship_id="R-0001",source_id="A-0002",role="contradiction")],
                    "person_professions":[dict(person_id="P-0001",display_order=0,tag="Кухар",summary="Кухар",narrative="Готувала.")],
                    "profession_sources":[dict(profession_id=1,source_id="A-0001")]})
        for side in ("front","back"):
            (family.VIEW / "media" / (side+".jpg")).write_bytes(side.encode())
        self.call("photo","P-0001","P-0002","--title","Фото","--front","media/front.jpg","--back","media/back.jpg","--size","20","40")
        data = self.data()
        self.assertEqual(2,len(data["photos"][0]["sides"]))
        self.assertEqual("Кухар",data["people"][0]["professions"][0]["tag"])
        edge = data["edges"][0]
        self.assertEqual(([0],[1],True),(edge["refs"],edge["contradictions"],edge["uncertain"]))

    def test_narrator(self):
        self.call("init","--name","Марта")
        self.call("add","Іван","--as","father","--to","P-0001")
        self.call("memory","P-0001","--title","Інтерв’ю","--text","Перший клас","--narrator","P-0002")
        self.call("story","P-0001","Зі слів тата","--section","Дитинство","--sources","A-0001")
        self.assertEqual("P-0002",self.data()["sources"][0]["contributors"][0]["key"])
        self.assertEqual("Дитинство",self.data()["people"][0]["history"]["sections"][0]["title"])

    def test_view_failure_recovery(self):
        with patch.object(family,"write_viewer",side_effect=OSError("disk full")), redirect_stderr(io.StringIO()):
            with self.assertRaises(OSError):
                self.call("init","--name","Соломія")
        self.call("build")
        self.assertEqual("Соломія",self.data()["people"][0]["name"])

    def test_cancelled_setup(self):
        with self.assertRaises(EOFError):
            self.call(answers="Початок\n")
        self.assertFalse(family.DB.exists())
        self.call("init","--name","Марта")
        self.call("check")
        self.assertEqual(1,len(self.data()["people"]))


if __name__ == "__main__":
    unittest.main()
