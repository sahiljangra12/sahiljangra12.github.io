"""Writes the sample files in fixtures/ that test_formats.py opens (needs numpy, pandas, h5py, geopandas, pyarrow and friends; the files are committed, so this runs only to remake them)."""
import os, json, sqlite3, gzip, zipfile, tarfile, bz2, lzma, io, pickle, struct
import numpy as np, pandas as pd
D = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures"); os.makedirs(D, exist_ok=True); P = lambda n: os.path.join(D, n)
rng = np.random.default_rng(1)
df = pd.DataFrame({"city": ["Austin", "Miami", "Denver", "Seattle", "Boston"] * 4, "year": np.repeat([2021, 2022, 2023, 2024], 5),
                   "sales": np.round(rng.normal(100, 15, 20), 2), "units": rng.integers(1, 50, 20)})
# databases
con = sqlite3.connect(P("shop.sqlite")); df.to_sql("sales", con, index=False); pd.DataFrame({"city": ["Austin", "Miami"], "state": ["TX", "FL"]}).to_sql("cities", con, index=False); con.close()
import shutil; shutil.copy(P("shop.sqlite"), P("shop.db"))
open(P("dump.sql"), "w").write("-- MySQL dump\nCREATE TABLE `people` (`id` int NOT NULL AUTO_INCREMENT, `name` varchar(40), `age` int, PRIMARY KEY (`id`)) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;\nINSERT INTO `people` VALUES (1,'Ana',34),(2,'Ben',41),(3,'Chi',29);\n")
# python objects
df.to_pickle(P("frame.pkl"))
import joblib
from sklearn.linear_model import LinearRegression
m = LinearRegression().fit(df[["units"]], df["sales"]); joblib.dump(m, P("model.joblib")); joblib.dump(df, P("frame.joblib"))
np.save(P("arr.npy"), rng.normal(size=(30, 3))); np.savez(P("arrs.npz"), a=np.arange(10), b=rng.normal(size=(5, 2)))
import scipy.io; scipy.io.savemat(P("data.mat"), {"temps": rng.normal(20, 3, (12, 2)), "label": "x"})
import scipy.sparse; scipy.io.mmwrite(P("m.mtx"), scipy.sparse.random(8, 6, density=0.3, random_state=1))
# archives
with zipfile.ZipFile(P("bundle.zip"), "w") as z: z.writestr("data/sales.csv", df.to_csv(index=False)); z.writestr("readme.txt", "hello")
open(P("sales.csv.gz"), "wb").write(gzip.compress(df.to_csv(index=False).encode()))
with tarfile.open(P("bundle.tar.gz"), "w:gz") as t:
    b = df.to_csv(index=False).encode(); ti = tarfile.TarInfo("sales.csv"); ti.size = len(b); t.addfile(ti, io.BytesIO(b))
