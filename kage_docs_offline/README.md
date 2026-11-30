# KAGE DOCS Offline

A local, offline-first document editor designed for Android/Pydroid 3 and desktop browsers. It uses only Python's standard library and browser-native JavaScript/HTML/CSS.

## Run in Pydroid 3

1. Download or clone this repository.
2. Open the `kage_docs_offline` folder in Pydroid 3.
3. Open `main.py` and tap Run.
4. Keep Pydroid running, then open **http://127.0.0.1:8080** in Chrome or another browser on the same device.
5. Documents are stored as JSON files in `kage_docs_offline/docs/`. Exported PDFs are placed in `kage_docs_offline/exports/`; on Android, the server also attempts to copy an export into `/storage/emulated/0/Download`.

No pip install is required. The server binds only to 127.0.0.1 and does not expose the editor to your Wi-Fi network.

## Included

- Offline local HTTP server and JSON document storage
- Create, open, rename, duplicate, delete and list documents
- Autosave to the local device, with a browser localStorage recovery copy when the server save fails
- Contenteditable rich-text editor with common formatting, headings, lists, alignment, indentation, colors, highlighting, undo/redo and find/replace
- Tables, image insertion (images are resized/compressed in the browser), page-break markers and horizontal rules
- Long bond, Letter, A4 and Legal page presets; margin and line-spacing settings
- Server-side PDF export using a small pure-Python PDF writer and Times-family PDF Base-14 fonts
- Mobile-responsive toolbar and editor; keyboard shortcuts on desktop

## Important current limitations

This is an offline word-processing prototype, not a full Google Docs replacement. PDF output currently uses standard Helvetica-family PDF fonts rather than a bundled Times New Roman font. Browser formatting is richer than the PDF renderer: embedded images are represented by a placeholder and tables are flattened into readable cell text rather than fully typeset; page-break markers are honored but complex pagination remains simplified. Page count in the editor is an estimate, not a paginated print preview. The editor supports adding/removing table rows and columns, and includes a Reset homework format control. Collaboration, comments, cloud sync, spell-check dictionaries, and DOCX import/export are not included. Use the browser's print dialog only as an additional option; the built-in PDF export is the supported export route.

## Data and backup

Back up the entire `docs/` directory. Each document is a separate UTF-8 JSON file. The application does not upload documents anywhere.

## API

- `GET /api/docs` — list documents
- `POST /api/docs` — create a document (JSON: `{"title":"..." }`)
- `GET /api/docs/<uuid>` — read a document
- `PUT /api/docs/<uuid>` — save a document
- `DELETE /api/docs/<uuid>` — delete a document
- `POST /api/docs/<uuid>/rename` — rename
- `POST /api/docs/<uuid>/duplicate` — duplicate
- `POST /api/docs/<uuid>/export` — generate PDF
- `GET /api/docs/<uuid>/export.pdf` — download generated PDF

## Test checklist

- [ ] Run `python -m unittest discover -s tests -v` from this folder.
- [ ] Start `python main.py`; verify the startup URL.
- [ ] Open the URL in Android Chrome and create a document.
- [ ] Type text, format a heading, apply bold and a list.
- [ ] Insert a table and an image.
- [ ] Wait for the Saved on device indicator.
- [ ] Stop and restart the server; verify the document remains.
- [ ] Rename and duplicate a document.
- [ ] Export a PDF and open it in a PDF viewer.
- [ ] Repeat the basic editor and PDF export checks on the actual Huawei/Pydroid device.

## Architecture

- `main.py`: local HTTP server, document storage, validation, and plain Python service functions.
- `pdf_engine.py`: dependency-free PDF generation.
- `static/index.html`: responsive editor UI and browser-side editing.
- `docs/`: created automatically for document JSON files.
- `exports/`: created automatically for generated PDFs.

The project includes a GitHub Actions workflow that checks Python syntax, runs the unit tests, and packages a downloadable ZIP artifact. A passing hosted check does not replace final testing on the target Android phone.
