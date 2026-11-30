# KAGE DOCS Offline

Offline-first local word processor for Pydroid 3 and desktop browsers. Python uses only the standard library; the editor is self-contained HTML/CSS/JavaScript with no CDN, web font, online API, or external script dependency.

## Install and run in Pydroid 3

1. Open repository KAGE-cpu/kage-ai on the feature/kage-docs-offline branch, or use the ZIP artifact after a successful GitHub Actions run.
2. Download and extract the kage_docs_offline folder on your phone.
3. In Pydroid 3, open main.py from that folder.
4. Tap Run. No pip installation is required.
5. Keep Pydroid running and open http://127.0.0.1:8080 in Chrome on the same phone.
6. In Chrome's three-dot menu, choose Add to Home screen.
7. Documents are saved in docs/. PDF exports are generated and validated before delivery. The server first saves a verified copy to `/storage/emulated/0/Download/KAGE DOCS/`; if that is not writable, it tries `/storage/emulated/0/Documents/Pydroid3/KAGE DOCS/Exports/`, then the project's `exports/` folder.
8. The export dialog confirms the exact server-side save path. The browser also receives a PDF download, so you can keep a second copy in the browser's Downloads location.

If the export fails, the app now displays the server's actual error and Pydroid prints the traceback in its console. Check that Pydroid has permission to write shared storage. On some Android/Pydroid versions, shared-storage access is restricted; the project-folder fallback and browser download remain available. The server binds only to 127.0.0.1 and is not exposed to other devices on Wi-Fi.

## Features

- Create, open, rename, duplicate, delete and list documents.
- Local disk autosave after edits and a persistent localStorage recovery copy.
- Rich-text editor: headings, bold, italic, underline, strike, font family/size, text colour, highlight, alignment, lists, indent/outdent, undo/redo, find/replace and clear formatting.
- Tables with row/column add/remove; gallery image insertion compressed to JPEG in the browser; page breaks and horizontal rules.
- Homework defaults: long bond 8.5 × 13 in, 1-inch margins, Times New Roman 12 pt, 1.5 line spacing, justified text.
- Letter, A4 and Legal page setup, zoom, word count and estimated page count.
- Local PDF preview and browser download.
- REST API and reusable Python service functions for a future MCP adapter.

## PDF/font limitations — check the PDF before submitting

The writer is pure Python and uses PDF Base-14 fonts: Times-Roman/Bold/Italic/BoldItalic; Arial maps to Helvetica; Courier New maps to Courier; Georgia is mapped to the Times family. It does not embed Microsoft Times New Roman. It now uses the standard Times AFM advance widths for ASCII characters 32–126 in all four Times faces. Extended WinAnsi glyph widths use conservative fallback metrics. Helvetica regular/bold ASCII advances use standard AFM widths; oblique variants share the corresponding upright advances. Unsupported Unicode is mapped to a close WinAnsi punctuation character or ?. PDF viewers supply the Base-14 fonts; appearance can vary slightly by viewer.

The PDF renderer supports paragraphs, headings, lists, mixed run styling, text colour, highlight, underline/strike, bordered editable table cells with wrapped text and run formatting, JPEG images, manual page breaks, optional page numbers, wrapping and justified non-final lines. It is a lightweight writer, not a full desktop publishing engine: complex table layout, image anchoring, widow/orphan control, exact browser/PDF pagination and page-number placement are not yet equivalent to Google Docs. The on-screen page count is an estimate. Always inspect the exported PDF. The test suite includes regression checks for table-cell text, font-face selection, page size, empty exports and multi-page output.

## Storage and canonical format

Each file in docs/ is one UTF-8 JSON document. The canonical content is typed blocks (paragraph, heading, list, table, image, pagebreak, hr) with formatted text runs. Browser contenteditable HTML is an editing view only; the API stores JSON blocks. Earlier prototype HTML documents are migrated when read.

Back up the complete docs/ directory. Nothing is uploaded to a cloud service.

## API

- GET /api/docs — list documents
- POST /api/docs — create a document
- GET /api/docs/<uuid> — retrieve canonical JSON
- PUT /api/docs/<uuid> — validate and save canonical JSON
- DELETE /api/docs/<uuid> — delete a document
- POST /api/docs/<uuid>/rename — rename
- POST /api/docs/<uuid>/duplicate — duplicate
- POST /api/docs/<uuid>/export — return generated PDF bytes
- GET /api/docs/<uuid>/export.pdf — return PDF bytes for inline preview

Reusable functions in main.py: list_documents, create_document, get_document, delete_document, rename_document, append_block, insert_block, replace_text, apply_style_to_range, set_settings and export_pdf.

## Future MCP connection

Do not expose an MCP server in this version. Later, create a separate MCP adapter that imports the functions above and registers one MCP tool per function. Keep validation and storage in main.py; the MCP adapter should call those functions rather than duplicate document logic. The HTTP API and future MCP layer will share the same JSON model and operations.

## QA checklist (run on your phone)

1. [ ] Start main.py in Pydroid 3 and open the localhost URL in Chrome.
2. [ ] Create a document and confirm long bond, Times New Roman 12, 1-inch margins, 1.5 spacing and justified alignment.
3. [ ] Type paragraphs; apply headings, bold, italic, underline, colour and highlight.
4. [ ] Add numbered and bulleted lists; test indent and outdent.
5. [ ] Insert a table; add and remove a row and a column.
6. [ ] Insert a gallery photo and verify it remains after saving and reopening.
7. [ ] Insert a page break and horizontal rule; test find/replace and undo/redo.
8. [ ] Wait for Saved on device, stop and restart Pydroid, then reopen the document.
9. [ ] Export and preview the PDF; check paper size, margins, wrapping, image/table appearance and filename.
10. [ ] Repeat on desktop Chrome/Firefox and test offline after initial setup.

## Files

- main.py — local server, validation, storage, tools layer and HTTP API.
- pdf_engine.py — pure-Python PDF writer.
- static/index.html — self-contained editor.
- docs/ and exports/ — created automatically at runtime.

GitHub Actions is configured to compile Python, run unit tests and package a ZIP. Check for a completed successful workflow before treating the ZIP as verified. Hosted tests do not replace physical testing on the Huawei/Pydroid device.
