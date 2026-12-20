# Third-party code

Loaded by the page only when a file needs it. Each is unchanged from its published build.

| File | What it does here | Licence |
|---|---|---|
| `xlsx.full.min.js` | SheetJS: reads Excel, OpenDocument, Numbers and dBase files, and Word's zip container | Apache-2.0 (`xlsx.LICENSE`) |
| `hyparquet.min.js` | Reads Parquet files | MIT (`hyparquet.LICENSE`) |
| `pdf.min.mjs`, `pdf.worker.min.mjs` | PDF.js 6.5.438: reads the text of PDF files | Apache-2.0 (`pdfjs.LICENSE`) |
| `tesseract/` | Tesseract.js 7.0.0 (`tesseract.min.js`, `worker.min.js`) with tesseract.js-core 7.0.0 (the three LSTM-only builds in `core/`: plain, SIMD and relaxed SIMD; the browser picks the fastest it supports) and the language models in `lang/` (tessdata 4.0.0 best_int, from the @tesseract.js-data packages 1.0.0, MIT; the models themselves are Apache-2.0 from tesseract-ocr/tessdata_best): English, and on demand Hindi, Marathi, Bengali, Gujarati, Punjabi, Tamil, Telugu, Urdu, Spanish, French, German, Portuguese, Arabic, Chinese (simplified) and Japanese. Reads text in pictures and scanned PDFs on the device (assets/ocr.js) | Apache-2.0 (`tesseract/LICENSE`; `tesseract/THIRD-PARTY-NOTICES.txt` for the bundled helpers) |
| `web-llm.js` | WebLLM: runs the optional on-device model through WebGPU | Apache-2.0 (`web-llm.LICENSE`) |
| `pyodide/` | Pyodide 314.0.8: CPython 3.14 compiled to WebAssembly, with numpy, pandas, scipy, statsmodels, scikit-learn and what they need (patsy, python-dateutil, pytz, tzdata, six, packaging, joblib, threadpoolctl). The Python analysis engine. Files are from the official release at github.com/pyodide/pyodide (`pyodide-314.0.8.tar.bz2`); only the packages the engine uses are kept | Pyodide MPL-2.0; Python PSF-2.0; numpy, pandas, scipy, statsmodels, scikit-learn, patsy, joblib, threadpoolctl BSD-3-Clause; python-dateutil Apache-2.0/BSD-3-Clause; pytz, six MIT; tzdata, packaging Apache-2.0. Each wheel carries its own licence file | Also the release's packages for opening other file types, loaded only when such a file is opened (file-worker.js): pyarrow, h5py, xarray, geopandas, fiona, shapely, pyproj, pyshp, rasterio, biopython, pysam, astropy, lxml, pyyaml, msgpack, zstandard, lz4 and their dependencies, with their entries in pyodide-lock.json, plus the pure-Python `rdata-1.1.0-py3-none-any.whl` from PyPI (MIT) for R data files.
| `duckdb/` | DuckDB-WASM 1.33.1 (the "eh" build: `duckdb-eh.wasm`, `duckdb-browser-eh.worker.js`) with Apache Arrow 17.0.0, bundled once with esbuild into `duckdb.min.mjs` (exports `AsyncDuckDB`, `ConsoleLogger`, `LogLevel`, `vectorFromArray`, `Table`, `Float64`, `Utf8`). The SQL engine behind Explore → SQL and SQL typed in the chat (assets/sql.js); loaded only when SQL is first used | DuckDB MIT (`duckdb/LICENSE`); Apache Arrow Apache-2.0 (`duckdb/apache-arrow.LICENSE`, `duckdb/apache-arrow.NOTICE`) |
| `wllama/` | wllama 4.1.0 (`wllama.min.mjs`, `wllama.wasm`) and its compat build from @wllama/wllama-compat 4.1.0 (`compat/wllama.wasm`, for browsers without JSPI or relaxed SIMD, such as Safari): llama.cpp compiled to WebAssembly. Runs the on-device model's GGUF copy on the processor in browsers without WebGPU (assets/brain-local.js). Both builds are served from this site, not a CDN | MIT (`wllama/LICENSE`); llama.cpp MIT |
| `vega/` | Vega 6.4.3, Vega-Lite 6.5.0 and vega-embed 7.5.0 (with vega-tooltip 1.1.1 and vega-themes 3.0.0), bundled once with esbuild into `vega.min.mjs` (exports `embed`). Draws the charts in the chat and in Explore once loaded (assets/vl.js); loaded only when a chart is shown | BSD-3-Clause (`vega/*.LICENSE`); the d3 modules inside are ISC |
| `typst/` | typst.ts 0.7.0 (Typst 0.14 compiled to WebAssembly: `typst_ts_web_compiler_bg.wasm`) with tex-to-typst 0.0.22, bundled once with esbuild into `typst.min.mjs`; and the fonts Typst ships with (`fonts/`: New Computer Modern 10 and Math, DejaVu Sans Mono, from @typst-wasm/fonts 1.0.0). Typesets reports as PDF (assets/report.js); loaded only when a report is made | typst.ts Apache-2.0 (`typst/typst.ts.LICENSE`); tex-to-typst MIT (`typst/tex-to-typst.LICENSE`); fonts SIL OFL 1.1 and Bitstream Vera (`typst/fonts/FONTS-LICENSE.txt`) |
| `webr/` | webR 0.6.1 (R compiled to WebAssembly, by the R Consortium / Posit): `webr.mjs` (the package's browser build, `dist/webr.js`), `webr-worker.js`, `R.js`, `R.wasm`, the BLAS and LAPACK libraries and `vfs/` (base R and its recommended packages). From the npm package `webr`. webR's own code is MIT; R is GPL-2 or later (source: https://github.com/r-wasm/webr and https://cran.r-project.org/sources.html). See `LICENSE.md` |
| `libarchive/` | libarchive.js 2.0.2 (MIT; libarchive itself is BSD): unpacks RAR, 7-Zip and other archives in the page. From the npm package `libarchive.js` (`dist/`) |
| `las/` | `las.min.mjs`: the LAS/LAZ loader of loaders.gl 4.5.5 (MIT) with laz-perf (Apache-2.0) inside, bundled with esbuild from `@loaders.gl/las` and `@loaders.gl/core`. Used with `worker: false`, so nothing is fetched |
| `pyodide/pydicom-3.0.2-py3-none-any.whl` | pydicom 3.0.2 from PyPI (MIT), for DICOM files |
| `mdb/` | mdb-reader 3.2.2 (MIT) with the `buffer` and crypto shims a browser needs, bundled with esbuild: reads Microsoft Access .mdb and .accdb files |
| `embed/` | Meaning search. `ort.wasm.min.mjs` and `ort-wasm-simd-threaded.wasm`: ONNX Runtime Web 1.31.0-dev.20260914 (MIT), its WebAssembly-only build (`dist/ort.wasm.bundle.min.mjs`). `models/Xenova/all-MiniLM-L6-v2/`: the sentence-transformers model all-MiniLM-L6-v2 (Apache-2.0) as quantized ONNX, with its tokenizer files; taken from the npm package `@ryanstark24/sfgraph-models` 1.10.0, which redistributes the files of huggingface.co/Xenova/all-MiniLM-L6-v2 (sha256 of `model_quantized.onnx`: afdb6f1a0e45b715d0bb9b11772f032c399babd23bfc31fed1c170afc848bdb1, as in that package's manifest). The tokenizer itself is written in `assets/embed-worker.js` |
| `pyodide/matplotlib-3.10.8-*.whl`, `contourpy-1.3.3-*.whl`, `cycler-0.12.1-*.whl`, `fonttools-4.62.1-*.whl`, `kiwisolver-1.5.0-*.whl` | matplotlib and what it needs, from the official Pyodide 314.0.8 release on GitHub; sha256 of each matches `pyodide-lock.json`. For figures in Python scripts. |
| `pyodide/seaborn-0.13.2-py3-none-any.whl` | seaborn 0.13.2 from PyPI (BSD-3-Clause), pure Python; added to `pyodide-lock.json` with its sha256 so it loads like the others. |

## pptxgenjs/

PptxGenJS 3.12.0 (`pptxgen.bundle.js`, MIT, `pptxgenjs/LICENSE`), from npm. Writes PowerPoint decks for Save → Slides
(assets/deck.js); loaded the first time a deck is made.

## geo/

Shapes for dashboard maps: `countries-110m.json` from world-atlas 2.0.2 and `states-10m.json` from us-atlas 3.0.1 (both
ISC, Natural Earth and US Census data; `world-atlas.LICENSE`, `us-atlas.LICENSE`). `places.json` maps country names,
ISO3 and ISO2 codes (from i18n-iso-countries 7.14.0, MIT, `i18n-iso-countries.LICENSE`) and US-state names, postal
codes and FIPS codes to the shapes' ids; made once from those packages.