open(P("sales.csv.bz2"), "wb").write(bz2.compress(df.to_csv(index=False).encode())); open(P("sales.csv.xz"), "wb").write(lzma.compress(df.to_csv(index=False).encode()))
import zstandard; open(P("sales.csv.zst"), "wb").write(zstandard.ZstdCompressor().compress(df.to_csv(index=False).encode()))
# text formats
open(P("catalog.xml"), "w").write("<catalog>" + "".join(f'<book id="b{i}"><title>Book {i}</title><price>{10+i}.5</price></book>' for i in range(6)) + "</catalog>")
open(P("tables.html"), "w").write("<html><body><h1>Report</h1><table><tr><th>a</th><th>b</th></tr><tr><td>1</td><td>x</td></tr><tr><td>2</td><td>y</td></tr></table></body></html>")
import yaml; open(P("people.yaml"), "w").write(yaml.safe_dump([{"name": "Ana", "age": 34}, {"name": "Ben", "age": 41}]))
open(P("config.toml"), "w").write('[[servers]]\nname = "alpha"\nport = 80\n[[servers]]\nname = "beta"\nport = 8080\n')
import msgpack; open(P("rows.msgpack"), "wb").write(msgpack.packb([{"a": 1, "b": "x"}, {"a": 2, "b": "y"}]))
open(P("cal.ics"), "w").write("BEGIN:VCALENDAR\nBEGIN:VEVENT\nSUMMARY:Lab meeting\nDTSTART:20261220T150000Z\nDTEND:20261220T160000Z\nLOCATION:Hackerman\nEND:VEVENT\nBEGIN:VEVENT\nSUMMARY:Exam\nDTSTART:20261222T090000Z\nEND:VEVENT\nEND:VCALENDAR\n")
open(P("feed.rss"), "w").write('<?xml version="1.0"?><rss><channel><title>t</title>' + "".join(f"<item><title>Post {i}</title><link>https://x.org/{i}</link><pubDate>Mon, 0{i} Dec 2026 10:00:00 GMT</pubDate></item>" for i in range(1, 4)) + "</channel></rss>")
open(P("bank.ofx"), "w").write("OFXHEADER:100\nDATA:OFXSGML\n<OFX><BANKMSGSRSV1><STMTTRNRS><STMTRS><BANKTRANLIST>" + "".join(f"<STMTTRN><TRNTYPE>DEBIT<DTPOSTED>2026120{i}<TRNAMT>-{i}0.00<NAME>Store {i}<MEMO>m{i}</STMTTRN>" for i in range(1, 4)) + "</BANKTRANLIST></STMTRS></STMTTRNRS></BANKMSGSRSV1></OFX>")
open(P("order.edi"), "w").write("ISA*00*          *00*          *ZZ*SENDER *ZZ*RECEIVER *261219*1200*U*00401*000000001*0*P*>~GS*PO*S*R*20261219*1200*1*X*004010~ST*850*0001~BEG*00*SA*PO123**20261219~PO1*1*10*EA*9.95**VP*ABC~PO1*2*5*EA*19.50**VP*XYZ~SE*5*0001~")
# columnar
import pyarrow as pa, pyarrow.orc as orc, pyarrow.feather as feather
t = pa.Table.from_pandas(df, preserve_index=False); orc.write_table(t, P("sales.orc")); feather.write_feather(t, P("sales.feather")); feather.write_feather(t, P("sales.arrow"), compression="uncompressed")
import fastavro
schema = {"type": "record", "name": "Sale", "fields": [{"name": "city", "type": "string"}, {"name": "year", "type": "int"}, {"name": "sales", "type": "double"}, {"name": "note", "type": ["null", "string"], "default": None}]}
recs = [{"city": r.city, "year": int(r.year), "sales": float(r.sales), "note": None if i % 2 else "ok"} for i, r in enumerate(df.itertuples())]
with open(P("sales.avro"), "wb") as f: fastavro.writer(f, schema, recs, codec="deflate")
with open(P("sales-null.avro"), "wb") as f: fastavro.writer(f, schema, recs, codec="null")
# R and SAS
import rdata
try:
    import subprocess
except Exception: pass
# HDF5 / netCDF / h5ad / loom
import h5py
with h5py.File(P("lab.h5"), "w") as h:
    h["measurements/temp"] = rng.normal(20, 2, 50); h["measurements/pressure"] = rng.normal(1000, 5, 50); h["grid"] = rng.normal(size=(10, 4))
