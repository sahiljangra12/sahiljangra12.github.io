# Data AI Studio

A [Sahil Lab](https://sahiljangra12.github.io/) project.

**Chat with your data.** Attach a spreadsheet, a PDF, a picture or a code file and ask anything, typed or spoken. Data AI
writes the analysis, a Python engine inside the browser runs it on the whole table, and the answer comes with its chart
and the code that produced it. Tables and documents stay in the browser; nothing is stored.

Live: https://sahiljangra12.github.io/data-ai-studio/

A sister project of [Open Data Company](https://sahiljangra12.github.io/open-data-company/), where Data AI answers
questions about the world's open data. The studio started there as the "Your data" page and now lives in Sahil's main website, in this folder
(`docs/data-ai-studio/` of the `sahiljangra12.github.io` repository).

## Research and Deep

Two switches sit in the message box and are remembered in the browser. **Research** makes Data AI search published papers (OpenAlex) before it answers, at least twice, and cite only what it found. **Deep** lets it take up to 14 steps instead of 7, check its own work and write a fuller answer; when the service has `DATA_AI_DEEP_MODEL` set, Deep questions go to that stronger model (priced by `DATA_AI_DEEP_PRICE_IN` and `DATA_AI_DEEP_PRICE_OUT`, per million tokens). While it works, the answer shows a timer and each step as it starts and ends; afterwards one line says how long it worked and how many steps it took.

## What it does

- **Reads** tables (CSV and other text tables, Excel, OpenDocument, Numbers, dBase, JSON, GeoJSON, Parquet, SPSS, Stata,
  and any of them gzipped), documents (PDF, Word .docx, text, Markdown, HTML, RTF), code files and Jupyter notebooks, and
  pictures (photos, screenshots, scans).
- **Answers** in a chat. Simple questions use quick built-in tools: totals, averages and figures by group, top rows,
  filters, correlation, group comparisons, trends, cross-tables, regressions and charts. Everything else runs as Python:
  the AI writes pandas code and the browser runs it on the full table (pandas, numpy, scipy, statsmodels, scikit-learn),
  so it can clean and reshape data, compute growth and rolling figures, fit models, find outliers and chart the result.
- **Shows its work.** Every answer lists the steps taken and, for Python steps, the code and its output.
- **Changes the table when asked.** Cleaning or adding columns updates the working table, with Undo.
- **Saves** the table as CSV, Excel, OpenDocument, tab-separated text, JSON or Stata; any chart as PNG or SVG; any result
  table as CSV or Excel; and the conversation as PDF, Word or Markdown (with the code).
- **Pictures**: describes them, reads their text and numbers, and can turn a table in a picture into a real table.
- **Works like an app.** A sidebar of saved chats with search and New chat; Chat and Explore views in one frame; Copy and Regenerate under each answer; installs on a phone or computer (web app manifest and a service worker, `sw.js`) and opens offline. Chats and their files stay in the browser.
- **Researches.** With or without a file, Data AI can search the published literature (`search_papers`, run in the browser against [OpenAlex](https://openalex.org), an open index of scholarly works). The papers found appear as a Sources card, and each [n] in the answer links to its paper. Only the search words are sent to OpenAlex.
- **Runs a full analysis.** One click asks for a senior data scientist's pass over a table: data quality, distributions, relationships, trends, group differences with tests, three to five charts, and ranked findings.
- **Explore view**, one tab from the chat: a profile of every column and nine analysis tools that pick the right test.

## Who answers

| Choice | What it is | What leaves the browser |
|---|---|---|
| Data AI (default) | Claude, through the Data AI service run by Open Data Company (`open-data-ai.netlify.app`, its `ai/` folder, `mode: "file"`) | A brief of the file (column profiles and four sample rows, or a document's opening and outline; a short document whole), then only what each tool or Python step returns. A picture is the exception: it is sent whole, because reading it needs the model, and the page says so first |
| Sahil Lab Data AI (in Data AI mode, once turned on) | The studio's own model: an open Qwen2.5 model fine-tuned by Sahil Lab (`tools/sahil-lab-data-ai/`), run by WebLLM on the device's GPU. It answers only the kinds of question it passed its exam on (`model/scorecard.json`); the hosted AI answers the rest, and any answer whose figures do not match the file | Nothing, for the questions it answers |
| On this device | A small open model run by WebLLM on the device's GPU (Sahil Lab Data AI first, when published) | Nothing |
| Built-in, no AI | Rules over the file for common questions; BM25 search for documents | Nothing |

The model never sees the table. It asks for tools (`describe_columns`, `aggregate`, `get_rows`, `run_test`, `show_chart`,
`run_python`, `search_papers`, `search_document`, `read_pages`, and `make_table` for pictures); the browser runs each one and sends back
only its result. If the hosted service is resting or its daily allowance is used, the on-device model answers when it is
on, otherwise the built-in reader, with a note saying so. The Python engine and pictures need the hosted AI. The service
is shared with Open Data Company and paid from its daily budget.

## The Python engine

`assets/py-worker.js` loads [Pyodide](https://pyodide.org) (CPython compiled to WebAssembly, in `vendor/pyodide/`) in a web
worker, then `assets/engine.py`. The open table becomes the DataFrame `df`. `run_python` runs the model's code there and
returns what it printed and the value of its last line; `show()` and `chart()` put tables and charts in the chat. The
engine starts in the background when a table opens (about 17 MB, cached by the browser afterwards); scipy, statsmodels
and scikit-learn are fetched the first time some code imports them.

The code is written by an AI model from a question and a description of the file, so it is treated as untrusted:
`engine.py` refuses imports outside the analysis libraries and names such as `eval`, `open` and `getattr`; the worker
answers `fetch` only for the engine's own files and removes the other network interfaces. This is defence in depth for the
visitor's data, not a formal sandbox. A run is stopped after a minute, or when the visitor presses Stop.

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
| `assets/ocr.js`, `vendor/tesseract/` | Text in pictures and scanned PDFs, read on the device with Tesseract (OCR): a photo or screenshot becomes a document you can ask about, see in full or save; a picture of a table becomes data; a scanned PDF is read page by page (up to 40 pages). English and the browser's own languages are read by default; 15 languages in all (Hindi, Marathi, Bengali, Gujarati, Punjabi, Tamil, Telugu, Urdu, Spanish, French, German, Portuguese, Arabic, Chinese, Japanese), each loaded only when needed. Used when there is no hosted AI to look at the picture |
| `assets/own-model.js`, `model/scorecard.json` | Sahil Lab Data AI, the studio's own model: reads its exam results, adds published versions to the on-device models, and says which questions it may answer. The scorecard is written by the training pipeline (`tools/sahil-lab-data-ai/`) |
| `assets/readers.js`, `stats.js`, `charts.js`, `brain-local.js`, `core.js` | File readers, statistics, charts, the on-device model, small helpers (from Open Data Company) |
| `assets/site.css`, `assets/studio.css` | Styles: the shared design, and this app's professional look: monochrome, dark by default (the sun button switches to light), sidebar of chats, a message box holding attach, Research, Deep, who answers, voice and send, and a live list of steps while it works |
| `img/logo.svg`, `img/logo-dark.svg`, `img/icon.svg` | Data AI Studio's own mark (an orbit around rising bars, with one point in orbit) in one colour, for light and dark; it is tinted to the text colour in the page. The tab and app icons are the white mark on a black tile |
| `img/sahil-lab-logo.webp` | The Sahil Lab logo, shown through a CSS mask so the drawing is never altered, only tinted for light or dark |
| `data/` | The two sample tables (the shop sales are made up for the demo; the countries table comes from Open Data Company) |
| `vendor/` | Third-party readers, WebLLM and Pyodide, see `vendor/README.md` |
| `tools/data-ai-studio/` (repository root) | Checks: headless-browser tests against a stand-in service (`bash tools/data-ai-studio/browser/run.sh`) the Python engine under Node (`node tools/data-ai-studio/check_engine.mjs`), and the file readers against pandas (`python3 tools/data-ai-studio/check_readers.py`) |

No build step: GitHub Pages serves this folder as it is. The main site's `tools/build_pages.py` does not touch it.
