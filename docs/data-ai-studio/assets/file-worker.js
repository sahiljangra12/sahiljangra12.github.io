/* Data AI Studio: opening files the page's own readers do not know (readers.py, in Pyodide).

   A worker of its own, apart from the analysis engine, started for one file and ended after it: some formats (pickle,
   joblib) can run code when opened, so they open here, where nothing can reach the internet (fetch answers only for the
   engine's own package files) or the page. Each format's libraries load only when a file needs them.

   Messages in: { op: "read", name, bytes, choice }. Out: { ok, result } (and { status } notes), where result is what
   readers.py returned; for a file inside an archive, result.memberBytes holds the inner file. */
import { loadPyodide } from "../vendor/pyodide/pyodide.mjs";
const BASE = new URL("../vendor/pyodide/", import.meta.url).href;
const note = text => postMessage({ status: text });
/* the packages each kind of file needs (Pyodide names); anything missing is loaded when Python asks for it */
const NEED = [
  [/^(pkl|pickle|pck|pcl|joblib)$/, ["joblib", "pyarrow"]], [/^(mat|mtx)$/, ["scipy"]], [/^(orc|feather|arrow|ipc|arrows)$/, ["pyarrow"]],
  [/^(h5|hdf5|he5|loom|h5mu|nwb|h5ad)$/, ["h5py"]], [/^(nc|nc4|cdf|netcdf)$/, ["xarray", "h5py", "scipy"]],
  [/^gpkg$/, ["shapely"]], [/^gpx$/, ["lxml"]], [/^(fgb|topojson|gml|geojson|shp|zip)$/, ["geopandas", "fiona", "pyshp"]],
  [/^(tif|tiff|geotiff|img|jp2|vrt|dem|grib|grb|grb2|grib2|hgt|bil|asc|hdf)$/, ["rasterio"]],
  [/^(fasta|fa|fna|faa|fastq|fq|pdb|cif|mmcif)$/, ["biopython"]], [/^(vcf|bcf|sam|bam|cram)$/, ["pysam"]],
  [/^(fits|fit|fts)$/, ["astropy"]], [/^(xml|rss|atom|xbrl|pmml|svg|xsd|plist|rdf|gexf|graphml|mzml|mzxml|kml|html|htm|xhtml)$/, ["lxml"]],
  [/^(yaml|yml)$/, ["pyyaml"]], [/^(dcm|dicom)$/, [BASE + "pydicom-3.0.2-py3-none-any.whl"]], [/^(msgpack|mpk)$/, ["msgpack"]], [/^(zst)$/, ["zstandard"]], [/^(lz4)$/, ["lz4"]], [/^(rds|rda|rdata)$/, [BASE + "rdata-1.1.0-py3-none-any.whl", "xarray", "typing-extensions"]],
];
const MODULE_TO_PACKAGE = { pydicom: BASE + "pydicom-3.0.2-py3-none-any.whl", rdata: BASE + "rdata-1.1.0-py3-none-any.whl", typing_extensions: "typing-extensions", sklearn: "scikit-learn", Bio: "biopython", yaml: "pyyaml", netCDF4: "netcdf4", PIL: "pillow", shapefile: "pyshp", lz4: "lz4", zstandard: "zstandard" };
let py = null;
function lockDown() {
  const real = self.fetch.bind(self);
  const guarded = (input, init) => { let u = ""; try { u = new URL(typeof Request === "function" && input instanceof Request ? input.url : String(input), self.location.href).href; } catch (e) { /* refused below */ } return u.startsWith(BASE) ? real(input, init) : Promise.reject(new TypeError("Files open without the internet.")); };
  Object.defineProperty(self, "fetch", { value: guarded, writable: false, configurable: false });
  for (const k of ["XMLHttpRequest", "WebSocket", "EventSource", "Worker", "SharedWorker", "BroadcastChannel", "WebTransport", "RTCPeerConnection", "RTCDataChannel", "importScripts"]) {
    try { Object.defineProperty(self, k, { value: undefined, writable: false, configurable: false }); } catch (e) { /* not present */ }
  }
}
async function boot() {
  note("Setting up the file reader in your browser (about 10–20 seconds the first time; instant after that)");
  const source = await (await fetch(new URL("readers.py", import.meta.url))).text();
  py = await loadPyodide({ indexURL: BASE, stdout() {}, stderr() {} });
  await py.loadPackage(["numpy", "pandas"], { messageCallback() {}, errorCallback() {} });
  lockDown();
  py.runPython(source);
}
const extOf = name => { const n = name.toLowerCase(), m = /\.(tar\.(gz|bz2|xz|zst)|nii\.gz)$/.exec(n); return m ? m[1] : (n.match(/\.([a-z0-9]+)$/) || [, ""])[1]; };
async function load(pkgs) {
  const want = [...new Set(pkgs)].filter(p => p);
  if (!want.length) return;
  note("Loading the reader for this kind of file (first time only; instant after that)");
  await py.loadPackage(want, { messageCallback() {}, errorCallback() {} });
}
onmessage = async e => {
  const m = e.data;
  try {
    if (!py) await boot();
    const ext = extOf(m.name), path = "/tmp/in/" + m.name.replace(/[\/\\]/g, "_");
    py.FS.mkdirTree("/tmp/in"); py.FS.writeFile(path, new Uint8Array(m.bytes));
    await load(NEED.filter(([re]) => re.test(ext)).flatMap(([, p]) => p));
    note("Reading the file");
    let r;
    for (let tries = 0; tries < 4; tries++) {
      r = JSON.parse(py.globals.get("read_json")(path, m.name, m.choice || null));
      if (r.ok || !r.missing) break;
      const pkg = MODULE_TO_PACKAGE[r.missing] || r.missing.toLowerCase();
      try { await load([pkg]); } catch (x) { r.error = `This file needs ${r.missing}, which is not available here.`; break; }
    }
    if (r.ok && r.member) { const b = py.FS.readFile(r.member); r.memberBytes = b.buffer.slice(b.byteOffset, b.byteOffset + b.byteLength); }
    postMessage({ ok: true, result: r }, r.memberBytes ? [r.memberBytes] : []);
  } catch (err) {
    const m = String((err && err.message) || err);
    postMessage({ ok: false, error: /null function|fatal error|memory access out of bounds|unreachable/i.test(m) ? "The reader for this file type stopped with an internal error, so the file could not be opened here." : m.split("\n").slice(-3).join(" ").slice(0, 500).replace(/([^.])$/, "$1.") });
  }
};