df.to_hdf(P("pandas.h5"), key="sales", format="fixed") if False else None
import xarray as xr
ds = xr.Dataset({"tas": (("time", "lat", "lon"), rng.normal(15, 5, (4, 3, 2)))}, coords={"time": pd.date_range("2026-01-01", periods=4), "lat": [10.0, 20.0, 30.0], "lon": [70.0, 80.0]})
ds.attrs["title"] = "Test temperatures"; ds.to_netcdf(P("tas.nc"), engine="netcdf4"); ds.to_netcdf(P("tas3.nc"), engine="scipy")
import anndata as ad
a = ad.AnnData(X=rng.poisson(1, (30, 8)).astype(np.float32), obs=pd.DataFrame({"cell_type": pd.Categorical(rng.choice(["T", "B", "NK"], 30)), "n_genes": rng.integers(100, 900, 30)}, index=[f"c{i}" for i in range(30)]), var=pd.DataFrame(index=[f"G{i}" for i in range(8)]))
a.write_h5ad(P("cells.h5ad"))
# geo
import geopandas as gpd
from shapely.geometry import Point
g = gpd.GeoDataFrame({"name": ["A", "B", "C"], "pop": [10, 20, 30]}, geometry=[Point(-76.6, 39.3), Point(-77.0, 38.9), Point(-75.2, 39.9)], crs="EPSG:4326")
g.to_file(P("places.gpkg"), driver="GPKG"); g.to_file(P("places.geojson"), driver="GeoJSON"); g.to_file(P("places.fgb"), driver="FlatGeobuf")
os.makedirs(P("shp"), exist_ok=True); g.to_file(P("shp/places.shp"))
with zipfile.ZipFile(P("places_shp.zip"), "w") as z:
    for f in os.listdir(P("shp")): z.write(P("shp/" + f), f)
