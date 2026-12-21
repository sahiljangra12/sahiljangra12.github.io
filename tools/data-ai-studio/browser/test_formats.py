"""Every kind of file opens in the studio: the everyday formats in the page, the rest in their own worker with Python
(readers.py): databases, statistics packages, science and geo formats, models, archives, documents and sound. Each
sample in fixtures/ must open as a table with the right columns, or as a document, and nothing may leave the site."""
import os
from playwright.sync_api import sync_playwright
from lib import BASE, make, check, res

FX = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures")
# file -> columns that must be among the table's columns (and the least number of rows)
TABLES = {
    "arr.npy": (["value_0"], 30), "arrs.npz": (["value"], 10), "bank.ofx": (["trnamt", "name"], 3), "cal.ics": (["summary", "dtstart"], 2),
    "calls.vcf": (["chrom", "pos", "ref", "alt"], 2), "cap.pcap": (["source", "destination", "protocol"], 3), "catalog.xml": (["title", "price"], 6),
    "cells.h5ad": (["cell_type"], 30), "cities.rds": (["city", "pop", "big"], 3), "cities8.xpt": (["city", "population", "rate"], 3), "people.bson": (["name", "age", "address.city"], 3), "readings.cbor": (["sensor", "value", "ok"], 3), "scan.dcm": (["tag", "name", "value"], 5), "cloud.laz": (["x", "y", "z", "intensity"], 200), "bundle.7z": (["city", "sales"], 20), "access.accdb": (["A", "B", "C"], 2), "access.mdb": (["A", "B"], 1), "cities.xpt": (["city", "pop", "rate"], 3), "config.toml": (["name", "port"], 2),
    "data.mat": (["value_0"], 12), "dem.tif": (["x", "y", "band_1"], 600), "dump.sql": (["id", "name", "age"], 3), "feed.rss": (["title", "link"], 3),
    "frame.pkl": (["city", "sales"], 20), "frame.joblib": (["city", "sales"], 20), "genes.gtf": (["seqid", "start", "end"], 2), "grid.asc": (["band_1"], 6),
    "lab.h5": (["pressure", "temp"], 50), "m.mtx": (["row", "column", "value"], 14), "mini.pdb": (["chain", "residue"], 3), "model.joblib": (["name", "value"], 3),
    "model.pmml": (["name", "optype"], 2), "net.keras": (["layer", "type"], 3), "order.edi": (["segment"], 4), "people.yaml": (["name", "age"], 2),
    "places.fgb": (["name", "longitude", "latitude"], 3), "places.geojson": (["name", "pop"], 3), "places.gpkg": (["name", "longitude"], 3),
    "places.kml": (["name", "longitude"], 3), "places.kmz": (["name", "longitude"], 3), "places.shp": (["x", "y"], 3), "places_shp.zip": (["name", "pop", "latitude"], 3),
    "reads.fastq": (["id", "sequence"], 2), "regions.bed": (["chrom", "start"], 2), "rows.msgpack": (["a", "b"], 2), "sales-null.avro": (["city", "note"], 20),
    "sales.arrow": (["city", "units"], 20), "sales.avro": (["city", "sales"], 20), "sales.csv.bz2": (["city", "sales"], 20), "sales.csv.gz": (["city", "sales"], 20),
    "sales.csv.xz": (["city", "sales"], 20), "sales.csv.zst": (["city", "sales"], 20), "sales.feather": (["city", "units"], 20), "sales.orc": (["city", "units"], 20),
    "seqs.fasta": (["id", "length", "gc_percent"], 2), "shop.db": (["city", "state"], 2), "shop.sqlite": (["city", "state"], 2), "shop.duckdb": (["id", "item", "price"], 40),
    "stars.fits": (["star", "mag"], 2), "tables.html": (["a", "b"], 2), "tas.nc": (["time", "lat", "lon", "tas"], 24), "tas3.nc": (["tas"], 24),
    "tiny.onnx": (["operation"], 2), "tone.wav": (["time_s", "loudness_db"], 30), "track.gpx": (["ele", "time"], 5), "weights.safetensors": (["tensor", "shape"], 2),
    "bundle.zip": (["city", "sales"], 20), "bundle.tar.gz": (["city", "sales"], 20),
}

def opened(p, name):
    p.set_input_files("#file", os.path.join(FX, name))
    p.wait_for_function("""n => (typeof T !== 'undefined' && T && T.file && T.file.name === n && document.querySelectorAll('#fc-thread .msg').length >= 1)
                              || (document.querySelector('#fc-file') && document.querySelector('#fc-file').textContent === n && document.querySelectorAll('#fc-thread .msg').length >= 1)
                              || (document.querySelector('#status') && document.querySelector('#status').classList.contains('blocked') && !document.querySelector('#status').hidden)""", arg=name, timeout=240000)
    return p.evaluate("() => T ? { cols: T.cols.map(c => c.name), n: T.n, format: T.format, sheets: T.sheets || null, notes: T.notes } : { err: document.querySelector('#status').textContent }")

