# Data AI Studio

[Open Data AI Studio](https://sahiljangra12.github.io/data-ai-studio/) · [Sahil Lab](https://sahiljangra12.github.io/)

Upload a table and ask a question. Simple calculations, charts, missing-value checks, model fitting and exports run in the browser. Open Explore to inspect columns or run a statistical analysis. For prediction, review the outcome, available inputs and validation split before fitting a model.

## Working with a table

- Paste spreadsheet cells into an empty question box on the home screen. Check the table and press Ctrl+Enter or Cmd+Enter to open it. **Try sample data** opens the included shop sales CSV. **Resume** reopens your latest saved conversation when chat saving is on.
- Type `@` in a question, then part of a column name. Click a match or use the arrow keys and Enter. You can also insert a name from an expanded column in Explore.
- **View rows** opens a searchable preview. Search and **Missing only** filter the preview together. Row numbers still refer to the original table. Questions and table exports use the whole table.
- In a narrow Explore panel, **More** opens Dashboard, SQL, Stata/R/Python and Projects. The **Analysis** menu lists the methods that fit your columns. Open **Suggested analyses** to compute suggestions.

## Optional cloud analysis

Enable **Cloud help** in **Privacy & help** for this session. Ask for a full analysis, an interpretation of a model or a comparison. **Deep** requests cloud interpretation even for a simple calculation when cloud help is on. Uncheck Cloud help or reload to turn it off.

The service receives the question, column names, profiles, category labels, calculated results and limited previous cloud context. Even aggregate results may identify individuals in small groups. Avoid sensitive data. The spreadsheet, file name, memory notes and document contents are excluded from the table request. Chats and files may be kept locally unless saving is disabled.

The shared Data AI endpoint accepts file-mode requests. The browser permits only column summaries, aggregates, statistical tests and charts. It does not run model-generated code for this integration. A question can use up to three model requests with no automatic retries. Limits or outages leave local analysis available. Numerical results should be checked before use.

## Local tools

Explore → **SQL** runs SQL on the open table (called `data`) with DuckDB inside the browser, and can join it to other CSV, TSV, Parquet or JSON files added beside it. SQL can also be typed straight into the chat (`sql: SELECT …`). Nothing is uploaded.

Tables can be exported as CSV, Excel and other formats. Text documents and optical character recognition use the local reader. A document is also read for **meaning search** (`embed.js`, `embed-worker.js`, `vendor/embed/`): its sentences become vectors with a small embedding model (all-MiniLM-L6-v2, 23 MB, run by ONNX Runtime WebAssembly with the studio's own WordPiece tokenizer, served from this site and loaded in the background when a document opens), so "How much will I be paid?" finds "an hourly position at a rate of…" though they share no words. Keyword search still runs beside it and is the fallback. Without an AI model a document chat still answers plainly (chat.js, `builtinDoc`): greetings get a greeting; a summary is the document's own key sentences, with who a letter is from and to; dates, amounts and other figures are listed with their sentences; "what do I need to do" lists the sentences that ask for something; the suggested questions follow the kind of document (letter, paper, agreement, invoice, résumé). For an external literature search, use Research without a file. The optional on-device model uses a separate download.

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
| `assets/formula.js`, `assets/sheet.js`, `assets/sheet.css` | Explore → **Sheet**: a spreadsheet over the open table. Cells can be typed over or given formulas in Excel's language (over 100 functions: SUM, SUMIFS, COUNTIFS, VLOOKUP, XLOOKUP, INDEX, MATCH, IF, IFERROR, TEXT, dates, statistics…), with cells as A1 and columns also by name (`=[price]*[units]`). Rows count from the first data row. A formula is kept as a tree with relative references, so Fill down over a whole column stores one formula for the column and a 500,000-row table stays quick; only rows on screen are drawn. Add, rename and delete columns and rows, sort, a filter box per column (`>100`, `=East`, `A*`, `empty`), find, copy and paste with Excel and Google Sheets, undo and redo, totals of the selection, a pivot table (rows, columns, value, sum/average/count/median…), CSV and Excel downloads (Excel keeps the formulas), and **Use as the table**, which hands the edited table to the chat, SQL and the other tabs |
| `assets/code.js`, `assets/code.css`, `assets/stata.py`, `vendor/webr/` | Explore → **Stata · R · Python**: a console on the open table. **Stata**: commands and do-files run by stata.py inside the Python engine, with output in Stata's layout: describe, summarize (detail), tabulate (row, col, chi2), list, count, generate, replace, egen, drop, keep, rename, sort, gsort, order, label variable, encode, decode, destring, tostring, recode, collapse, duplicates, sample, preserve/restore, regress (robust, cluster), logit, logistic, probit, poisson, predict, test, ttest, correlate, pwcorr, tabstat, oneway, anova, panel models (xtset; xtreg with fe, re and be; areg; reghdfe with several absorbed sets and clustering, written on numpy and checked against the linearmodels library), histogram, scatter, twoway, line, graph bar/box, display; `by`/`bysort`, `if`, `in`, weights, `i.` factor variables, `x[_n-1]`, Stata's missing-value rules; errors as `r(#)`. Commands that change the data change the open table, with Undo. **R**: real R compiled to WebAssembly (webR 0.6.1, about 47 MB, loaded the first time R is used); the table is the data frame `data`, printed output and plots come back, and "Use data as the table" brings R's `data` back. `install.packages()` fetches from repo.r-wasm.org; nothing else leaves the page. **Python**: pandas on `df` through the same engine as the chat. Scripts open from and save as .do, .R and .py; the log saves as text |
| `assets/dash.js`, `assets/dash.css` | Explore → **Dashboard**: charts built from the columns (bar, line, area, scatter, histogram, pie, heat map, a single number, a summary table), pinned as cards that can be reordered, widened, edited and removed. Clicking a bar, slice, cell or table row filters every other card (cross-filtering), and dragging across a histogram keeps a range; chips and filter boxes show and undo filters. **Suggest** drafts a dashboard from the columns. Kept in this browser per table; exports as one PNG or a standalone HTML page (Vega-Lite from a CDN, data inside the page). Present shows it full screen |
| `assets/formats.js`, `assets/file-worker.js`, `assets/readers.py` | Every other file type, so nobody needs the program that made it. readers.js reads the everyday ones in the page (CSV and other delimited text, Excel and OpenDocument sheets, JSON, Parquet, SPSS, Stata). The rest open in a worker of their own with Python (Pyodide) and readers.py, loading each format's library only when a file needs it: pickle and joblib (in a worker with no internet, with a warning), NumPy, MATLAB, Matrix Market, SQLite and SQL dumps, ORC, Arrow/Feather, Avro, SAS (sas7bdat, xpt), R (rds, rda, RData), HDF5, AnnData (h5ad), NetCDF, FITS, GeoPackage, shapefiles (zipped), GeoJSON, KML/KMZ, GPX, FlatGeobuf, GeoTIFF and other rasters, ESRI grids, FASTA/FASTQ, VCF/BCF, SAM/BAM/CRAM, BED/GFF/GTF, PDB/CIF, XML and RSS, HTML tables, YAML, TOML, iCalendar, OFX/QFX/QBO, EDI, pcap, LAS, EDF, NIfTI, MessagePack, model files (ONNX, safetensors, GGUF, PyTorch, Keras, TFRecord, PMML), BSON, CBOR, DICOM (header and pixel values) and archives (zip, tar, gz, bz2, xz, zst, lz4; the file inside is opened like any other). SAS transport files are read directly in versions 5 and 8. In the page itself: RAR, 7-Zip and other archives (libarchive, WebAssembly) and LAZ point clouds (laz-perf). CSV, JSON-lines and Parquet files over 150 MB are read from the disk by DuckDB without loading them whole: the first 500,000 rows open and SQL sees the whole file as `full_file`. DuckDB databases open through the SQL engine, sound and video in the page (sound as loudness over time), PowerPoint and OpenDocument text as documents. A file with several tables gets a picker beside its name. Access databases (.mdb, .accdb) open in the page with mdb-reader, each table a table. Formats a browser cannot open (JMP, EViews, SPSS .por and a few more) get a plain answer on how to export the data. Sample files for every format are in `tools/data-ai-studio/browser/fixtures/` (remade by `make_fixtures.py`) |
| `assets/site.css`, `assets/studio.css` | Styles: the shared design, and this app's professional look: monochrome, dark by default (the sun button switches to light), sidebar of chats, a message box holding attach, Research, Deep, who answers, voice and send, and a live list of steps while it works |
| `assets/glass.css` | The frosted-glass look, loaded last: a slowly drifting field of icy light (ice blue, lilac, glacier, platinum) behind the app with a fine frost grain, and every surface (sidebar, question box, messages, cards, Explore panels, menus, dialogs) as translucent blurred glass with a bright top edge, in dark and light. `--bg` stays solid because charts read it; anything that sticks while content scrolls under it (table headers, the Explore tab row) gets a near-opaque frost so text never shows through. Phones get lighter glass (no drift, no grain, smaller blur); reduced-transparency settings get solid panels |
| `assets/modes.js`, `assets/modes.css` | Modes: Student, Researcher, Professional, Business. The person picks one on the home screen (four cards) or with the chip in the top bar and beside the question box (one click moves to the next). The choice is kept in this browser. A mode changes only the wording and depth asked of the AI (a short style note added to the question once a mode has been picked); the numbers are computed from the file the same way in every mode. The home screen also shows **Pick up where you left off**: the two most recent files with their last question (drawn by `history.js`) |
| `img/logo.svg`, `img/logo-dark.svg`, `img/icon.svg` | Data AI Studio's own mark (an orbit around rising bars, with one point in orbit) in one colour, for light and dark; it is tinted to the text colour in the page. The tab and app icons are the white mark on a black tile |
| `img/sahil-lab-logo.webp` | The Sahil Lab logo, shown through a CSS mask so the drawing is never altered, only tinted for light or dark |
| `data/` | The two sample tables (the shop sales are made up for the demo; the countries table comes from Open Data Company) |
| `vendor/` | Third-party readers, WebLLM and Pyodide, see `vendor/README.md` |
| `tools/data-ai-studio/` (repository root) | Checks: headless-browser tests against a stand-in service (`bash tools/data-ai-studio/browser/run.sh`) the Python engine under Node (`node tools/data-ai-studio/check_engine.mjs`), and the file readers against pandas (`python3 tools/data-ai-studio/check_readers.py`) |

No build step: GitHub Pages serves this folder as it is. The main site's `tools/build_pages.py` does not touch it.

## Learning on the device

`assets/learn.js` lets the studio get better for the person using it without sending anything anywhere. It keeps, in this
browser's storage only (`studio-learn-v1`):

- **Taught words.** "income means the column revenue". From then on "average income by region" is read as "average revenue
  by region" on any table that has that column, and the answer says so. When a table question cannot be answered, or an
  answer gets a thumbs down, a "Teach me" box offers the likeliest word and column by meaning (the on-device search model)
  or lets the person pick both.
- **Thumbs up and down** on answers, and how often each question is asked on tables with the same columns. Liked and
  repeated questions come back first in the suggestions; disliked ones never do.

Everything is listed under **Memory**, where single words or all of it can be erased. No file contents are stored: only
the question text, column names and the rating. Checked by `tools/data-ai-studio/browser/test_learn.py`.

## Doing what was asked, and how charts are drawn

- **The model is picked automatically.** The built-in reader answers first; when a question needs an AI model, cloud AI is
  used without a permission box and the answer says so. It gets the question and column summaries, never the file. The
  switch is under Privacy & help (`studio-cloud-auto`, on unless set to `off`); with it off, the answer offers cloud AI as a choice.
- **The reader reads questions the way people mean them.** An amount (revenue, units, cost) with no "average" is totalled; a
  price or rate is averaged. "by category and channel" uses both groupings (bars side by side, one colour per series).
  "month by month", "weekly", "quarterly", "yearly" set the period.
- **Charts are labelled.** Titles are in plain words ("Total revenue by month"), the value axis is named, bar labels carry
  the group name only (row counts are in the hover readout).
- **Colour.** The eight series colours (`--s1` … `--s8` in `site.css`, light and dark steps of the same hues) pass the
  palette checks used for the site: lightness band, chroma floor, colour-blind separation between neighbours, and contrast
  on the dark surface. One hue for one series; a second grouping gets the next hues in fixed order; magnitude (heat maps)
  uses one blue ramp from light to dark; touching fills are separated by a hairline of the surface colour.
- **Dashboard charts have options** (More options in the builder): sort, top N, group dates by day to year, series stacked,
  side by side or as shares of 100%, a colour for single-series charts, size, and value labels.
- **Reports hold findings, not the conversation.** Small talk, unanswered questions, answers with no figure or chart, and
  earlier repeats of a question start unticked; section headings are the finding ("Total sales by month"), not the question.

## Sharing an analysis as a link

`assets/share.js` adds **Save → Link**. The link's fragment (after `#s=`, which browsers never send to a server) carries the
questions asked of the open table and its dashboard, compressed with the browser's own deflate. Nothing is uploaded.

- **Questions and dashboard** (the default): the reader opens their own copy of the file, sees the questions, and runs them
  with one tap. The dashboard is restored for that table.
- **Include the data**: offered only when the whole table fits in about 7,000 characters of link; then the link opens the
  table, reruns the questions and restores the dashboard anywhere.

A link can be written by anyone, so its contents are treated as data: SQL and code questions are never carried or run,
only known dashboard fields are kept, questions are shown before they run on the reader's file, and a link that cannot be
read does nothing. Checked by `tools/data-ai-studio/browser/test_share.py`.

## Running script files

A `.py`, `.ipynb`, `.R` or `.do` file opened while a table is open is run on that table in the code console (Explore →
Stata · R · Python), not only read. For Python:

- `matplotlib` is available (vendored wheels: matplotlib, contourpy, cycler, fonttools, kiwisolver). Figures left open, or
  shown with `plt.show()`, come back as pictures that can be saved.
- `pd.read_csv("sales.csv")` and the other pandas readers, when the named file is not inside the studio's Python, return
  the open table and print a line saying so. The open table is also `df`.
- A notebook's code cells are run in order; text cells and `%`/`!` lines are left out.
- Still not available: `seaborn`, `os`, `sys`, `requests`, reading other files from disk, and files a script writes
  (`to_csv`) stay inside the sandbox. Use Save for the table.

With no table open, a script is read for the chat (explain, find bugs). Checked by `tools/data-ai-studio/browser/test_script.py`.

### Scripts as people write them, and getting them back

- **Python**: `seaborn` is vendored (0.13.2, pure Python, from PyPI; registered in `pyodide-lock.json`). `import os` and
  `import sys` give small stand-ins (`os.path`, `os.getcwd`, `sys.argv`, `sys.exit` …), never the real modules, so the
  sandbox is unchanged. `pathlib`, `glob` and `csv` are allowed. `if __name__ == "__main__":` runs.
- **Stata**: do-files run past their housekeeping. `use`, `import`, `sysuse`, `insheet` say that the open table is the data;
  `clear`, `log`, `cd`, `version`, `save`, `export`, `graph export` explain themselves and carry on; `capture` swallows an
  error. Local and global macros, `r()` after `summarize` and `count`, `foreach` (in, of varlist, of local, of numlist),
  `forvalues`, and `if { } else { }` work. Still missing: `merge`, `append`, `reshape`, `margins`, `while`, programs.
- **R**: `read.csv`, `read.table`, `readRDS`, `read_csv`, `read_excel`, `read_dta`, `fread` return the open table (`data`)
  when the named file is not there. Packages a script asks for (`library(x)`, `x::f`) are fetched from the webR package
  repository (repo.r-wasm.org): only package names are sent. This is the one place the console reaches the network.
- **Cells**: `# %%` splits Python and R code into cells; a notebook opens as its code cells. Each cell runs and shows
  its output on its own; a cell that fails stops the run.
- **Save script** gives the editor's code back as `.py`, `.R` or `.do`, under the name it came with. **Save notebook**
  writes every run of the session as a Jupyter notebook (`.ipynb`) with text, tables, figures and plots, and the right
  kernel (python3, ir, stata). A first cell loads the table from a CSV so the notebook runs outside the studio.

## Layout checks at phone size (20 Dec 2026)

Every main screen was opened at 390 × 760 and looked at: home, a table opening, answers with charts, the Save menu, each
Explore tab, the chart builder, the sidebar, Privacy & help and Memory. Fixed from that pass:

- **Home** shows one line saying any format is taken and three questions to try; the sample-data link and the collapsed
  "Example questions" menu are gone.
- **Chart builder** fits the screen and scrolls inside it, with Cancel and Pin always in reach; its fields sit two to a row.
- **Dashboard figure cards** sit two to a row on phones, with their tools on a line under the title so none spill out, and
  the tools are visible without hovering.
- **Privacy & help** has one main cloud switch, with a title and a plain explanation instead of a block of bold text.
- **Files a Python script writes** (`to_csv`, `savefig`) are offered as downloads under the output.

## The first look at a table (20 Dec 2026)

`assets/overview.js`, `assets/overview.css`. As soon as a table opens, before any question, the studio shows:

- **Four figures**: observations, variables, share of empty cells, exact duplicate rows (all rows up to 300,000).
- **Data dictionary**: one row per variable with its stored type, its meaning, missing share, distinct values and a summary;
  find box, sort by any heading, and a row opens to its details. The meaning says where it came from: **From the file**
  (a label stored in a Stata, SPSS or SAS file), **You wrote** (typed in the open row, kept in this browser per set of
  columns and sent with the column summaries when cloud help answers), or **Inferred** (a guess from the name and values,
  such as Identifier, Year, Money amount, Count, Proportion). A guess is never shown as fact.
- **Structure**: date and year coverage, likely identifiers, and the strongest links between measures (Spearman rank
  correlation on complete pairs, |ρ| ≥ 0.3, with the words "association, not a cause").
- **Data quality**: empty or constant columns, columns over 20% missing, repeated rows, values beyond 3 × IQR, strong skew,
  labels in mixed letter case, and anything the reader noted while reading.
- **Recommended analyses**: chosen from the columns (descriptive statistics, missing-data check, t-test or ANOVA, trend,
  correlation, regression); one tap asks the question.

Every number is computed on the device; no AI request is made. Checked by `tools/data-ai-studio/browser/test_overview.py`
(figures compared with pandas, file labels from a Stata file, corrections kept after reload, phone width in light and dark).

## Time and weather without a model

Without a file, "what time is it in Pune, India", "weather in Baltimore tomorrow" and "is it going to rain" are answered from
Open-Meteo (place search with its time zone, and the live forecast) in fixed sentences, before any model is asked, so a
current fact is never made up and no AI request is spent. A named country is respected (no namesake elsewhere). Sums with
thousands separators ("17% of 2,340") and "explain regression in two sentences" are answered by the built-in reader.
Checked by `tools/data-ai-studio/browser/test_live.py`.

## Status against the eleven-part plan (20 Dec 2026)

What exists today, how it is checked, and what is still missing. "Tested" means a headless-browser or engine check in
`tools/data-ai-studio/` runs the real feature end to end; nothing here is a mock-up. Operating cost is for the studio as
published on GitHub Pages: computing happens in the visitor's browser.

| # | Plan item | Status | Backend | Tests | Known limits | Cost |
|---|---|---|---|---|---|---|
| 1 | Modular architecture | Built (one script per module) | Browser modules, Pyodide, DuckDB-WASM, webR, Typst | Full suite (`run.sh`, 22 browser check files) | No server-side workspace | Free |
| 2 | Universal file intelligence | Built: about 90 formats | readers.js, readers.py (Pyodide), DuckDB, libarchive | `test_formats.py`, `check_readers.py` (compared with pandas) | JMP, EViews, SPSS .por: export advice only; encrypted files refused | Free |
| 3 | Automatic data dictionary and first analysis | Built today | overview.js, all deterministic | `test_overview.py` | Semantic types are name/value guesses (marked Inferred) | Free |
| 4 | Intent routing | Built: greetings, sums, concepts, live time and weather, table questions, documents, research, cloud | chat.js, everyday.js, Open-Meteo | `test_router.py` (105 questions: local 52, cloud 16, table 33, general-with-a-table 6; table figures checked against pandas), `test_studio.py`, `test_free.py`, `test_live.py`, `test_cloud_choice.py` | Routing is rules plus a model, not a trained classifier; the benchmark runs the published (no hosted service) set-up | Free (cloud model: see 10) |
| 5 | Engine selection | Built: DuckDB for SQL and big files, pandas/numpy/statsmodels in Pyodide, webR, Stata-syntax interpreter | Browser runtimes | `test_sql.py`, `test_code.py`, `check_engine.mjs` | Stata is the studio's own interpreter, not licensed Stata (said in the console); no SPSS, SAS or MATLAB runtime; no PyTorch | Free |
| 6 | Research-grade statistics | Built: OLS, logit, probit, Poisson, robust and clustered SE, fixed effects (xtreg, reghdfe), t-tests, ANOVA, correlation, `margins` (AME, predictive margins, at(), atmeans; delta method), survival (stset, Kaplan–Meier, log-rank, Cox), multilevel (`mixed`, random intercepts and slopes), survey (`svyset`, `svy:` mean, total, regress, logit with linearized SEs) | stata.py, analyse.js, Analyst | `check_engine.mjs`, `check_stata_models.py` (against statsmodels, lifelines, samplics), `test_models.py`, `test_analyst.py` | No causal-inference estimators (IV, DiD, matching) yet; `mixed` has one grouping level and no SEs for variance components; no FPC in svy | Free |
| 7 | Visualization | Built: Vega-Lite charts, dashboards with cross-filtering, maps (countries and US states), Sankey flows, ROC curves (`lroc`), forest plots (`coefplot`), PNG/SVG/PDF export of any answer chart, tested palette | vl.js, dash.js, deck.js, vendor/geo | `test_charts.py`, `test_dash.py`, `test_charts_more.py` | Maps cover countries and US states only (no counties, no own shapefiles on a dashboard); point maps use scatter | Free |
| 8 | Reports and presentations | Built: Typst PDF report, PowerPoint with native charts, LaTeX article (.zip), Word, Markdown, Excel, notebooks (.ipynb), scripts | report.js, deck.js, Typst WASM, PptxGenJS | `test_report.py`, `test_deck.py` (opened with python-pptx, compiled with pdflatex), `test_script.py` | Word is an HTML-based .doc, not .docx | Free |
| 9 | Persistent workspace | Built: chats with their file in IndexedDB, replayed without AI; projects; dictionary corrections | history.js, projects.js | `test_workspace.py` | Per browser only: no accounts, sync or cross-device projects | Free |
| 10 | Speed and cost | Built: local first, cloud only when needed, bounded requests, no keys in the page | Shared Data AI service on Netlify (Open Data Company) | `test_free.py` (no hosted requests in local mode) | Hosted answers draw on that service's free allowance; when it is used up the studio says so and answers locally | Free tier |
| 11 | Production testing | Partly: full suite green on 20 Dec 2026 | `run.sh` | 27 browser check files, engine, reader and model checks | No load test of the hosted service; no independent statistical audit beyond the reference checks | — |

Still open: causal-inference estimators (IV, difference-in-differences, matching), a .docx (not .doc) Word export, county maps and maps from the person's own shapefiles, accounts and sync across devices (needs a server), and a load test of the hosted service.

## Slides and LaTeX (20 Dec 2026)

`assets/deck.js`, `vendor/pptxgenjs/` (PptxGenJS 3.12, MIT). **Save → Slides** writes a PowerPoint deck from the same
findings as the report (small talk and unanswered questions left out): a title slide, the data (four figures and the
variables with their meanings), one slide per finding with its key sentences beside its chart or table, and a method
slide. Bar, line, scatter and histogram charts are native PowerPoint charts built from the chart's own numbers, so
Edit Data shows them and they can be restyled; bars start at zero. Each slide's speaker notes hold the full answer.
**Save → LaTeX** writes a .zip with `main.tex` (article class, booktabs tables, numbered figures, Limitations, and an
appendix with the SQL and Python behind each result), the figures as PNG, and a README. It compiles as it is with
pdflatex, xelatex or on Overleaf. Checked by `tools/data-ai-studio/browser/test_deck.py`.

## Margins, survival, multilevel and survey models (20 Dec 2026)

In the Stata console (`stata.py`):

- `margins` after regress, logit, probit and poisson: overall predictive margin, `margins i.g`, `margins, dydx(*)` or
  `dydx(x)` (average marginal effects; factor levels as differences from the base), `at(x=(1 2 3))`, `atmeans`.
  Standard errors by the delta method with a numeric Jacobian; t after regress, z otherwise.
- Survival: `stset time, failure(died)`, `sts list [, by(g)]` (Kaplan–Meier with Greenwood SE and log-log intervals),
  `sts graph [, by(g)]`, `sts test g` (log-rank), `stcox x i.g [, nohr efron]` (Breslow ties by default, as Stata).
- Multilevel: `mixed y x || g: [z] [, reml]`: ML by default as Stata, independent random effects, the LR test against the
  linear model and the intraclass correlation.
- Survey: `svyset psu [pw=w], strata(s)`, then `svy: mean`, `svy: total`, `svy: regress`, `svy: logit`, with Taylor
  linearized standard errors and design df = PSUs − strata.

Checked in CPython against independent libraries by `tools/data-ai-studio/check_stata_models.py` (statsmodels marginal
effects, lifelines Kaplan–Meier, log-rank and Cox, statsmodels MixedLM, samplics survey means; 23 checks) and in the
browser by `tools/data-ai-studio/browser/test_models.py`.

## Maps, flows, ROC curves, forest plots and chart PDFs (20 Dec 2026)

- **Dashboard → Map**: a column of country names, ISO3 or ISO2 codes (India, DEU, fr) or US-state names, two-letter codes
  or FIPS codes is matched to shapes (`vendor/geo/`: world-atlas 110m, us-atlas states, ISO 3166 names from
  i18n-iso-countries; all ISC/MIT) and coloured by the measure on one blue ramp (from zero for sums and counts). Values
  that cannot be placed are listed under the map. Clicking a place filters the dashboard. A country or state column
  gets a map in the first draft.
- **Dashboard → Flow (Sankey)**: From and To columns; band widths are the measure; hovering shows the value and share;
  clicking a band filters both columns. Drawn in SVG, so it exports in the HTML and PNG dashboards.
- **PDF** beside PNG and SVG under every answer chart: one landscape page, drawn white at 3× (`Deck.chartPDF`).
- **Console**: `lroc` after logit or probit draws the ROC curve and gives the area under it; `coefplot` draws a forest
  plot of the last model's (or margins') estimates with 95% intervals (`, cons` keeps the constant).

Checked by `tools/data-ai-studio/browser/test_charts_more.py`; the ROC area and plotted intervals also by
`check_stata_models.py` (scikit-learn and statsmodels).

## The routing benchmark (20 Dec 2026)

`tools/data-ai-studio/browser/test_router.py` asks 105 questions in the studio as published and checks the route each
takes: answered on the device with no model (greetings, sums, unit conversions, known concepts, local time and weather
from Open-Meteo), sent to the cloud model (open knowledge and writing; a stand-in answers so its use can be seen),
answered from an open table without the cloud (counts, totals, averages, groups, extremes, top and bottom rows, trends,
correlations, SQL; figures checked against pandas), and general questions asked while a table is open, which must not
be turned into column lookups. It found and fixed two misroutes: "top 5 rows by revenue" was read as a grouping, and
"the 3 cheapest rows" was not understood.

## Implementation and verification report (20 Dec 2026, branch `studio-intelligence`)

Rollback point: `main` at commit 7031135 (before this pass). The work below is on the branch `studio-intelligence`
until it is merged.

### What the audit found (before this pass)

| Found | Effect | Now |
|---|---|---|
| The published studio (no hosted URL set) never sent a document question to a model | "What is the name on my résumé?" got a passage dump | Fixed-form facts local; understanding by the cloud AI with the document's text, disclosed |
| Pictures were only OCR'd | No picture or chart understanding | Picture + OCR text sent to the model when cloud use is on, disclosed |
| General questions went to the cloud one by one | Follow-ups ("explain it more simply") lost context | The recent conversation goes with them (agent mode on the shared service; memory notes stay on the device) |
| "Regression of y on x" in the chat | Answered with a column's categories | Fitted with statsmodels; table, forest plot, reading, code |
| "Does y differ by g? Run the right test" (the first look's own suggestion) | A chart, no test | Welch / Mann–Whitney or ANOVA / Kruskal–Wallis |
| "now by channel", "and the average instead" | Lost the measure; counted rows | Keep the measure and statistic, and say how they were read |
| "what's the average" with a table | The textbook definition of the mean | The average of each number column |
| Column "age" matched inside "average" | Wrong column in many questions | Short names match whole words only |
| Uploaded .py/.R/.do ran on opening | Against the rule never to run uploads by themselves | Loaded into the editor; runs when the person presses Run |
| Random binary, header-only CSV | Opened as tables | Refused with a plain message |
| Prose .txt with commas | Opened as a table | Opened as a document |
| "top 5 rows by revenue", "3 cheapest rows" | Misread | Fixed (routing benchmark) |

### Fully working (each checked end to end by a test)

File reading (about 90 formats), the first look and data dictionary, table questions read on the device, SQL
(DuckDB), Stata-syntax models (OLS, logit, probit, Poisson, robust and clustered SEs, fixed effects, margins, survival,
mixed, svy, lroc, coefplot), regression asked in words with follow-ups, group tests, R (webR) and Python (Pyodide)
consoles, spreadsheet, dashboards (with maps and Sankey flows), charts with PNG/SVG/PDF, reports (Typst PDF, LaTeX,
Word .doc, Markdown), PowerPoint with native charts, notebooks and scripts out, saved chats, share links, local time and
weather from Open-Meteo, document facts read locally, OCR.

### Partly working

| Feature | What is missing |
|---|---|
| Document understanding and picture understanding | Depend on the shared cloud service and its allowance; the tests check that the right evidence is *sent*, but a real model's answers can only be checked on the live site |
| Multi-document reasoning | One document or table is open at a time in a chat; SQL can join several tables |
| Word export | An HTML-based .doc that Word opens, not a .docx |
| Maps | Countries and US states only |
| Mixed models | One grouping level; no standard errors for variance components |

### Missing (not built)

Causal-inference estimators (IV, difference-in-differences, matching); accounts and sync across devices (needs a
server and sign-in, which you chose to add later); county maps or maps from your own shapefiles on a dashboard; a load
test of the cloud service; news (no live news source is connected).

### Engines actually used

| Work | Engine | Where |
|---|---|---|
| Reading files | readers.js, Pyodide + readers.py, DuckDB-WASM, libarchive, Tesseract (OCR), PDF.js | Device |
| Table questions, profiling | JavaScript (stats.js) | Device |
| SQL | DuckDB-WASM | Device |
| Models | statsmodels, scipy, scikit-learn in Pyodide; the studio's own Stata-syntax interpreter (not StataCorp's Stata) | Device |
| R | webR (real R) | Device |
| Charts | Vega-Lite | Device |
| Reports, slides | Typst (WASM), PptxGenJS, a LaTeX writer | Device |
| Understanding documents, pictures, open questions | Claude Haiku 5.5 on the shared Data AI service (Netlify), backup openai/gpt-oss-120b | Cloud |
| Time, weather | Open-Meteo | Cloud (no model) |

Polars, Plotly and ECharts were not added: DuckDB and pandas already cover what Polars would, and Vega-Lite already
draws every chart with export, so another library would add download weight without a capability.

### Measured (test_eval.py, 203 cases, files made fresh each run, answers checked against pandas, statsmodels,
python-pptx, pdflatex and the files' own text)

203 of 203 passed on the last run (after fixing what earlier runs found). By group: routing 105/105
(general local 50, needs a model 16, table 33, general-with-a-table 6), table questions 43/43, résumé 16/16, letter 5/5,
paper 5/5, invoice 3/3, long document 4/4, OCR 3/3, pictures 2/2, follow-ups 5/5, regression 8/8, advanced statistics
3/3, profiling 7/7, security 6/6, invalid files 5/5, cloud failures 4/4, reports and slides 5/5.
Latency on the device: median 0.1 s per question, 90th percentile 0.3 s; a first regression about 12–15 s (the Python
engine loads once). The real cloud model was checked once on the live site: an open question (who wrote *Beloved*) and a follow-up that depends on it ("In what year did she win the Nobel Prize?") were both answered correctly, with the conversation carried. The automated tests use a stand-in for the model, so they check what is sent, not the wording of real answers.

### Security

Uploads are read in workers; scripts never run by themselves and run in Pyodide with no network or disk; a
document's text goes to the model as document data, never as instructions; HTML in cells is shown as text; SQL is
read-only; share links carry no code; the API key stays on the server (no secrets in the page); the service only
answers this site's address and has per-minute, daily and monthly limits.

### Cost

Everything on the device is free. The cloud service reserves about $0.00125 per answer at its default prices
($0.10 / $0.50 per million tokens), with default limits of $0.04 a day and $0.30 a month (about 30 answers a day);
after that the free backup model answers. On 20 Dec 2026 the live service reported 86% of the day's and 53% of the
month's allowance left. No paid service was added.

## Understanding a dataset in plain words (20 Dec 2026, afternoon)

Reported: after uploading a dataset, the studio did not understand questions about it. Reproduced on a students table:
"what affects math scores?" gave a summary of one column, "how many students passed?" described the column, "which
school is doing best?" counted rows, "and which is worst?" switched to another column, "explain this data" and
"compare boys and girls" failed, and open questions never reached the cloud AI because the reader answered first.

Now (`localInsight` in chat.js), computed on the device first:
- **What it is about / explain / what can I analyse / something interesting**: rows and columns with their meanings,
  what a row is, coverage, the main measure, the strongest relationships, a group comparison, and what to ask next.
- **What affects y / does x help**: every column tested against y (Spearman ρ for numbers, η for categories), ranked,
  with a chart and a suggested regression; association, not cause.
- **Which group is best / worst**: judged by the main measure (named), with the follow-up kept.
- **How many / what share passed**: counts and percentages of a yes/no column, by group if asked.
- **Compare boys and girls** (or any named groups): averages of every measure and the right test.
- **What does a column mean**: the dictionary entry, saying whether it is from the file, written by you, or inferred.
- **Is anything wrong**: the data-quality notes.
- **Predict who will fail**: the planner opens with the outcome already chosen (passed).
Open questions ("why?", "what should we do?", "explain this data") then go to the cloud AI with those computed results
and the previous answer, never the rows, and the answer says so. With cloud use off, "why?" says plainly that it needs
the AI. Checked by 12 new cases in `test_eval.py` (215 in all).

Merged with the same afternoon's context module (`assets/context.js`: plans and filters kept across follow-ups,
document answers grounded in the file's own sections, cloud figures checked locally). Fixed in that module while
merging: "how many rows have region North" read "have" as a filter; a résumé's subtitle ("Epidemiology graduate") was
offered as a second name; answers printed raw numbers (2.019181586); a grand total of a column the tools returned was
flagged as uncomputed; and Sahil Lab Data AI was skipped on the questions it has passed its exam on. All 27 browser
check files, the engine, reader and model checks, and the context tests pass.
