"""Script files are run, not only read: a .py or .ipynb opened while a table is open runs on that table in the code
console; matplotlib figures come back as pictures; pd.read_csv of a file that is not there uses the open table and says
so; with no table open the script is read for the chat."""
import os, json, tempfile
from playwright.sync_api import sync_playwright
from lib import BASE, make, check, res

CSV = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "docs", "data-ai-studio", "data", "sample-shop-sales.csv")
tmp = tempfile.mkdtemp(); PY = os.path.join(tmp, "analysis.py"); NB = os.path.join(tmp, "book.ipynb")
open(PY, "w").write('import pandas as pd\nimport matplotlib.pyplot as plt\n\ndf = pd.read_csv("sales.csv")\nprint(df.shape)\nby = df.groupby("region")["revenue"].sum().sort_values(ascending=False)\nprint(by)\nby.plot(kind="bar", title="Revenue by region")\nplt.tight_layout()\nplt.show()\n')
json.dump({"cells": [{"cell_type": "markdown", "source": ["# Notes"]}, {"cell_type": "code", "source": ["%matplotlib inline\n", "import pandas as pd\n", "df = pd.read_csv('data/shop.csv')\n"]}, {"cell_type": "code", "source": ["df.groupby('channel')['units'].sum()"]}], "metadata": {}, "nbformat": 4, "nbformat_minor": 5}, open(NB, "w"))
QUIET = "() => document.querySelector('#cd-run') && !document.querySelector('#cd-run').disabled && /Done in/.test(document.querySelector('#cd-note').textContent)"

