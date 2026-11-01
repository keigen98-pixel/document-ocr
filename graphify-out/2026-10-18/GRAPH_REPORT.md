# Graph Report - Document OCR  (2026-10-18)

## Corpus Check
- 4 files · ~2,005 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 5 file(s) not represented in the graph (top: .traineddata 3, .spec 1, .bat 1)

## Summary
- 68 nodes · 99 edges · 12 communities (1 shown, 11 thin omitted)
- Extraction: 100% EXTRACTED · 0% INFERRED · 0% AMBIGUOUS
- Token cost: 0 input · 0 output

## Community Hubs (Navigation)
- OCREngineTests
- ocr_app.py
- OCRApp
- OCR-PDF Portable
- ocr_engine.py
- ocr_pdf
- tessdata_dir
- os

## God Nodes (most connected - your core abstractions)
1. `OCRApp` - 20 edges
2. `OCREngineTests` - 13 edges
3. `ocr_pdf()` - 5 edges
4. `tessdata_dir()` - 4 edges
5. `available_languages()` - 4 edges
6. `OCR-PDF Portable` - 4 edges
7. `unique_path()` - 3 edges
8. `main()` - 3 edges
9. `OCRCancelled` - 3 edges
10. `app_dir()` - 3 edges

## Surprising Connections (you probably didn't know these)
- `main()` --calls--> `OCRApp`  [EXTRACTED]
  ocr_app.py → ocr_app.py  _Bridges community 2 → community 1_
- `available_languages()` --calls--> `tessdata_dir()`  [EXTRACTED]
  ocr_engine.py → ocr_engine.py  _Bridges community 9 → community 10_
- `ocr_pdf()` --calls--> `tessdata_dir()`  [EXTRACTED]
  ocr_engine.py → ocr_engine.py  _Bridges community 9 → community 6_
- `ocr_pdf()` --calls--> `_open_as_pdf()`  [EXTRACTED]
  ocr_engine.py → ocr_engine.py  _Bridges community 5 → community 6_

## Import Cycles
- None detected.

## Communities (12 total, 11 thin omitted)

### Community 4 - "OCR-PDF Portable"
Cohesion: 0.40
Nodes (4): Cara pakai, Menambah bahasa lain, OCR-PDF Portable, Untuk developer

## Knowledge Gaps
- **3 isolated node(s):** `Cara pakai`, `Menambah bahasa lain`, `Untuk developer`
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 30 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **11 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `OCRApp` connect `OCRApp` to `.__init__`, `ocr_app.py`, `._poll_events`, `.add_files`?**
  _High betweenness centrality (0.413) - this node is a cross-community bridge._
- **What connects `Cara pakai`, `Menambah bahasa lain`, `Untuk developer` to the rest of the system?**
  _3 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Why does `OCREngineTests` connect `OCREngineTests` to `test_ocr_engine.py`?**
  _High betweenness centrality (0.311) - this node is a cross-community bridge._