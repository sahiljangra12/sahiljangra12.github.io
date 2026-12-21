/* Data AI Studio: every other file type. readers.js reads the everyday formats itself (delimited text, spreadsheets, JSON,
   Parquet, SPSS, Stata); this sends the rest to readers.py in its own worker (file-worker.js), and reads sound and video
   here. A file inside an archive comes back to readers.js, so it is read like any other file. Formats that cannot be
   opened in a browser get a plain answer saying how to get the data out instead.
   Needs readers.js (Readers). Sets Formats. */
const Formats = (() => {
  const ext = name => { const n = String(name || "").toLowerCase(), m = /\.(tar\.(gz|bz2|xz|zst)|nii\.gz)$/.exec(n); return m ? m[1] : (n.match(/\.([a-z0-9]+)$/) || [, ""])[1]; };
  const PY = new Set(("pkl pickle pck pcl joblib npy npz mat mtx sqlite sqlite3 db db3 s3db sl3 sql orc feather arrow ipc arrows avro sas7bdat xpt rds rda rdata " +
    "h5 hdf5 he5 hdf loom h5mu nwb h5ad nc nc4 cdf netcdf fits fit fts gpkg fgb gpx kml kmz topojson gml shp asc tif tiff geotiff img jp2 vrt dem grib grb grb2 grib2 hgt bil " +
    "fasta fa fna faa fastq fq vcf bcf sam bam cram bed gff gff3 gtf pdb cif mmcif mzml mzxml ofx qfx qbo xml rss atom xbrl pmml svg xsd plist rdf gexf graphml html htm xhtml " +
    "yaml yml toml msgpack mpk ics edi x12 pcap cap las edf nii nii.gz bson cbor dcm dicom onnx safetensors gguf pt pth ckpt keras tfrecord tfrecords " +
    "zip tar tgz tar.gz tar.bz2 tar.xz tar.zst bz2 xz zst lz4").split(" "));
  const MEDIA = /^(wav|mp3|flac|ogg|oga|m4a|aac|opus|weba|mp4|m4v|mov|webm|mkv|avi)$/;
  /* formats a browser cannot open, and how to get the data out of them */
  const NO = {
    bak: "A SQL Server backup has to be restored in SQL Server first. Export the tables as CSV (or a .sql script of INSERT statements) and open those.",
    gdb: "A File Geodatabase is a folder. Zip the whole .gdb folder and open the zip.",
    zarr: "A Zarr store is a folder. Convert it to NetCDF (in Python: xarray.open_zarr(path).to_netcdf('data.nc')) and open that.",
    jmp: "JMP tables can only be read by JMP. In JMP choose File → Export → Excel or CSV, then open that file.",
    wf1: "EViews workfiles can only be read by EViews. In EViews choose Proc → Export → Write Text-Lotus-Excel, then open that file.",
    por: "SPSS portable files (.por) are not read here. In SPSS or the free PSPP, open it and save as .sav, which opens here.",
    evtx: "Windows event logs are read by Windows. In Event Viewer choose Save All Events As → CSV, then open that file.",
    tsm: "InfluxDB storage files are internal to InfluxDB. Query the data out as CSV (influx query … --raw) and open that.",
    tflite: "TensorFlow Lite models are not read here yet. ONNX, safetensors, GGUF, Keras and PyTorch models open here and list their layers and weights.",
    pb: "TensorFlow .pb graphs are not read here yet. ONNX, safetensors, GGUF, Keras and PyTorch models open here and list their layers and weights.",
    snappy: "Raw Snappy files are not read here yet; Snappy-compressed Parquet and Avro files open as usual.",
    doc: "Old Word documents (.doc) are not read here. Save as .docx (or PDF) and open that.",
    ppt: "Old PowerPoint files (.ppt) are not read here. Save as .pptx and open that.",
    shx: "A .shx file is an index for a shapefile. Zip the .shp, .shx, .dbf and .prj together and open the zip.",
    prj: "A .prj file only names a map projection. Zip it with the shapefile's .shp, .shx and .dbf and open the zip.",
    cpg: "A .cpg file only names a shapefile's text encoding. Zip it with the .shp, .shx and .dbf and open the zip.",
  };
  const ARCH = /^(rar|7z|cab|iso|lha|lzh|arj|cpio|xar|ar|deb|rpm)$/;              // archives unpacked here by libarchive (WebAssembly)
  const handles = name => PY.has(ext(name)) || MEDIA.test(ext(name)) || ARCH.test(ext(name)) || /^(laz|mdb|accdb|accde|mde)$/.test(ext(name)) || !!NO[ext(name)];
  const DATA = /\.(csv|tsv|tab|txt|dat|psv|xlsx?|xlsm|xlsb|ods|json|jsonl|ndjson|parquet|sav|zsav|dta|sas7bdat|xpt|rds|rda|rdata|feather|arrow|orc|avro|sqlite3?|db|duckdb|h5|hdf5|h5ad|nc|nc4|gpkg|geojson|shp|kml|gpx|fgb|tif|tiff|fits|fasta|fa|fastq|fq|vcf|bam|bed|gff|gtf|xml|yaml|yml|toml|pkl|pickle|joblib|npy|npz|mat|zip|gz|tar|tgz)$/i;
  /* an archive this page unpacks itself: list what is inside, open the data file (the largest, or the one chosen) */
  async function unarchive(file, opt, status) {
    status("Unpacking the archive");
    const { Archive } = await import("../vendor/libarchive/libarchive.mjs");
    const archive = await Archive.open(file);
    if (await archive.hasEncryptedData()) throw new Error("This archive is protected with a password, so it cannot be unpacked here. Unpack it with its password and open the file inside.");
    const entries = (await archive.getFilesArray()).map(e => ({ path: (e.path || "") + e.file.name, file: e.file })).filter(e => !/(^|\/)(__MACOSX|\.)/.test(e.path));
    if (!entries.length) throw new Error("The archive is empty.");
    const data = entries.filter(e => DATA.test(e.path)), pool = data.length ? data : entries;
    const pick = pool.find(e => e.path === opt.sheet) || pool.slice().sort((a, b) => (b.file.size || 0) - (a.file.size || 0))[0];
    const inner = await pick.file.extract();
    const named = new File([inner], pick.path.split("/").pop());
    const out = await Readers.read(named, { status });
    return Object.assign(out, { name: file.name, format: `${out.format || named.name} in ${ext(file.name).toUpperCase()} archive`, notes: [`Opened ${pick.path} from the archive${pool.length > 1 ? `; ${pool.length} data files are inside` : ""}.`].concat(out.notes || []),
      sheets: pool.length > 1 ? pool.map(e => e.path) : out.sheets, sheet: pool.length > 1 ? pick.path : out.sheet });
  }
  /* a Microsoft Access database (.mdb, .accdb), read here by mdb-reader: each table is a table */
  async function access(file, opt, status) {
    status("Reading the Access database");
    const { MDBReader, Buffer } = await import("../vendor/mdb/mdb.min.mjs");
    let db; try { db = new MDBReader(Buffer.from(await file.arrayBuffer())); } catch (e) { throw new Error(/password|encrypt/i.test(e.message || "") ? "This Access database is protected with a password, so it cannot be opened here." : "This Access database could not be read. It may be damaged, or saved by a version this reader does not know."); }
    const names = db.getTableNames(); if (!names.length) throw new Error("This Access database holds no tables.");
    const sized = names.map(n => { try { return [n, db.getTable(n).rowCount]; } catch (e) { return [n, 0]; } }).sort((a, b) => (b[1] > 0) - (a[1] > 0) || a[0].localeCompare(b[0]));
    const pick = names.includes(opt.sheet) ? opt.sheet : sized[0][0], t = db.getTable(pick), cols = t.getColumnNames(), total = t.rowCount, cap = 500000;
    const data = t.getData({ rowLimit: cap }), cell = v => (v === null || v === undefined ? null : v instanceof Date ? v : typeof v === "bigint" ? Number(v) : typeof v === "boolean" ? v : typeof v === "object" ? (v.byteLength !== undefined ? `(${v.byteLength} bytes)` : JSON.stringify(v)) : typeof v === "string" && /^-?\d+\.\d+$/.test(v) && v.length < 20 ? +v : v);
    return { columns: cols, rows: data.map(r => cols.map(c => cell(r[c]))), format: "Access database", labels: {}, name: file.name, sheets: names.length > 1 ? sized.map(x => x[0]) : undefined, sheet: pick,
      notes: [names.length > 1 ? `${names.length} tables in this database; showing ${pick}.` : `Table ${pick}.`].concat(total > cap ? [`The first ${cap.toLocaleString("en-US")} of ${total.toLocaleString("en-US")} rows.`] : []) };
  }
  /* a LAZ point cloud: decoded here (laz-perf, WebAssembly, through loaders.gl) */
  async function laz(file, status) {
    status("Decoding the point cloud");
    const { LAZPerfLoader, parse } = await import("../vendor/las/las.min.mjs");
    const r = await parse(await file.arrayBuffer(), LAZPerfLoader, { worker: false, las: { shape: "mesh", fp64: true } });
    const P = r.attributes.POSITION.value, n = r.header.vertexCount, step = Math.max(1, Math.ceil(n / 500000)), extra = Object.keys(r.attributes).filter(k => k !== "POSITION" && k !== "COLOR_0");
    const cols = ["x", "y", "z", ...extra, ...(r.loaderData.hasColor ? ["red", "green", "blue"] : [])], rows = [];
    for (let i = 0; i < n; i += step) { const row = [P[i * 3], P[i * 3 + 1], P[i * 3 + 2]]; for (const k of extra) row.push(r.attributes[k].value[i]); if (r.loaderData.hasColor) { const c = r.attributes.COLOR_0, w = c.size; row.push(c.value[i * w], c.value[i * w + 1], c.value[i * w + 2]); } rows.push(row); }
    return { columns: cols, rows, format: "LAZ point cloud", labels: {}, name: file.name, notes: [`${n.toLocaleString("en-US")} points${step > 1 ? `; every ${step}th point is shown` : ""}. Coordinates in the file's own units.`] };
  }
  /* tried as a table first, and opened as a document when it holds no table */
  const tableFirst = name => /^(sql|html?|xhtml|ya?ml|toml)$/.test(ext(name));

  function worker(name, bytes, choice, onStatus) {
    return new Promise((ok, no) => {
      const w = new Worker(new URL("assets/file-worker.js", document.baseURI), { type: "module" });
      const t0 = Date.now(); let said = "";                               // a seconds counter, so a long first load never looks frozen
      const tick = setInterval(() => { const s = Math.round((Date.now() - t0) / 1000); if (said && s >= 3 && onStatus) onStatus(`${said} · ${s} s`); }, 1000);
      const done = () => { clearTimeout(timer); clearInterval(tick); w.terminate(); };
      const timer = setTimeout(() => { done(); no(new Error("Reading the file took more than three minutes, so it was stopped. A smaller part of it may open.")); }, 180000);
      w.onmessage = e => { const m = e.data; if (m.status) { said = m.status; if (onStatus) onStatus(m.status); return; } done(); m.ok ? ok(m.result) : no(new Error(m.error || "The file could not be read.")); };
      w.onerror = e => { if (e && e.preventDefault) e.preventDefault(); done(); no(new Error("The file reader could not start in this browser.")); };
      w.postMessage({ op: "read", name, bytes, choice: choice || null }, [bytes]);
    });
  }
  async function media(file, e) {
    const video = /^(mp4|m4v|mov|webm|mkv|avi)$/.test(e), notes = [];
    if (video) {
      const v = document.createElement("video"), url = URL.createObjectURL(file); v.preload = "metadata"; v.muted = true; v.src = url;
      await new Promise((ok, no) => { v.onloadedmetadata = ok; v.onerror = () => no(new Error("This video cannot be played by this browser, so its details cannot be read.")); setTimeout(() => no(new Error("This video took too long to open.")), 20000); });
      const row = [file.name, +v.duration.toFixed(3), v.videoWidth, v.videoHeight, file.size, file.type || e]; URL.revokeObjectURL(url);
      return { columns: ["file", "duration_s", "width_px", "height_px", "bytes", "type"], rows: [row], format: "Video", notes: ["The video's details. Its sound and pictures are not analysed here."] };
    }
    const Ctx = window.OfflineAudioContext || window.webkitOfflineAudioContext; if (!Ctx) throw new Error("This browser cannot decode sound.");
    const buf = await new Ctx(1, 1, 44100).decodeAudioData(await file.arrayBuffer()).catch(() => { throw new Error("This sound file cannot be decoded by this browser."); });
    const step = 0.05, n = Math.floor(buf.duration / step), rows = [], ch = [...Array(buf.numberOfChannels)].map((_, i) => buf.getChannelData(i)), per = Math.floor(buf.sampleRate * step);
    for (let k = 0; k < n && rows.length < 500000; k++) {
      let s = 0, peak = 0; for (const c of ch) for (let i = k * per; i < (k + 1) * per; i++) { const x = c[i]; s += x * x; if (Math.abs(x) > peak) peak = Math.abs(x); }
      const rms = Math.sqrt(s / (per * ch.length)); rows.push([+(k * step).toFixed(3), rms ? +(20 * Math.log10(rms)).toFixed(2) : -120, +peak.toFixed(4)]);
    }
    notes.push(`${buf.duration.toFixed(2)} s of sound, ${buf.numberOfChannels} channel${buf.numberOfChannels > 1 ? "s" : ""} at ${buf.sampleRate.toLocaleString("en-US")} Hz. One row per 50 ms: loudness (dB, 0 is full scale) and peak level.`);
    return { columns: ["time_s", "loudness_db", "peak"], rows, format: "Sound", notes };
  }
  async function read(file, opt = {}, u8) {
    const e = ext(file.name), status = opt.status || (t => { const s = document.getElementById("status"); if (s) { s.hidden = false; s.textContent = t + "."; } });
    if (NO[e]) throw new Error(NO[e]);
    if (MEDIA.test(e)) return media(file, e);
    if (ARCH.test(e)) return unarchive(file, opt, status);
    if (e === "laz") return laz(file, status);
    if (/^(mdb|accdb|accde|mde)$/.test(e)) return access(file, opt, status);
    const bytes = u8 ? u8.slice().buffer : await file.arrayBuffer();
    const r = await worker(file.name, bytes, opt.sheet, status);
    if (!r.ok) throw new Error(r.error || "The file could not be read.");
    if (r.member) {                                                       // a file inside an archive: read it like any other file
      const inner = new File([r.memberBytes], r.member_name);
      if (!opt.sheet && /\.(pdf|docx?|pptx|odt|rtf|md|markdown|html?|txt|text|png|jpe?g|gif|webp|heic|bmp|tiff?|py|ipynb|r|do|sql)$/i.test(inner.name))
        return { memberFile: inner, name: file.name, format: r.format, notes: r.notes || [], sheets: r.tables && r.tables.length ? r.tables : undefined, sheet: r.table || undefined };   // a document or picture inside: opened as one (analyse.js)
      const out = await Readers.read(inner, { status });
      return Object.assign(out, { name: file.name, format: `${out.format || inner.name} in ${r.format}`, notes: (r.notes || []).concat(out.notes || []), sheets: r.tables && r.tables.length ? r.tables : undefined, sheet: r.table || undefined });
    }
    return { columns: r.columns, rows: r.rows, format: r.format, notes: r.notes || [], labels: {}, sheets: r.tables && r.tables.length ? r.tables : undefined, sheet: r.table || undefined, name: file.name };
  }
  return { handles, tableFirst, read, ext, NO };
})();
