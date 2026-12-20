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
    sent = []; p.on("request", lambda r: sent.append(r.url) if not r.url.startswith(BASE.split("/data")[0]) and not r.url.startswith(("data:", "blob:")) else None)
    p.goto(BASE); p.set_input_files("#file", PY); p.wait_for_function("() => FileChat.S.kind === 'document'", timeout=20000)
    check("with no table open, a script is read for the chat", "analysis.py" in p.inner_text("#fc-thread"))
    p.goto(BASE); p.set_input_files("#file", CSV); p.wait_for_function("() => typeof T !== 'undefined' && T && T.cols && T.cols.length", timeout=30000)
    p.set_input_files("#file", PY); p.wait_for_function(QUIET, timeout=110000)
    out = p.inner_text("#cd-log")
    check("with a table open, the script runs on it in the Python console", p.evaluate("Code.mode()") == "python" and "(3092, 10)" in out and "East" in out and p.locator("#pane-code").is_visible() and p.evaluate("FileChat.S.kind") == "table", out[-300:])
    check("a file the script names but is not there is replaced by the open table, and it says so", "sales.csv is not inside the studio's Python" in out)
    img = p.locator("#cd-log .cd-fig img")
    check("the matplotlib figure comes back as a picture that can be saved", img.count() == 1 and img.get_attribute("alt") == "Revenue by region" and img.evaluate("i => i.naturalWidth") > 300 and p.locator("#cd-log .cd-fig a[download]").count() == 1)
    p.set_input_files("#file", NB); p.wait_for_function("() => /book.ipynb|Done in/.test(document.querySelector('#cd-note').textContent) && !document.querySelector('#cd-run').disabled && document.querySelector('#cd-box').value.includes('channel')", timeout=60000); p.wait_for_function(QUIET, timeout=60000)
    out = p.inner_text("#cd-log"); box = p.input_value("#cd-box")
    check("a notebook's code cells run too, without its magics or its text cells", "%matplotlib" not in box and "# Notes" not in box and "Online" in out and "Store" in out, out[-200:])
    check("nothing was sent off the device", not sent, str(sent[:3]))
    check("no page errors", not errs, str(errs[:3]))
    b.close()
import sys; print(f"{sum(res)}/{len(res)} passed"); sys.exit(0 if all(res) else 1)