with sync_playwright() as pw:
    b = pw.chromium.launch(); c, p, errs = make(b, public=True)
    sent = []; p.add_init_script("try{localStorage.setItem('studio-cloud-auto','off')}catch(e){}"); p.on("request", lambda r: sent.append(r.url) if not r.url.startswith(BASE.split("/data")[0]) and not r.url.startswith(("data:", "blob:")) else None)
    p.goto(BASE); p.set_input_files("#file", PY); p.wait_for_function("() => FileChat.S.kind === 'document'", timeout=20000)
    check("with no table open, a script is read for the chat", "analysis.py" in p.inner_text("#fc-thread"))
    p.goto(BASE); p.set_input_files("#file", CSV); p.wait_for_function("() => typeof T !== 'undefined' && T && T.cols && T.cols.length", timeout=30000)
    p.set_input_files("#file", PY); p.wait_for_function("() => /has not run/.test(document.querySelector('#cd-note').textContent)", timeout=60000); p.click("#cd-run"); p.wait_for_function(QUIET, timeout=110000)
    out = p.inner_text("#cd-log")
    check("with a table open, the script runs on it in the Python console", p.evaluate("Code.mode()") == "python" and "(3092, 10)" in out and "East" in out and p.locator("#pane-code").is_visible() and p.evaluate("FileChat.S.kind") == "table", out[-300:])
    check("a file the script names but is not there is replaced by the open table, and it says so", "sales.csv is not inside the studio's Python" in out)
    img = p.locator("#cd-log .cd-fig img")
    check("the matplotlib figure comes back as a picture that can be saved", img.count() == 1 and img.get_attribute("alt") == "Revenue by region" and img.evaluate("i => i.naturalWidth") > 300 and p.locator("#cd-log .cd-fig a[download]").count() == 1)
    p.set_input_files("#file", NB); p.wait_for_function("() => /has not run/.test(document.querySelector('#cd-note').textContent)", timeout=60000); p.click("#cd-run"); p.wait_for_function("() => /book.ipynb|Done in/.test(document.querySelector('#cd-note').textContent) && !document.querySelector('#cd-run').disabled && document.querySelector('#cd-box').value.includes('channel')", timeout=60000); p.wait_for_function(QUIET, timeout=60000)
    out = p.inner_text("#cd-log"); box = p.input_value("#cd-box")
    check("a notebook's code cells run too, without its magics or its text cells", "%matplotlib" not in box and "# Notes" not in box and "Online" in out and "Store" in out, out[-200:])
    # ---- "# %%" cells, seaborn, the usual imports, the main block; then the session as a notebook
    P2 = os.path.join(tmp, "model.py"); open(P2, "w").write('import os, sys\nimport warnings\nwarnings.filterwarnings("ignore")\nimport pandas as pd\nimport seaborn as sns\nimport matplotlib.pyplot as plt\nfrom sklearn.linear_model import LinearRegression\n\ndf = pd.read_csv(os.path.join("data", "sales.csv"))\n# %%\nsns.barplot(data=df, x="region", y="revenue")\nplt.savefig("fig.png")\n# %%\nX = df[["units", "unit_price"]]; y = df["revenue"]\nm = LinearRegression().fit(X, y)\nprint("R2", round(m.score(X, y), 3))\nif __name__ == "__main__":\n    print("main ran", len(sys.argv))\n')
    p.click("#cd-clear"); p.set_input_files("#file", P2); p.wait_for_function("() => /has not run/.test(document.querySelector('#cd-note').textContent)", timeout=60000); p.click("#cd-run"); p.wait_for_function("() => /main ran/.test(document.querySelector('#cd-log').textContent) && !document.querySelector('#cd-run').disabled", timeout=110000)
    out = p.inner_text("#cd-log")
    check("a script with os, sys, warnings, seaborn, scikit-learn and a main block runs to the end", "R2 0.873" in out and "main ran 1" in out and p.locator("#cd-log .cd-fig img").count() == 1, out[-300:])
    check("'# %%' splits it into cells, each with its own output", p.locator("#cd-log .cd-entry").count() == 3)
    nb = p.evaluate("Code.notebook()")
    code = [c for c in nb["cells"] if c["cell_type"] == "code"]
    kinds = [[o["output_type"] for o in c["outputs"]] for c in code]
    check("the session saves as a Jupyter notebook: three cells, their text and the figure, a Python kernel", nb["nbformat"] == 4 and nb["metadata"]["kernelspec"]["name"] == "python3" and len(code) == 3 and kinds[1] == ["display_data"] and len(code[1]["outputs"][0]["data"]["image/png"]) > 2000 and "R2 0.873" in "".join(code[2]["outputs"][0]["text"]) and code[0]["source"][0].startswith("import os, sys"), kinds)
    with p.expect_download() as d: p.click("#cd-savenb")
    saved = json.load(open(d.value.path()))
    check("Save notebook downloads it, named after the table", d.value.suggested_filename == "sample-shop-sales-python.ipynb" and len(saved["cells"]) == 4 and saved["cells"][0]["cell_type"] == "markdown")
    with p.expect_download() as d: p.click("#cd-savescript")
    check("Save script gives back the edited script under its own name", d.value.suggested_filename == "model.py" and "# %%" in open(d.value.path()).read())
    # ---- files a script writes are handed over
    P3 = os.path.join(tmp, "export.py"); open(P3, "w").write('import pandas as pd\ntop = df.groupby("region")["revenue"].sum().reset_index()\ntop.to_csv("by_region.csv", index=False)\nprint("saved")\n')
    p.click("#cd-clear"); p.set_input_files("#file", P3); p.wait_for_function("() => /has not run/.test(document.querySelector('#cd-note').textContent)", timeout=60000); p.click("#cd-run"); p.wait_for_function("() => /saved/.test(document.querySelector('#cd-log').textContent) && !document.querySelector('#cd-run').disabled", timeout=60000)
    p.wait_for_selector("#cd-log .cd-file a")
    with p.expect_download() as d: p.click("#cd-log .cd-file a")
    got = open(d.value.path()).read()
    check("a file the script writes (to_csv) can be saved from the output", d.value.suggested_filename == "by_region.csv" and got.startswith("region,revenue") and "East,23066.5" in got, got[:80])
    # ---- a Stata do-file as people write them
    DO = os.path.join(tmp, "analysis.do"); open(DO, "w").write('* Sales\nclear all\nset more off\ncd "C:/Users/me"\nlog using "r.log", replace\nuse "sales.dta", clear\nlocal cut = 20\ngen big = revenue > `cut\'\nquietly summarize revenue\ndisplay "Mean: " r(mean)\nforeach v of varlist revenue units {\n    summarize `v\'\n}\nforvalues i = 1/2 {\n    display "pass `i\'"\n}\nif r(N) > 10 {\n    display "many rows"\n}\nelse {\n    display "few rows"\n}\ncapture drop nothere\nregress revenue units i.region, robust\nexport delimited using "out.csv", replace\nlog close\n')
    p.click("#cd-clear"); p.set_input_files("#file", DO); p.wait_for_function("() => /has not run/.test(document.querySelector('#cd-note').textContent)", timeout=60000); p.click("#cd-run"); p.wait_for_function("() => /log close/.test(document.querySelector('#cd-log').textContent) && !document.querySelector('#cd-run').disabled", timeout=110000)
    out = p.inner_text("#cd-log")
    check("a do-file runs to the end: use, log and cd are explained, not errors", p.evaluate("Code.mode()") == "stata" and "r(199)" not in out and "the open table is used as the data" in out and "Linear regression" in out and "7.301049" in out, out[:300])
    check("local macros, r() results, foreach, forvalues and if/else work", "gen big = revenue > 20" in out and "Mean: 24.21691" in out and "summarize units" in out and "pass 2" in out and "many rows" in out and "few rows" not in out)
    check("the do-file's change reaches the table", "big" in p.evaluate("T.cols.map(c => c.name)"))
    nb = p.evaluate("Code.notebook('stata')")
    check("it saves as a Stata notebook too", nb["metadata"]["kernelspec"]["language"] == "stata" and any("Linear regression" in "".join(o.get("text", [])) for c in nb["cells"] if c["cell_type"] == "code" for o in c["outputs"]))
    # ---- R
    RS = os.path.join(tmp, "base.R"); open(RS, "w").write('sales <- read.csv("sales.csv")\n# %%\nagg <- aggregate(revenue ~ region, data = sales, FUN = sum)\nprint(agg)\n# %%\nbarplot(agg$revenue, names.arg = agg$region)\nround(coef(lm(revenue ~ units + region, data = sales)), 3)\n')
    p.click("#cd-clear"); p.set_input_files("#file", RS); p.wait_for_function("() => /has not run/.test(document.querySelector('#cd-note').textContent)", timeout=60000); p.click("#cd-run"); p.wait_for_function("() => /regionWest/.test(document.querySelector('#cd-log').textContent) && !document.querySelector('#cd-run').disabled", timeout=110000)
    out = p.inner_text("#cd-log")
    check("an R script runs in cells on the open table, with its plot", p.evaluate("Code.mode()") == "r" and "is not inside the studio's R" in out and "23066.51" in out and "7.301" in out and p.locator("#cd-log canvas").count() == 1, out[-300:])
    nb = p.evaluate("Code.notebook('r')"); code = [c for c in nb["cells"] if c["cell_type"] == "code"]
    check("and saves as an R notebook with the plot inside", nb["metadata"]["kernelspec"]["name"] == "ir" and len(code) == 3 and any(o["output_type"] == "display_data" and "image/png" in o["data"] for o in code[2]["outputs"]))
    sent[:] = [u for u in sent if "repo.r-wasm.org" not in u]
    check("nothing was sent off the device", not sent, str(sent[:3]))
    check("no page errors", not errs, str(errs[:3]))
    b.close()
import sys; print(f"{sum(res)}/{len(res)} passed"); sys.exit(0 if all(res) else 1)
