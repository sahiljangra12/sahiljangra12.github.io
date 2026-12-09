# Data AI Studio

**Chat with your data.** Attach a spreadsheet or a PDF and ask it anything, typed or spoken. Data AI works out the
figures, runs the right statistical test, draws the chart and cites the page. Your file is read in your browser and is
never uploaded or stored.

Live: https://sahiljangra12.github.io/data-ai-studio/

A sister project of [Open Data Company](https://sahiljangra12.github.io/open-data-company/), where Data AI answers
questions about the world's open data. The studio started there as the "Your data" page and now lives in Sahil's main website, in this folder
(`docs/data-ai-studio/` of the `sahiljangra12.github.io` repository).

## What it does

- **Reads** tables (CSV and other text tables, Excel, OpenDocument, Numbers, dBase, JSON, GeoJSON, Parquet, SPSS, Stata,
  and any of them gzipped) and documents (PDF, Word .docx, text, Markdown, HTML, RTF), all in the browser.
- **Answers** questions about the file in a chat: totals, averages and figures by group, top rows, filters, correlation,
  group comparisons, trends, cross-tables and regressions, charts (bar, line, scatter, histogram), and for documents the
  passages that match, with page numbers.
- **Deeper analysis** below the chat: a profile of every column and nine analysis tools that pick the right test.

## Who answers

| Choice | What it is | What leaves the browser |
|---|---|---|
| Data AI (default) | Claude, through the Data AI service run by Open Data Company (`open-data-ai.netlify.app`, its `ai/` folder, `mode: "file"`) | A brief of the file (column profiles and four sample rows, or a document's opening and outline; a short document whole), then only what each tool returns |
| On this device | A small open model run by WebLLM on the device's GPU | Nothing |
| Built-in, no AI | Rules over the file for common questions; BM25 search for documents | Nothing |

The model never sees the file. It asks for tools (`describe_columns`, `aggregate`, `get_rows`, `run_test`, `show_chart`,
`search_document`, `read_pages`); the browser runs each one on the file and sends back only its result. Every AI answer
lists what was read. If the hosted service is resting or its daily allowance is used, the on-device model answers when it
is on, otherwise the built-in reader, with a note saying so. The hosted service is shared with Open Data Company and paid
from its daily budget.

## Layout

| Path | What |
|---|---|
| `index.html` | The page: the studio (greeting, glass composer, starters, chat) and the deeper analysis |
| `assets/chat.js` | The chat: document readers, the tools, the three brains, the window |
| `assets/analyse.js` | Reading a table, the column profile and the nine analysis tools |
| `assets/readers.js`, `stats.js`, `charts.js`, `brain-local.js`, `core.js` | File readers, statistics, charts, the on-device model, small helpers (from Open Data Company) |
| `assets/site.css`, `assets/studio.css` | Styles: the shared design, and this site's frame |
| `data/` | The two sample tables |
| `vendor/` | Third-party readers and WebLLM, see `vendor/README.md` |
| `tools/data-ai-studio/` (repository root) | Checks: headless-browser tests against a stand-in service (`bash tools/data-ai-studio/browser/run.sh`) and the file readers against pandas (`python3 tools/data-ai-studio/check_readers.py`) |

No build step: GitHub Pages serves this folder as it is. The main site's `tools/build_pages.py` does not touch it.
