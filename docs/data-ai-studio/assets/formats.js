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
    "yaml yml toml msgpack mpk ics edi x12 pcap cap las edf nii nii.gz onnx safetensors gguf pt pth ckpt keras tfrecord tfrecords " +
    "zip tar tgz tar.gz tar.bz2 tar.xz tar.zst bz2 xz zst lz4").split(" "));
  const MEDIA = /^(wav|mp3|flac|ogg|oga|m4a|aac|opus|weba|mp4|m4v|mov|webm|mkv|avi)$/;
  /* formats a browser cannot open, and how to get the data out of them */
  const NO = {
    mdb: "Microsoft Access databases cannot be read in a browser. In Access, choose External Data → Export → Excel or Text File for each table, then open that file here.",
    accdb: "Microsoft Access databases cannot be read in a browser. In Access, choose External Data → Export → Excel or Text File for each table, then open that file here.",
    "7z": "7-Zip archives cannot be unpacked here yet. Unpack it, or re-pack the files as .zip, and open that.",
    rar: "RAR archives cannot be unpacked here yet. Unpack it, or re-pack the files as .zip, and open that.",
    bak: "A SQL Server backup has to be restored in SQL Server first. Export the tables as CSV (or a .sql script of INSERT statements) and open those.",
    gdb: "A File Geodatabase is a folder. Zip the whole .gdb folder and open the zip.",
    zarr: "A Zarr store is a folder. Convert it to NetCDF (in Python: xarray.open_zarr(path).to_netcdf('data.nc')) and open that.",
    jmp: "JMP tables can only be read by JMP. In JMP choose File → Export → Excel or CSV, then open that file.",
    wf1: "EViews workfiles can only be read by EViews. In EViews choose Proc → Export → Write Text-Lotus-Excel, then open that file.",
    por: "SPSS portable files (.por) are not read here. In SPSS or the free PSPP, open it and save as .sav, which opens here.",
    evtx: "Windows event logs are read by Windows. In Event Viewer choose Save All Events As → CSV, then open that file.",
    tsm: "InfluxDB storage files are internal to InfluxDB. Query the data out as CSV (influx query … --raw) and open that.",
    laz: "Compressed point clouds (.laz) are not read here yet. Decompress to .las (LAStools: laszip -i file.laz -o file.las), which opens here.",
    tflite: "TensorFlow Lite models are not read here yet. ONNX, safetensors, GGUF, Keras and PyTorch models open here and list their layers and weights.",
    pb: "TensorFlow .pb graphs are not read here yet. ONNX, safetensors, GGUF, Keras and PyTorch models open here and list their layers and weights.",
    snappy: "Raw Snappy files are not read here yet; Snappy-compressed Parquet and Avro files open as usual.",
    bson: "BSON is not read here yet. Export the collection as JSON (mongoexport --jsonArray) and open that.",
    cbor: "CBOR is not read here yet. Convert it to JSON and open that.",
    doc: "Old Word documents (.doc) are not read here. Save as .docx (or PDF) and open that.",
    ppt: "Old PowerPoint files (.ppt) are not read here. Save as .pptx and open that.",
    dcm: "DICOM images are not read here yet.",
    shx: "A .shx file is an index for a shapefile. Zip the .shp, .shx, .dbf and .prj together and open the zip.",
    prj: "A .prj file only names a map projection. Zip it with the shapefile's .shp, .shx and .dbf and open the zip.",
    cpg: "A .cpg file only names a shapefile's text encoding. Zip it with the .shp, .shx and .dbf and open the zip.",
  };
  const handles = name => PY.has(ext(name)) || MEDIA.test(ext(name)) || !!NO[ext(name)];
  /* tried as a table first, and opened as a document when it holds no table */
  const tableFirst = name => /^(sql|html?|xhtml|ya?ml|toml)$/.test(ext(name));

  function worker(name, bytes, choice, onStatus) {
    return new Promise((ok, no) => {
      const w = new Worker(new URL("assets/file-worker.js", document.baseURI), { type: "module" });
      const timer = setTimeout(() => { w.terminate(); no(new Error("Reading the file took more than three minutes, so it was stopped. A smaller part of it may open.")); }, 180000);
      w.onmessage = e => { const m = e.data; if (m.status) { if (onStatus) onStatus(m.status); return; } clearTimeout(timer); w.terminate(); m.ok ? ok(m.result) : no(new Error(m.error || "The file could not be read.")); };
      w.onerror = e => { if (e && e.preventDefault) e.preventDefault(); clearTimeout(timer); w.terminate(); no(new Error("The file reader could not start in this browser.")); };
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
    const bytes = u8 ? u8.slice().buffer : await file.arrayBuffer();
    const r = await worker(file.name, bytes, opt.sheet, status);
    if (!r.ok) throw new Error(r.error || "The file could not be read.");
    if (r.member) {                                                       // a file inside an archive: read it like any other file
      const inner = new File([r.memberBytes], r.member_name), out = await Readers.read(inner, { status });
      return Object.assign(out, { name: file.name, format: `${out.format || inner.name} in ${r.format}`, notes: (r.notes || []).concat(out.notes || []), sheets: r.tables && r.tables.length ? r.tables : undefined, sheet: r.table || undefined });
    }
    return { columns: r.columns, rows: r.rows, format: r.format, notes: r.notes || [], labels: {}, sheets: r.tables && r.tables.length ? r.tables : undefined, sheet: r.table || undefined, name: file.name };
  }
  return { handles, tableFirst, read, ext, NO };
})();