shutil.copy(P("shp/places.shp"), P("places.shp"))
open(P("track.gpx"), "w").write('<?xml version="1.0"?><gpx version="1.1" creator="t" xmlns="http://www.topografix.com/GPX/1/1"><trk><name>Run</name><trkseg>' + "".join(f'<trkpt lat="39.3{i}" lon="-76.6{i}"><ele>{10+i}</ele><time>2026-12-19T10:0{i}:00Z</time></trkpt>' for i in range(5)) + "</trkseg></trk></gpx>")
open(P("places.kml"), "w").write('<?xml version="1.0"?><kml xmlns="http://www.opengis.net/kml/2.2"><Document>' + "".join(f"<Placemark><name>P{i}</name><Point><coordinates>-76.{i},39.{i},0</coordinates></Point></Placemark>" for i in range(3)) + "</Document></kml>")
with zipfile.ZipFile(P("places.kmz"), "w") as z: z.write(P("places.kml"), "doc.kml")
import rasterio
from rasterio.transform import from_origin
arr = (rng.normal(100, 10, (20, 30))).astype("float32")
with rasterio.open(P("dem.tif"), "w", driver="GTiff", height=20, width=30, count=1, dtype="float32", crs="EPSG:4326", transform=from_origin(-77, 40, 0.01, 0.01)) as r: r.write(arr, 1)
open(P("grid.asc"), "w").write("ncols 3\nnrows 2\nxllcorner 0\nyllcorner 0\ncellsize 1\nNODATA_value -9999\n1 2 3\n4 5 -9999\n")
# bio
open(P("seqs.fasta"), "w").write(">seq1 first\nATGCGCGTAA\nGGC\n>seq2 second\nTTTTAAAACCC\n")
open(P("reads.fastq"), "w").write("@r1\nACGT\n+\nIIII\n@r2\nGGCC\n+\n!!II\n")
open(P("calls.vcf"), "w").write("##fileformat=VCFv4.2\n##INFO=<ID=DP,Number=1,Type=Integer,Description=\"Depth\">\n##FORMAT=<ID=GT,Number=1,Type=String,Description=\"Genotype\">\n##contig=<ID=chr1>\n#CHROM\tPOS\tID\tREF\tALT\tQUAL\tFILTER\tINFO\tFORMAT\tS1\tS2\nchr1\t100\trs1\tA\tG\t50\tPASS\tDP=20\tGT\t0/1\t1/1\nchr1\t200\t.\tC\tT\t30\tq10\tDP=8\tGT\t0/0\t0/1\n")
open(P("regions.bed"), "w").write("chr1\t10\t100\tgeneA\t0\t+\nchr2\t50\t500\tgeneB\t0\t-\n")
open(P("genes.gtf"), "w").write('chr1\tsrc\tgene\t11\t100\t.\t+\t.\tgene_id "g1"; gene_name "ALPHA";\nchr1\tsrc\texon\t11\t50\t.\t+\t.\tgene_id "g1"; exon_number "1";\n')
open(P("mini.pdb"), "w").write("ATOM      1  N   ALA A   1      11.104   6.134  -6.504  1.00  0.00           N\nATOM      2  CA  ALA A   1      11.639   6.071  -5.147  1.00  0.00           C\nHETATM    3  O   HOH A 101      10.000   5.000  -4.000  1.00  0.00           O\nEND\n")
from astropy.io import fits
from astropy.table import Table
Table({"star": ["a", "b"], "mag": [1.5, 2.5]}).write(P("stars.fits"), overwrite=True)
# models
from safetensors.numpy import save_file; save_file({"w": np.zeros((4, 3), np.float32), "b": np.zeros(3, np.float32)}, P("weights.safetensors"))
import onnx
from onnx import helper, TensorProto, numpy_helper
W = numpy_helper.from_array(np.ones((3, 2), np.float32), "W")
node = helper.make_node("MatMul", ["x", "W"], ["y"], name="mm"); node2 = helper.make_node("Relu", ["y"], ["z"], name="act")
graph = helper.make_graph([node, node2], "tiny", [helper.make_tensor_value_info("x", TensorProto.FLOAT, [1, 3])], [helper.make_tensor_value_info("z", TensorProto.FLOAT, [1, 2])], [W])
onnx.save(helper.make_model(graph), P("tiny.onnx"))
with zipfile.ZipFile(P("net.keras"), "w") as z: z.writestr("config.json", json.dumps({"class_name": "Sequential", "config": {"name": "seq", "layers": [{"class_name": "InputLayer", "config": {"name": "in", "batch_shape": [None, 4]}}, {"class_name": "Dense", "config": {"name": "d1", "units": 8, "activation": "relu"}}, {"class_name": "Dense", "config": {"name": "out", "units": 1, "activation": "linear"}}]}})); z.writestr("metadata.json", json.dumps({"keras_version": "3.5.0"}))
open(P("model.pmml"), "w").write('<PMML version="4.4" xmlns="http://www.dmg.org/PMML-4_4"><DataDictionary numberOfFields="2"><DataField name="x" optype="continuous" dataType="double"/><DataField name="y" optype="continuous" dataType="double"/></DataDictionary><RegressionModel functionName="regression"><RegressionTable intercept="1.5"><NumericPredictor name="x" coefficient="2.0"/></RegressionTable></RegressionModel></PMML>')
# misc binary
import struct
def pcap(path):
    with open(path, "wb") as f:
        f.write(struct.pack("<IHHiIII", 0xa1b2c3d4, 2, 4, 0, 0, 65535, 1))
        for i in range(3):
            eth = b"\x00" * 12 + b"\x08\x00"; ip = bytes([0x45, 0, 0, 40, 0, 0, 0, 0, 64, 6 if i % 2 == 0 else 17, 0, 0, 10, 0, 0, 1, 10, 0, 0, 2]); body = b"\x00" * 20
            pkt = eth + ip + body; f.write(struct.pack("<IIII", 1766140000 + i, 0, len(pkt), len(pkt))); f.write(pkt)
pcap(P("cap.pcap"))
df.to_stata(P("x.dta"))
print("fixtures:", len(os.listdir(D)))

# ---- added with the second round of formats: SAS XPORT v8, BSON, CBOR, DICOM, an R data frame
import struct as _st
try:
    import pyreadstat
    _df8 = pd.DataFrame({"city": ["Baltimore", "Mumbai", "Pune"], "population": [585708.0, 12442373.0, 3124458.0], "rate": [1.5, 2.25, None]})
    pyreadstat.write_xport(_df8, P("cities8.xpt"), file_format_version=8, table_name="CITIES")
