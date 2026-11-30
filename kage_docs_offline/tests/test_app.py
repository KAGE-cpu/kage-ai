import sys, tempfile, unittest, re
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import main
from pdf_engine import render_pdf

class KageDocsTests(unittest.TestCase):
    def test_homework_defaults_and_json_roundtrip(self):
        d=main.create_document("Homework")
        try:
            self.assertEqual(d["settings"]["paper"],"long")
            self.assertEqual(d["settings"]["margins"],{"top":1,"right":1,"bottom":1,"left":1})
            self.assertEqual(d["settings"]["font"],"Times New Roman")
            self.assertEqual(d["settings"]["size"],12)
            self.assertEqual(d["settings"]["lineSpacing"],1.5)
            self.assertEqual(d["settings"]["align"],"justify")
            d["blocks"]=[{"type":"paragraph","align":"justify","runs":[{"text":"Hello","bold":True},{"text":" world","italic":True,"color":"#112233"}]}]
            saved=main._save(d); loaded=main.get_document(saved["id"])
            self.assertEqual(loaded["blocks"][0]["runs"][0]["text"],"Hello")
            self.assertTrue(loaded["blocks"][0]["runs"][0]["bold"])
            self.assertEqual(loaded["blocks"][0]["runs"][1]["color"],"#112233")
        finally: main.delete_document(d["id"])

    def test_validation_and_legacy_migration(self):
        d=main.normalize_doc({"title":"../bad","settings":{"paper":"nonsense","size":100,"lineSpacing":9},
          "blocks":[{"type":"paragraph","runs":[{"text":"x","color":"javascript:alert(1)"}]}]})
        self.assertNotIn("/",d["title"])
        self.assertEqual(d["settings"]["paper"],"long")
        self.assertEqual(d["settings"]["size"],72)
        self.assertEqual(d["settings"]["lineSpacing"],2)
        self.assertNotIn("color",d["blocks"][0]["runs"][0])
        migrated=main.normalize_doc({"html":"<p>Old <b>document</b></p>"})
        self.assertTrue(migrated["blocks"])
        self.assertEqual(migrated["blocks"][0]["type"],"paragraph")

    def test_tools_insert_replace_duplicate(self):
        d=main.create_document("Tools")
        try:
            main.append_block(d["id"],{"type":"paragraph","runs":[{"text":"one two"}]})
            main.insert_block(d["id"],0,{"type":"heading","level":1,"runs":[{"text":"Title"}]})
            main.replace_text(d["id"],"one","three")
            copy=main.duplicate_document(d["id"])
            self.assertEqual(len(main.get_document(d["id"])["blocks"]),2)
            self.assertEqual(main.get_document(d["id"])["blocks"][1]["runs"][0]["text"],"three two")
            self.assertNotEqual(copy["id"],d["id"])
            main.delete_document(copy["id"])
        finally: main.delete_document(d["id"])

    def test_pdf_long_bond_and_multi_page(self):
        blocks=[{"type":"paragraph","align":"justify","runs":[{"text":("This is a paragraph with multiple words to exercise real word spacing and wrapping. ")*180}]}]
        d={"title":"PDF","settings":main.DEFAULT_SETTINGS,"blocks":blocks}
        with tempfile.TemporaryDirectory() as folder:
            p=Path(folder)/"test.pdf"; render_pdf(d,p); raw=p.read_bytes()
            self.assertTrue(raw.startswith(b"%PDF-1.4"))
            self.assertIn(b"/MediaBox [0 0 612.00 936.00]",raw)
            self.assertIn(b"%%EOF",raw)
            self.assertGreater(len(re.findall(rb"/Type /Page ",raw)),1)

    def test_empty_document_exports(self):
        with tempfile.TemporaryDirectory() as folder:
            p=Path(folder)/"empty.pdf"
            render_pdf({"settings":main.DEFAULT_SETTINGS,"blocks":[]},p)
            self.assertTrue(p.read_bytes().startswith(b"%PDF-1.4"))

if __name__=="__main__": unittest.main()
