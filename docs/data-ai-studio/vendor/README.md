# Third-party code

Loaded by the page only when a file needs it. Each is unchanged from its published build.

| File | What it does here | Licence |
|---|---|---|
| `xlsx.full.min.js` | SheetJS: reads Excel, OpenDocument, Numbers and dBase files, and Word's zip container | Apache-2.0 (`xlsx.LICENSE`) |
| `hyparquet.min.js` | Reads Parquet files | MIT (`hyparquet.LICENSE`) |
| `pdf.min.mjs`, `pdf.worker.min.mjs` | PDF.js 6.5.438: reads the text of PDF files | Apache-2.0 (`pdfjs.LICENSE`) |
| `tesseract/` | Tesseract.js 7.0.0 (`tesseract.min.js`, `worker.min.js`) with tesseract.js-core 7.0.0 (the three LSTM-only builds in `core/`: plain, SIMD and relaxed SIMD; the browser picks the fastest it supports) and the language models in `lang/` (tessdata 4.0.0 best_int, from the @tesseract.js-data packages 1.0.0, MIT; the models themselves are Apache-2.0 from tesseract-ocr/tessdata_best): English, and on demand Hindi, Marathi, Bengali, Gujarati, Punjabi, Tamil, Telugu, Urdu, Spanish, French, German, Portuguese, Arabic, Chinese (simplified) and Japanese. Reads text in pictures and scanned PDFs on the device (assets/ocr.js) | Apache-2.0 (`tesseract/LICENSE`; `tesseract/THIRD-PARTY-NOTICES.txt` for the bundled helpers) |
| `web-llm.js` | WebLLM: runs the optional on-device model through WebGPU | Apache-2.0 (`web-llm.LICENSE`) |
| `pyodide/` | Pyodide 314.0.8: CPython 3.14 compiled to WebAssembly, with numpy, pandas, scipy, statsmodels, scikit-learn and what they need (patsy, python-dateutil, pytz, tzdata, six, packaging, joblib, threadpoolctl). The Python analysis engine. Files are from the official release at github.com/pyodide/pyodide (`pyodide-314.0.8.tar.bz2`); only the packages the engine uses are kept | Pyodide MPL-2.0; Python PSF-2.0; numpy, pandas, scipy, statsmodels, scikit-learn, patsy, joblib, threadpoolctl BSD-3-Clause; python-dateutil Apache-2.0/BSD-3-Clause; pytz, six MIT; tzdata, packaging Apache-2.0. Each wheel carries its own licence file |
| `duckdb/` | DuckDB-WASM 1.33.1 (the "eh" build: `duckdb-eh.wasm`, `duckdb-browser-eh.worker.js`) with Apache Arrow 17.0.0, bundled once with esbuild into `duckdb.min.mjs` (exports `AsyncDuckDB`, `ConsoleLogger`, `LogLevel`, `vectorFromArray`, `Table`, `Float64`, `Utf8`). The SQL engine behind Explore → SQL and SQL typed in the chat (assets/sql.js); loaded only when SQL is first used | DuckDB MIT (`duckdb/LICENSE`); Apache Arrow Apache-2.0 (`duckdb/apache-arrow.LICENSE`, `duckdb/apache-arrow.NOTICE`) |
