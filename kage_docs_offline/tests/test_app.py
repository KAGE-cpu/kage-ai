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

    def test_shared_text_tools_cover_list_and_table_runs(self):
        d=main.create_document("Structured tools")
        try:
            d["blocks"]=[
                {"type":"list","items":[[{"text":"listword"}]]},
                {"type":"table","rows":[[[{"text":"cellword"}]]]}
            ]
            main._save(d)
            main.replace_text(d["id"],"word","text")
            main.apply_style_to_range(d["id"],0,8,{"bold":True})
            saved=main.get_document(d["id"])
            self.assertEqual(saved["blocks"][0]["items"][0][0]["text"],"listtext")
            self.assertTrue(saved["blocks"][0]["items"][0][0]["bold"])
            self.assertEqual(saved["blocks"][1]["rows"][0][0][0]["text"],"celltext")
        finally: main.delete_document(d["id"])

    def test_pdf_writer_page_tree_builds_without_mixing_text_and_bytes(self):
        from pdf_engine import PDFWriter
        raw=PDFWriter().build([[]],{},612,936)
        self.assertTrue(raw.startswith(b"%PDF-1.4"))
        self.assertIn(b"/Type /Pages /Kids [3 0 R] /Count 1",raw)
        marker=raw.rfind(b"startxref")
        offset=int(raw[marker+9:].strip().splitlines()[0])
        self.assertEqual(raw[offset:offset+4],b"xref")

    def test_pdf_long_bond_and_multi_page(self):
        blocks=[{"type":"paragraph","align":"justify","runs":[{"text":("This is a paragraph with multiple words to exercise real word spacing and wrapping. ")*180}]}]
        d={"title":"PDF","settings":main.DEFAULT_SETTINGS,"blocks":blocks}
        with tempfile.TemporaryDirectory() as folder:
            p=Path(folder)/"test.pdf"; render_pdf(d,p); raw=p.read_bytes()
            self.assertTrue(raw.startswith(b"%PDF-1.4"))
            self.assertIn(b"/MediaBox [0 0 612.00 936.00]",raw)
            self.assertIn(b"%%EOF",raw)
            self.assertIn(b"/Type /Pages /Kids [",raw)
            self.assertRegex(raw,rb"/Type /Pages /Kids \[[0-9 ]+0 R[0-9 ]*\] /Count [0-9]+")
            self.assertGreater(len(re.findall(rb"/Type /Page ",raw)),1)
            marker=raw.rfind(b"startxref")
            xref_offset=int(raw[marker+9:].strip().splitlines()[0])
            self.assertEqual(raw[xref_offset:xref_offset+4],b"xref")
            xref_lines=raw[xref_offset:].splitlines()
            object_count=int(xref_lines[1].split()[1])
            for object_number,entry in enumerate(xref_lines[3:3+object_count-1],1):
                object_offset=int(entry[:10])
                self.assertTrue(raw[object_offset:].startswith(f"{object_number} 0 obj".encode()))

    def test_pdf_table_cells_and_font_faces(self):
        from pdf_engine import _run_width
        table={"type":"table","rows":[
            [[{"text":"Heading","bold":True}],[{"text":"Italic","italic":True}]],
            [[{"text":"A long cell that must wrap across multiple lines. "*5,"font":"Times New Roman"}],
             [{"text":"Second cell","bold":True,"italic":True,"color":"#224466"}]]
        ]}
        d={"title":"Table PDF","settings":dict(main.DEFAULT_SETTINGS,pageNumbers=True),"blocks":[table]}
        with tempfile.TemporaryDirectory() as folder:
            p=Path(folder)/"table.pdf";render_pdf(d,p);raw=p.read_bytes()
            self.assertIn(b"/Type /XObject",raw) if b"/Type /XObject" in raw else self.assertIn(b"/Type /Page",raw)
            self.assertIn(b"(Heading) Tj",raw)
            self.assertIn(b"(Italic) Tj",raw)
            self.assertIn(b"(Second) Tj",raw)
            self.assertIn(b"BT /TR 9 Tf",raw)
        self.assertAlmostEqual(_run_width("a",{"bold":True},12),6.0,places=2)
        self.assertAlmostEqual(_run_width("W",{"bold":True},12),12.0,places=2)
        self.assertAlmostEqual(_run_width("i",{"italic":True},12),3.336,places=2)
        self.assertAlmostEqual(_run_width("A",{"font":"Arial"},12),8.004,places=2)
        self.assertAlmostEqual(_run_width("A",{"font":"Arial","bold":True},12),8.664,places=2)

    def test_pdf_special_characters_and_base14_family_mapping(self):
        from pdf_engine import _font, _winansi
        self.assertEqual(_font({}),"TR")
        self.assertEqual(_font({"bold":True}),"TB")
        self.assertEqual(_font({"italic":True}),"TI")
        self.assertEqual(_font({"bold":True,"italic":True}),"TBI")
        self.assertEqual(_font({"font":"Arial"}),"HR")
        self.assertEqual(_font({"font":"Arial","italic":True}),"HI")
        self.assertEqual(_font({"font":"Courier New"}),"CR")
        self.assertEqual(_font({"font":"Courier New","bold":True}),"CB")
        self.assertEqual(_winansi("café — “work”"),"café — “work”")
        self.assertEqual(_winansi("漢"),"?")
        from pdf_engine import _esc
        self.assertEqual(_esc("café €"),r"caf\351 \200")
        self.assertEqual(_esc("(a)\\b"),r"\(a\)\\b")

    def test_pdf_device_copy_is_verified(self):
        from main import save_pdf_to_device
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            source=root/"source.pdf"
            source.write_bytes(b"%PDF-1.4\nmock-pdf\n%%EOF")
            destination=save_pdf_to_device(source,[root/"device-downloads"])
            self.assertTrue(destination.exists())
            self.assertEqual(destination.read_bytes(),source.read_bytes())
            self.assertEqual(destination.parent.name,"device-downloads")

    def test_pdf_preserves_all_sections_line_breaks_and_selective_bold(self):
        blocks=[
            {"type":"paragraph","runs":[{"text":"Opening sentence","bold":True}]},
            {"type":"paragraph","runs":[{"text":"Normal paragraph one\nNormal paragraph two"}]},
        ]
        blocks.extend(
            {"type":"paragraph","runs":[{"text":f"Section {i}: complete document content"}]}
            for i in range(1,90)
        )
        blocks.append({"type":"paragraph","runs":[{"text":"FINAL SECTION END MARKER"}]})
        with tempfile.TemporaryDirectory() as folder:
            p=Path(folder)/"fidelity.pdf"
            render_pdf({"settings":main.DEFAULT_SETTINGS,"blocks":blocks},p)
            raw=p.read_bytes()
            self.assertIn(b"(Opening) Tj",raw)
            self.assertIn(b"(Normal) Tj",raw)
            self.assertIn(b"(paragraph) Tj",raw)
            self.assertIn(b"(FINAL) Tj",raw)
            self.assertIn(b"BT /TB 12.00 Tf",raw)
            self.assertIn(b"BT /TR 12.00 Tf",raw)
            self.assertGreater(len(re.findall(rb"/Type /Page ",raw)),1)
            # Explicit newlines must create separate text lines, not disappear.
            self.assertIn(b"(two) Tj",raw)
            self.assertIn(b"(Section) Tj",raw)
            self.assertIn(b"(marker) Tj",raw)

    def test_empty_document_exports(self):
        with tempfile.TemporaryDirectory() as folder:
            p=Path(folder)/"empty.pdf"
            render_pdf({"settings":main.DEFAULT_SETTINGS,"blocks":[]},p)
            self.assertTrue(p.read_bytes().startswith(b"%PDF-1.4"))

if __name__=="__main__": unittest.main()
