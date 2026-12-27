# Graph Report - Document OCR  (2026-12-27)

## Corpus Check
- 29 files · ~19,466 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 10 file(s) not represented in the graph (top: (none) 3, .traineddata 3, .bat 2)

## Summary
- 562 nodes · 1155 edges · 31 communities (14 shown, 17 thin omitted)
- Extraction: 98% EXTRACTED · 2% INFERRED · 0% AMBIGUOUS · INFERRED: 28 edges (avg confidence: 0.9)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `46969546`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- OCREngineTests
- pdf_tools_app.py
- BatchTab
- CompressTests
- MergeTests
- pdf_common.py
- duplicate_finder.py
- File Tools Portable
- test_video_compress.py
- MinSizeSkipTests
- ImageCompressTests
- DuplicateTab
- DuplicateFinderTests
- ImageTab
- MergeTab
- OCRTab
- duplicates.rs
- batch.rs
- DuplicateTab
- images.rs
- _detect_rotation
- file-tools
- ImageFeature
- ImageConvertTests
- ConvertTab
- video_compress.py
- image_compress.py
- format_size

## God Nodes (most connected - your core abstractions)
1. `BatchTab` - 32 edges
2. `InvalidInputError` - 22 edges
3. `OCREngineTests` - 19 edges
4. `DuplicateTab` - 18 edges
5. `OperationCancelled` - 17 edges
6. `compress_image()` - 17 edges
7. `DuplicateTab` - 17 edges
8. `ImageFeature` - 15 edges
9. `ImageCompressTests` - 15 edges
10. `check_input_exists()` - 14 edges

## Surprising Connections (you probably didn't know these)
- `Fase 5 — OCR penuh` --references--> `_detect_rotation()`  [INFERRED]
  rust/ROADMAP.md → ocr_engine.py
- `DuplicateFinderTests` --uses--> `OperationCancelled`  [INFERRED]
  tests/test_duplicate_finder.py → pdf_common.py
- `ImageConvertTests` --uses--> `InvalidInputError`  [INFERRED]
  tests/test_image_convert.py → pdf_common.py
- `Untuk developer` --references--> `BatchTab`  [INFERRED]
  README.md → pdf_tools_app.py
- `Untuk developer` --references--> `OCRTab`  [INFERRED]
  README.md → pdf_tools_app.py

## Import Cycles
- None detected.

## Communities (31 total, 17 thin omitted)

### Community 1 - "pdf_tools_app.py"
Cohesion: 0.15
Nodes (4): main(), ConvertTabTests, DuplicateTabTests, RestoreTests

### Community 5 - "pdf_common.py"
Cohesion: 0.11
Nodes (17): app_dir(), available_languages(), default_output_path(), _ocr_page_bytes(), ocr_pdf(), _pdf_text(), tessdata_dir(), atomic_save() (+9 more)

### Community 6 - "duplicate_finder.py"
Cohesion: 0.12
Nodes (12): file_hash(), find_duplicates(), move_duplicates(), order_group(), scan(), write_report(), distance(), main() (+4 more)

### Community 7 - "File Tools Portable"
Cohesion: 0.18
Nodes (10): Cara Download & Menjalankan (Windows), File Tools Portable, Menambah bahasa OCR lain, Tab Cari Duplikat, Tab Gabung PDF, Tab Kompres Gambar, Tab Kompres PDF, Tab Kompres Video (+2 more)

### Community 8 - "test_video_compress.py"
Cohesion: 0.22
Nodes (5): make_video(), video_size(), VideoCompressTests, _ffmpeg(), probe_duration()

### Community 13 - "ImageTab"
Cohesion: 0.15
Nodes (5): App, CompressTab, ImageTab, VideoTab, Untuk developer

### Community 16 - "duplicates.rs"
Cohesion: 0.10
Nodes (29): BOM, cancel_during_hash(), COPY_SUFFIX_RE, Error, Cancelled, NoCriteria, file_hash(), find() (+21 more)

### Community 17 - "batch.rs"
Cohesion: 0.05
Nodes (25): BatchTab, BatchTab<F>, Event, Done, FileDone, Log, Feature, .ALLOW_MIN_SIZE (+17 more)

### Community 18 - "DuplicateTab"
Cohesion: 0.12
Nodes (12): App, DuplicateTab, Event, Done, Idle, Progress, Status, main() (+4 more)

### Community 19 - "images.rs"
Cohesion: 0.10
Nodes (27): atomic_write(), describe_io_error(), ext_of(), find_files(), format_size(), TEMP_PREFIX, compress_image(), default_output_path() (+19 more)

### Community 20 - "_detect_rotation"
Cohesion: 0.11
Nodes (16): _detect_rotation(), _looks_like_upright_data(), _looks_upright(), _text_score(), Ceklist per fase, Fase 0 — Persiapan, Fase 1 — Cari Duplikat (Rust murni), Fase 2 — Kompres Gambar (Rust murni) (+8 more)

### Community 22 - "ImageFeature"
Cohesion: 0.11
Nodes (13): Level, .ALL, High, Low, Medium, ImageFeature, .ALLOW_MIN_SIZE, .ALLOW_OVERWRITE (+5 more)

### Community 26 - "video_compress.py"
Cohesion: 0.14
Nodes (11): check_input_exists(), commit_temp(), discard_temp(), OperationCancelled, save_to_temp(), compress_pdf(), check_cancel(), _image_rewriter_options() (+3 more)

### Community 27 - "image_compress.py"
Cohesion: 0.14
Nodes (9): compress_image(), default_output_path(), _encode(), open_image(), save_bytes(), convert_image(), default_output_path(), _exif_bytes() (+1 more)

## Knowledge Gaps
- **55 isolated node(s):** `file-tools`, `.FILE_TITLE`, `.OPTIONS_TITLE`, `.EXTS`, `.OUTPUT_HINT` (+50 more)
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 203 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **17 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `BatchTab` connect `BatchTab` to `pdf_tools_app.py`, `ImageTab`, `MergeTab`, `OCRTab`, `ConvertTab`, `video_compress.py`, `format_size`?**
  _High betweenness centrality (0.092) - this node is a cross-community bridge._
- **Are the 2 inferred relationships involving `BatchTab` (e.g. with `OperationCancelled` and `Untuk developer`) actually correct?**
  _`BatchTab` has 2 INFERRED edges - model-reasoned connections that need verification._
- **What connects `file-tools`, `.FILE_TITLE`, `.OPTIONS_TITLE` to the rest of the system?**
  _55 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `BatchTab` be split into smaller, more focused modules?**
  _Cohesion score 0.12648221343873517 - nodes in this community are weakly interconnected._
- **Why does `OCREngineTests` connect `OCREngineTests` to `pdf_common.py`?**
  _High betweenness centrality (0.069) - this node is a cross-community bridge._
- **Are the 2 inferred relationships involving `InvalidInputError` (e.g. with `open_image()` and `ImageConvertTests`) actually correct?**
  _`InvalidInputError` has 2 INFERRED edges - model-reasoned connections that need verification._
- **Should `pdf_common.py` be split into smaller, more focused modules?**
  _Cohesion score 0.112375533428165 - nodes in this community are weakly interconnected._