# Graph Report - Document OCR  (2026-10-19)

## Corpus Check
- 7 files · ~4,493 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 5 file(s) not represented in the graph (top: .traineddata 3, .spec 1, .bat 1)

## Summary
- 158 nodes · 304 edges · 6 communities (3 shown, 3 thin omitted)
- Extraction: 98% EXTRACTED · 2% INFERRED · 0% AMBIGUOUS · INFERRED: 5 edges (avg confidence: 0.93)
- Token cost: 0 input · 0 output

## Community Hubs (Navigation)
- OCREngineTests
- pdf_tools_app.py
- BatchTab
- CompressTests
- pdf_common.py
- ocr_engine.py

## God Nodes (most connected - your core abstractions)
1. `BatchTab` - 26 edges
2. `OCREngineTests` - 19 edges
3. `ocr_pdf()` - 13 edges
4. `compress_pdf()` - 13 edges
5. `CompressTests` - 13 edges
6. `OCRTab` - 10 edges
7. `InvalidInputError` - 9 edges
8. `_detect_rotation()` - 8 edges
9. `OperationCancelled` - 8 edges
10. `open_as_pdf()` - 8 edges

## Surprising Connections (you probably didn't know these)
- `Untuk developer` --references--> `BatchTab`  [INFERRED]
  README.md → pdf_tools_app.py
- `Untuk developer` --references--> `OCRTab`  [INFERRED]
  README.md → pdf_tools_app.py
- `Untuk developer` --references--> `CompressTab`  [INFERRED]
  README.md → pdf_tools_app.py
- `BatchTab` --uses--> `OperationCancelled`  [INFERRED]
  pdf_tools_app.py → pdf_common.py
- `default_output_path()` --calls--> `output_path_for()`  [EXTRACTED]
  ocr_engine.py → pdf_common.py

## Import Cycles
- None detected.

## Communities (6 total, 3 thin omitted)

### Community 1 - "pdf_tools_app.py"
Cohesion: 0.07
Nodes (12): describe_error(), unique_path(), App, CompressTab, format_size(), main(), OCRTab, Menambah bahasa OCR lain (+4 more)

### Community 6 - "pdf_common.py"
Cohesion: 0.12
Nodes (14): atomic_save(), check_input_exists(), check_not_same_file(), commit_temp(), discard_temp(), InvalidInputError, MissingFileError, open_as_pdf() (+6 more)

### Community 7 - "ocr_engine.py"
Cohesion: 0.12
Nodes (13): app_dir(), available_languages(), default_output_path(), _detect_rotation(), _looks_like_upright_data(), _looks_upright(), _ocr_page_bytes(), ocr_pdf() (+5 more)

## Knowledge Gaps
- **3 isolated node(s):** `Tab OCR (PDF Searchable)`, `Tab Kompres PDF`, `Menambah bahasa OCR lain`
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 62 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **3 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `BatchTab` connect `BatchTab` to `pdf_tools_app.py`, `pdf_common.py`?**
  _High betweenness centrality (0.285) - this node is a cross-community bridge._
- **Are the 2 inferred relationships involving `BatchTab` (e.g. with `OperationCancelled` and `Untuk developer`) actually correct?**
  _`BatchTab` has 2 INFERRED edges - model-reasoned connections that need verification._
- **What connects `Tab OCR (PDF Searchable)`, `Tab Kompres PDF`, `Menambah bahasa OCR lain` to the rest of the system?**
  _3 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `pdf_tools_app.py` be split into smaller, more focused modules?**
  _Cohesion score 0.06666666666666667 - nodes in this community are weakly interconnected._
- **Why does `OCREngineTests` connect `OCREngineTests` to `ocr_engine.py`?**
  _High betweenness centrality (0.235) - this node is a cross-community bridge._
- **Should `BatchTab` be split into smaller, more focused modules?**
  _Cohesion score 0.11956521739130435 - nodes in this community are weakly interconnected._
- **Why does `CompressTests` connect `CompressTests` to `pdf_common.py`?**
  _High betweenness centrality (0.167) - this node is a cross-community bridge._