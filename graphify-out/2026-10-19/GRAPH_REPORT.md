# Graph Report - Document OCR  (2026-10-18)

## Corpus Check
- 4 files · ~3,025 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 5 file(s) not represented in the graph (top: .traineddata 3, .spec 1, .bat 1)

## Summary
- 95 nodes · 155 edges · 9 communities (5 shown, 4 thin omitted)
- Extraction: 100% EXTRACTED · 0% INFERRED · 0% AMBIGUOUS
- Token cost: 0 input · 0 output

## Community Hubs (Navigation)
- OCREngineTests
- ocr_app.py
- OCRApp
- ocr_pdf
- OCR-PDF Portable
- ocr_engine.py
- OCRError
- test_ocr_engine.py
- _detect_rotation

## God Nodes (most connected - your core abstractions)
1. `OCRApp` - 20 edges
2. `OCREngineTests` - 19 edges
3. `ocr_pdf()` - 13 edges
4. `_detect_rotation()` - 8 edges
5. `OCRError` - 5 edges
6. `InvalidInputError` - 5 edges
7. `_ocr_page_bytes()` - 5 edges
8. `_text_score()` - 5 edges
9. `MissingFileError` - 4 edges
10. `tessdata_dir()` - 4 edges

## Surprising Connections (you probably didn't know these)
- `main()` --calls--> `OCRApp`  [EXTRACTED]
  ocr_app.py → ocr_app.py  _Bridges community 2 → community 1_
- `ocr_pdf()` --calls--> `OCRCancelled`  [EXTRACTED]
  ocr_engine.py → ocr_engine.py  _Bridges community 6 → community 3_
- `ocr_pdf()` --calls--> `tessdata_dir()`  [EXTRACTED]
  ocr_engine.py → ocr_engine.py  _Bridges community 7 → community 3_
- `_detect_rotation()` --calls--> `_ocr_page_bytes()`  [EXTRACTED]
  ocr_engine.py → ocr_engine.py  _Bridges community 3 → community 8_

## Import Cycles
- None detected.

## Communities (9 total, 4 thin omitted)

### Community 3 - "ocr_pdf"
Cohesion: 0.33
Nodes (5): InvalidInputError, _ocr_page_bytes(), ocr_pdf(), _open_as_pdf(), _pdf_text()

### Community 4 - "OCR-PDF Portable"
Cohesion: 0.40
Nodes (4): Cara pakai, Menambah bahasa lain, OCR-PDF Portable, Untuk developer

### Community 6 - "OCRError"
Cohesion: 0.33
Nodes (3): MissingFileError, OCRCancelled, OCRError

### Community 7 - "test_ocr_engine.py"
Cohesion: 0.20
Nodes (3): app_dir(), available_languages(), tessdata_dir()

### Community 8 - "_detect_rotation"
Cohesion: 0.29
Nodes (4): _detect_rotation(), _looks_like_upright_data(), _looks_upright(), _text_score()

## Knowledge Gaps
- **3 isolated node(s):** `Cara pakai`, `Menambah bahasa lain`, `Untuk developer`
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 39 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **4 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `OCREngineTests` connect `OCREngineTests` to `test_ocr_engine.py`?**
  _High betweenness centrality (0.346) - this node is a cross-community bridge._
- **What connects `Cara pakai`, `Menambah bahasa lain`, `Untuk developer` to the rest of the system?**
  _3 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Why does `OCRApp` connect `OCRApp` to `ocr_app.py`?**
  _High betweenness centrality (0.317) - this node is a cross-community bridge._
- **Why does `ocr_pdf()` connect `ocr_pdf` to `_detect_rotation`, `ocr_engine.py`, `OCRError`, `test_ocr_engine.py`?**
  _High betweenness centrality (0.030) - this node is a cross-community bridge._