with sync_playwright() as pw:
    b = pw.chromium.launch()
    c, p, errs = make(b, public=True)
    p.add_init_script("try{localStorage.setItem('studio-cloud-auto','off')}catch(e){}")   # local reading only; the AI overview is tested in test_about
    outside = []
    p.on("request", lambda r: outside.append(r.url) if not r.url.startswith(BASE) and not r.url.startswith(("data:", "blob:")) else None)
    p.goto(BASE)
    for name, (cols, n) in TABLES.items():
        p.evaluate("() => { T = null; const s = document.querySelector('#status'); if (s) { s.classList.remove('blocked'); s.hidden = true; } }")
        r = opened(p, name)
        check(f"{name}: opens as a table with {', '.join(cols)}", "cols" in r and all(x in r["cols"] for x in cols) and r["n"] >= n, r)

    # tables inside one file: the picker switches between them
    r = opened(p, "shop.sqlite")
    check("several tables: the picker lists every table", r.get("sheets") and len(r["sheets"]) == 2, r)
    other = [s for s in r["sheets"] if "cities" not in s][0]
    check("several tables: a picker beside the file name in the chat", p.locator("#fc-sheet").is_visible() and p.get_attribute("#fc-sheet", "aria-label") == "Table")
    p.select_option("#fc-sheet", other)
    p.wait_for_function("s => T && T.sheet === s", arg=other, timeout=120000)
    check("several tables: choosing another opens it", "cities" not in p.evaluate("() => T.sheet"), p.evaluate("() => [T.sheet, T.cols.map(c => c.name)]"))
    r = opened(p, "frame.pkl")
    check("pickles carry a warning that they can run code", any("run code" in x for x in r["notes"]), r["notes"])

    # documents: PowerPoint is read for the chat
    p.set_input_files("#file", os.path.join(FX, "deck.pptx"))
    p.wait_for_function("() => document.querySelector('#fc-file') && document.querySelector('#fc-file').textContent === 'deck.pptx'", timeout=60000)
    txt = p.evaluate("() => FileChat.S && FileChat.S.doc ? FileChat.S.doc.pages.join('\\n') : document.body.innerText")
    check("pptx: slides and speaker notes are read as a document", "Quarterly results" in txt and "Hire two analysts" in txt and "Baltimore office" in txt, txt[:200])

    # formats a browser cannot open say how to get the data out
    tmp = os.path.join(os.environ.get("TMPDIR", "/tmp"), "fmt-test"); os.makedirs(tmp, exist_ok=True)
    for ext, word in [("wf1", "Export"), ("tflite", "ONNX"), ("jmp", "Export")]:
        f = os.path.join(tmp, "x." + ext); open(f, "wb").write(b"\x00\x01binary\x00" * 50)
        p.evaluate("() => { T = null; }")
        p.set_input_files("#file", f)
        p.wait_for_function("() => !document.querySelector('#status').hidden && document.querySelector('#status').textContent.length > 20", timeout=30000)
        s = p.inner_text("#status")
        check(f".{ext}: a clear answer on how to get the data out", word in s, s)

    # a file too big to read whole: DuckDB reads it from the disk, the first rows open, SQL sees all of it
    big = os.path.join(tmp, "big.csv")
    with open(big, "w") as fh:
        fh.write("id,group,value\n")
        for i in range(60000): fh.write(f"{i},{'abc'[i % 3]},{i * 0.5}\n")
    p.evaluate("() => { window.STUDIO_BIG_MB = 0.2; T = null; }")
    p.set_input_files("#file", big)
    p.wait_for_function("() => T && T.file && T.file.name === 'big.csv'", timeout=180000)
    r = p.evaluate("() => ({ n: T.n, format: T.format, notes: T.notes })")
    check("large file: read by DuckDB without loading it all", "DuckDB" in r["format"] and r["n"] == 60000, r)
    total = p.evaluate("async () => (await SQL.run('SELECT count(*) AS n, sum(value) AS s FROM full_file', 10, true)).rows[0]")
    check("large file: SQL sees the whole file as full_file", total[0] == 60000 and abs(total[1] - sum(i * 0.5 for i in range(60000))) < 1e-6, total)
    p.evaluate("() => { window.STUDIO_BIG_MB = 0; }")

    check("nothing left the site while reading files", not outside, outside[:5])
    check("no page errors", not errs, errs[:3])
    b.close()
import sys; print(f"{sum(res)}/{len(res)} passed"); sys.exit(0 if all(res) else 1)
