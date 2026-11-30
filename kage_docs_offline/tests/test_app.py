import sys, tempfile, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import main
from pdf_engine import render_pdf

class KageDocsTests(unittest.TestCase):
    def test_document_roundtrip_and_sanitization(self):
        d=main.create_document("Unit test")
        try:
            d["html"]='<p>Hello <b>world</b></p><script>alert(1)</script>'
            saved=main.save_doc(d)
            loaded=main.get_document(saved["id"])
            self.assertIn("Hello",loaded["html"])
            self.assertNotIn("<script>",loaded["html"])
            self.assertEqual(loaded["title"],"Unit test")
        finally:
            main.delete_document(d["id"])

    def test_pdf_generation(self):
        d={"title":"PDF test","settings":main.DEFAULT_SETTINGS,
           "html":"<h1>Test document</h1><p>A paragraph with enough words to verify that the PDF engine emits readable content.</p>"}
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/"test.pdf"
            render_pdf(d,path)
            payload=path.read_bytes()
            self.assertTrue(payload.startswith(b"%PDF-1.4"))
            self.assertIn(b"%%EOF",payload)
            self.assertGreater(len(payload),400)

    def test_settings_bounds(self):
        d=main.normalize_doc({"settings":{"size":100,"lineSpacing":8,"paper":"unknown"}})
        self.assertEqual(d["settings"]["size"],72)
        self.assertEqual(d["settings"]["lineSpacing"],3)
        self.assertEqual(d["settings"]["paper"],"long")

if __name__=="__main__": unittest.main()