except ImportError:
    pass
def _bdoc(d):
    body = b""
    for k, v in d.items():
        kb = k.encode() + b"\x00"
        if isinstance(v, float): body += b"\x01" + kb + _st.pack("<d", v)
        elif isinstance(v, int): body += b"\x10" + kb + _st.pack("<i", v)
        elif isinstance(v, str): e = v.encode() + b"\x00"; body += b"\x02" + kb + _st.pack("<i", len(e)) + e
        elif isinstance(v, dict): body += b"\x03" + kb + _bdoc(v)
    return _st.pack("<i", len(body) + 5) + body + b"\x00"
open(P("people.bson"), "wb").write(b"".join(_bdoc({"name": n, "age": a, "score": s, "address": {"city": c}}) for n, a, s, c in [("Ana", 31, 88.5, "Baltimore"), ("Ben", 27, 91.0, "Austin"), ("Cy", 45, 79.25, "Denver")]))
try:
    import cbor2
    open(P("readings.cbor"), "wb").write(cbor2.dumps([{"sensor": "a", "value": 1.5, "ok": True}, {"sensor": "b", "value": 2.25, "ok": False}, {"sensor": "c", "value": -3.0, "ok": True}]))
except ImportError:
    pass
try:
    import pydicom
    from pydicom.dataset import FileDataset, FileMetaDataset
    from pydicom.uid import ExplicitVRLittleEndian, generate_uid
    meta = FileMetaDataset(); meta.MediaStorageSOPClassUID = "1.2.840.10008.5.1.4.1.1.2"; meta.MediaStorageSOPInstanceUID = generate_uid(); meta.TransferSyntaxUID = ExplicitVRLittleEndian
    ds = FileDataset(P("scan.dcm"), {}, file_meta=meta, preamble=b"\0" * 128)
    ds.PatientName = "Test^Phantom"; ds.Modality = "CT"; ds.Rows = 16; ds.Columns = 16; ds.BitsAllocated = 16; ds.BitsStored = 16; ds.HighBit = 15
    ds.PixelRepresentation = 0; ds.SamplesPerPixel = 1; ds.PhotometricInterpretation = "MONOCHROME2"
    ds.PixelData = (np.arange(256, dtype="<u2") * 3).tobytes()
    ds.save_as(P("scan.dcm"), enforce_file_format=True)
except ImportError:
    pass
try:
    import rdata
    with pd.option_context("future.infer_string", False):
        _rdf = pd.DataFrame({"city": pd.array(["Baltimore", "Mumbai", "Pune"], dtype=object), "pop": [585708.0, 12442373.0, 3124458.0], "big": [False, True, True]})
        rdata.write_rds(P("cities.rds"), _rdf)
except Exception as e:
    print("R data frame fixture not written:", e)
print("fixtures:", len(os.listdir(D)))
# a 7-Zip archive holding a CSV, and a LAZ point cloud
try:
    import py7zr
    with py7zr.SevenZipFile(P("bundle.7z"), "w") as z:
        z.writestr(df.to_csv(index=False), "data/sales.csv"); z.writestr("notes", "readme.txt")
except ImportError:
    pass
try:
    import laspy
    h = laspy.LasHeader(point_format=3, version="1.2"); h.scales = [0.01, 0.01, 0.01]; h.offsets = [0, 0, 0]
    las = laspy.LasData(h); n = 200
    las.x = np.linspace(0, 10, n); las.y = np.linspace(5, 15, n); las.z = np.sin(np.linspace(0, 6, n)) * 3; las.intensity = np.arange(n).astype("u2"); las.classification = (np.arange(n) % 3).astype("u1")
    las.write(P("cloud.laz"))
except ImportError:
    pass
# access.mdb and access.accdb are test files of the mdb-reader project (MIT): test/data/V1997/test.mdb and test/data/V2010/test.accdb
