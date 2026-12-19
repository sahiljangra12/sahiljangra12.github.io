# Data AI Studio

[Open Data AI Studio](https://sahiljangra12.github.io/data-ai-studio/) · [Sahil Lab](https://sahiljangra12.github.io/)

Upload a table and ask a question. Simple calculations, charts, missing-value checks, model fitting and exports run in the browser. Open Explore to inspect columns or run a statistical analysis. For prediction, review the outcome, available inputs and validation split before fitting a model.

## Optional cloud analysis

Enable **Cloud help** in **Privacy & help** for this session. Ask for a full analysis, an interpretation of a model or a comparison. **Deep** requests cloud interpretation even for a simple calculation when cloud help is on. Uncheck Cloud help or reload to turn it off.

The service receives the question, column names, profiles, category labels, calculated results and limited previous cloud context. Even aggregate results may identify individuals in small groups. Avoid sensitive data. The spreadsheet, file name, memory notes and document contents are excluded from the table request. Chats and files may be kept locally unless saving is disabled.

The shared Data AI endpoint accepts file-mode requests. The browser permits only column summaries, aggregates, statistical tests and charts. It does not run model-generated code for this integration. A question can use up to three model requests with no automatic retries. Limits or outages leave local analysis available. Numerical results should be checked before use.

## Local tools

Explore → **SQL** runs SQL on the open table (called `data`) with DuckDB inside the browser, and can join it to other CSV, TSV, Parquet or JSON files added beside it. SQL can also be typed straight into the chat (`sql: SELECT …`). Nothing is uploaded.

Tables can be exported as CSV, Excel and other formats. Text documents and optical character recognition use the local reader. For an external literature search, use Research without a file. The optional on-device model uses a separate download.

## Layout

| Path | What |
|---|---|
| `index.html` | The page: the studio (greeting, glass composer, starters, chat) and the deeper analysis |
| `assets/chat.js` | The chat: document readers, the tools, the three brains, pictures, saving, the window |
| `manifest.webmanifest`, `sw.js`, `img/app-*.png` | Installing it as an app: the manifest, a service worker (network first for the page, saved copies of the Python engine), and the app icons |
| `fonts/inter-latin-*.woff2` | Inter, the interface font (SIL Open Font License, `fonts/Inter-OFL.txt`) |
| `assets/history.js` | The sidebar and saved chats. A chat is kept in the browser's IndexedDB with its file (up to 60 MB) once its first question is answered; the 40 most recent are kept. Opening one reads the file again and replays each answer's steps (the same tools and Python code), so charts, tables and table changes come back without any AI call |
| `assets/pyengine.js`, `assets/py-worker.js`, `assets/engine.py` | The Python analysis engine: the page's side, the worker, and the Python that checks and runs the code |
| `assets/analyse.js` | Reading a table, the column profile and the nine analysis tools |
| `assets/sql.js`, `assets/sql.css`, `vendor/duckdb/` | SQL on the device with DuckDB (WebAssembly): Explore → SQL (an editor, example queries made from the table's columns, results to CSV or Excel or opened as a new table) and SQL typed in the chat (`sql: …` or a bare `SELECT …`). The open table is `data`, with its columns typed as the studio read them; **+ Add a table** puts a CSV, TSV, Parquet or JSON file beside it, read by DuckDB itself, to join with `data`. Reading statements only, one at a time; never files on the internet. The engine (about 36 MB) downloads the first time SQL is used and is then kept by the browser |
| `assets/ocr.js`, `vendor/tesseract/` | Text in pictures and scanned PDFs, read on the device with Tesseract (OCR): a photo or screenshot becomes a document you can ask about, see in full or save; a picture of a table becomes data; a scanned PDF is read page by page (up to 40 pages). English and the browser's own languages are read by default; 15 languages in all (Hindi, Marathi, Bengali, Gujarati, Punjabi, Tamil, Telugu, Urdu, Spanish, French, German, Portuguese, Arabic, Chinese, Japanese), each loaded only when needed. Used when there is no hosted AI to look at the picture |
| `assets/own-model.js`, `model/scorecard.json` | Sahil Lab Data AI, the studio's own model: reads its exam results, adds published versions to the on-device models, and says which questions it may answer. The scorecard is written by the training pipeline (`tools/sahil-lab-data-ai/`) |
| `assets/report.js`, `assets/report.typ`, `assets/report.css`, `vendor/typst/`, `img/sahil-lab-logo-ink.png` | Reports: **Save → Report** typesets the table and the conversation as a PDF with Typst, in the browser, in the style of a LaTeX article (New Computer Modern, title block and abstract, numbered sections, booktabs tables, numbered and captioned figures and tables, an appendix with the SQL, Python and steps behind each answer). Title, authors, affiliation, abstract, keywords, paper size and sections are editable, as is the Typst source; the source downloads as one self-contained `.typ` file. Charts are redrawn for print (white, the report's font). `report.typ` is the template |
| `assets/vl.js`, `assets/vl.css`, `vendor/vega/` | Charts with Vega-Lite. Every line, bar, histogram and scatter chart is drawn at once by `charts.js`, then redrawn with Vega-Lite as soon as it has loaded: a readout on hover, zoom and pan on line and scatter charts, PNG and SVG saving for every chart (bar charts included), and the page's colours in light and dark. If Vega-Lite cannot load, the first drawing stays |
| `assets/brain-local.js`, `vendor/wllama/` | The on-device model. With WebGPU it runs on the graphics chip through WebLLM; without it (many phones, older laptops, some Safari versions) a GGUF copy of the same model runs on the processor through wllama (llama.cpp in WebAssembly): slower, still private. Only models with a GGUF copy are offered there: Qwen2.5 0.5B and 1.5B, and Sahil Lab Data AI once its training run has published one (`gguf_url` in the scorecard) |
| `assets/readers.js`, `stats.js`, `charts.js`, `brain-local.js`, `core.js` | File readers, statistics, charts, the on-device model, small helpers (from Open Data Company) |
| `assets/formats.js`, `assets/file-worker.js`, `assets/readers.py` | Every other file type, so nobody needs the program that made it. readers.js reads the everyday ones in the page (CSV and other delimited text, Excel and OpenDocument sheets, JSON, Parquet, SPSS, Stata). The rest open in a worker of their own with Python (Pyodide) and readers.py, loading each format's library only when a file needs it: pickle and joblib (in a worker with no internet, with a warning), NumPy, MATLAB, Matrix Market, SQLite and SQL dumps, ORC, Arrow/Feather, Avro, SAS (sas7bdat, xpt), R (rds, rda, RData), HDF5, AnnData (h5ad), NetCDF, FITS, GeoPackage, shapefiles (zipped), GeoJSON, KML/KMZ, GPX, FlatGeobuf, GeoTIFF and other rasters, ESRI grids, FASTA/FASTQ, VCF/BCF, SAM/BAM/CRAM, BED/GFF/GTF, PDB/CIF, XML and RSS, HTML tables, YAML, TOML, iCalendar, OFX/QFX/QBO, EDI, pcap, LAS, EDF, NIfTI, MessagePack, model files (ONNX, safetensors, GGUF, PyTorch, Keras, TFRecord, PMML) and archives (zip, tar, gz, bz2, xz, zst, lz4; the file inside is opened like any other). DuckDB databases open through the SQL engine, sound and video in the page (sound as loudness over time), PowerPoint and OpenDocument text as documents. A file with several tables gets a picker beside its name. Formats a browser cannot open (Access, RAR, 7-Zip, JMP, EViews and a few more) get a plain answer on how to export the data. Sample files for every format are in `tools/data-ai-studio/browser/fixtures/` (remade by `make_fixtures.py`) |
| `assets/site.css`, `assets/studio.css` | Styles: the shared design, and this app's professional look: monochrome, dark by default (the sun button switches to light), sidebar of chats, a message box holding attach, Research, Deep, who answers, voice and send, and a live list of steps while it works |
| `img/logo.svg`, `img/logo-dark.svg`, `img/icon.svg` | Data AI Studio's own mark (an orbit around rising bars, with one point in orbit) in one colour, for light and dark; it is tinted to the text colour in the page. The tab and app icons are the white mark on a black tile |
| `img/sahil-lab-logo.webp` | The Sahil Lab logo, shown through a CSS mask so the drawing is never altered, only tinted for light or dark |
| `data/` | The two sample tables (the shop sales are made up for the demo; the countries table comes from Open Data Company) |
| `vendor/` | Third-party readers, WebLLM and Pyodide, see `vendor/README.md` |
| `tools/data-ai-studio/` (repository root) | Checks: headless-browser tests against a stand-in service (`bash tools/data-ai-studio/browser/run.sh`) the Python engine under Node (`node tools/data-ai-studio/check_engine.mjs`), and the file readers against pandas (`python3 tools/data-ai-studio/check_readers.py`) |

No build step: GitHub Pages serves this folder as it is. The main site's `tools/build_pages.py` does not touch it.
