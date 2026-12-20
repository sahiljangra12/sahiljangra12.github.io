"""The routing benchmark: 120 questions, each with the route it must take, in the studio as published (no hosted Data AI
service set; the cloud model is a stand-in that answers "CLOUD-ANSWER" so its use can be seen).

Routes:
  local  answered on the device with no model at all (greetings, sums, units, known concepts, time and weather from
         Open-Meteo, and every question a table's own numbers answer). Where a number is expected, it is checked.
  cloud  needs a language model (open knowledge, writing, explanations the studio has no fixed answer for): the cloud
         stand-in must be asked, and its answer shown.
  data   with a table open: answered from the table (a number, a chart or a table) without the cloud, and the figure
         checked against pandas where one is given.
  not-data  with a table open, a general question must not be turned into a column lookup.
Run by run.sh (8766)."""
import os, sys, json, tempfile, re
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from playwright.sync_api import sync_playwright
from lib import BASE, make, check, res

CLOUD = "CLOUD-ANSWER"
GENERAL = [  # (question, route, expected text or None)
    ("hi", "local", "Hi"), ("hello", "local", "Hi"), ("good morning", "local", "Hi"), ("thanks", "local", "welcome"), ("thank you so much", "local", "welcome"),
    ("how are you", "local", "ready"), ("who are you", "local", "Data AI Studio"), ("what can you do", "local", "Data AI Studio"), ("tell me a joke", "local", "spreadsheet"),
    ("2+2", "local", "4"), ("what is 15% of 240", "local", "36"), ("17% of 2,340", "local", "397.8"), ("12 * 7", "local", "84"), ("(3+5)*2^3", "local", "64"),
    ("square root of 144", "local", "12"), ("average of 3, 5, 10", "local", "6"), ("median of 4 9 1 7", "local", "5.5"), ("sum of 1, 2, 3, 4", "local", "10"),
    ("30 is what percent of 120", "local", "25%"), ("convert 10 km to miles", "local", "6.21"), ("100 f to c", "local", "37.7"), ("5 kg in lb", "local", "11.02"),
    ("2 hours to minutes", "local", "120"), ("1000 meters to km", "local", "1 km"),
    ("What is Bayes' theorem?", "local", "P(A | B)"), ("Explain regression in two sentences.", "local", "Regression estimates"), ("what is a p-value", "local", "probability"),
    ("what is standard deviation", "local", "spread"), ("define median", "local", "middle value"), ("what is correlation", "local", "vary together"),
    ("what is machine learning", "local", "examples"), ("what is overfitting", "local", "quirks"), ("explain outliers", "local", "far from"), ("what is a csv file", "local", "comma"),
    ("why is the sky blue", "local", "scatter"), ("what is photosynthesis", "local", "light energy"), ("capital of france", "local", "Paris"), ("what is the capital of india", "local", "New Delhi"),
    ("largest planet", "local", "Jupiter"), ("largest ocean on earth", "local", "Pacific"),
    ("What time is it in Baltimore?", "local", "America/New_York"), ("time in Pune, India", "local", "Asia/Kolkata"), ("whats the time in tokyo", "local", "Asia/Tokyo"),
    ("weather in Baltimore", "local", "Open-Meteo"), ("What is the weather in Baltimore tomorrow?", "local", "Tomorrow:"), ("is it going to rain in baltimore today", "local", "Open-Meteo"),
    ("forecast for baltimore", "local", "Open-Meteo"), ("what's the temperature in pune", "local", "°C ("),
    ("Who wrote Hamlet?", "cloud", None), ("Summarize the causes of World War I", "cloud", None), ("Write a haiku about rain", "cloud", None),
    ("How do vaccines work?", "cloud", None), ("What is the difference between TCP and UDP?", "cloud", None), ("Give me three tips for a job interview", "cloud", None),
    ("Translate 'good night' into Spanish", "cloud", None), ("What are the main ideas of Keynesian economics?", "cloud", None),
    ("How should I structure a literature review?", "cloud", None), ("Explain the central limit theorem with an intuition", "cloud", None),
    ("What causes inflation?", "cloud", None), ("Draft a polite email asking for a deadline extension", "cloud", None), ("What is difference-in-differences?", "cloud", None),
    ("Compare random forests and gradient boosting", "cloud", None), ("When should I use a mixed-effects model?", "cloud", None),
    ("what is the date today", "local", "2026"), ("what time is it", "local", ":"), ("bye", "cloud", None),
]
rng = np.random.default_rng(5); n = 240
df = pd.DataFrame({"date": pd.date_range("2024-01-01", periods=n, freq="D").strftime("%Y-%m-%d"), "region": rng.choice(["North", "South", "East", "West"], n),
                   "channel": rng.choice(["web", "store"], n), "units": rng.integers(1, 20, n), "price": np.round(rng.normal(30, 6, n), 2)})
df["revenue"] = np.round(df.units * df.price, 2)
s = lambda v: f"{v:,.0f}"
TABLE = [
    ("how many rows are there", "data", f"{n}"), ("how many columns", "data", "6"), ("total revenue", "data", s(df.revenue.sum())), ("sum of units", "data", f"{df.units.sum():,}"),
    ("average price", "data", f"{df.price.mean():.2f}"), ("mean units", "data", f"{df.units.mean():.3f}"), ("highest revenue", "data", f"{df.revenue.max():.2f}"),
    ("lowest price", "data", f"{df.price.min():.2f}"), ("total revenue by region", "data", s(df.groupby("region").revenue.sum().max())),
    ("average price by channel", "data", f"{df.groupby('channel').price.mean().max():.3f}"), ("units by region", "data", f"{df.groupby('region').units.sum().max():,}"),
    ("revenue by month", "data", None), ("How has revenue changed over date?", "data", None), ("monthly revenue trend", "data", None),
    ("top 5 rows by revenue", "data", f"{df.revenue.nlargest(5).iloc[-1]:.2f}"), ("show the 3 cheapest rows", "data", f"{df.price.nsmallest(3).iloc[-1]:.2f}"), ("how many rows have region North", "data", f"{(df.region == 'North').sum()}"),
    ("count of rows by channel", "data", f"{df.channel.value_counts().max()}"), ("correlation between units and revenue", "data", f"{df.units.corr(df.revenue):.3f}"),
    ("units against revenue", "data", None), ("distribution of price", "data", None), ("describe the table", "data", None), ("summary of the data", "data", None),
    ("are there missing values", "data", None), ("which region has the most revenue", "data", df.groupby("region").revenue.sum().idxmax()),
    ("median revenue", "data", None), ("total revenue by region and channel", "data", None), ("sql: SELECT region, COUNT(*) AS n FROM data GROUP BY region ORDER BY n DESC", "data", f"{df.region.value_counts().max()}"),
    ("SELECT SUM(units) FROM data", "data", f"{df.units.sum()}"), ("average revenue per region", "data", None),
    ("what is a p-value", "not-data", "probability"), ("explain regression in two sentences", "not-data", "Regression estimates"), ("hi", "not-data", "Hi"),
    ("what is 15% of 240", "not-data", "36"), ("what is standard deviation", "not-data", "spread"),
    ("total units by channel", "data", f"{df.groupby('channel').units.sum().max():,}"), ("maximum units", "data", f"{df.units.max()}"),
    ("how many rows have channel web", "data", f"{(df.channel == 'web').sum()}"), ("what is the capital of india", "not-data", "New Delhi"),
]
assert len(GENERAL) + len(TABLE) >= 100, len(GENERAL) + len(TABLE)

def geo(route):
    nm = route.request.url.split("name=")[1].split("&")[0].lower()
    P = {"baltimore": {"name": "Baltimore", "admin1": "Maryland", "country": "United States", "country_code": "US", "latitude": 39.29, "longitude": -76.61, "timezone": "America/New_York"},
         "pune": {"name": "Pune", "admin1": "Maharashtra", "country": "India", "country_code": "IN", "latitude": 18.52, "longitude": 73.86, "timezone": "Asia/Kolkata"},
         "tokyo": {"name": "Tokyo", "admin1": "Tokyo", "country": "Japan", "country_code": "JP", "latitude": 35.68, "longitude": 139.69, "timezone": "Asia/Tokyo"}}
    route.fulfill(status=200, content_type="application/json", headers={"access-control-allow-origin": "*"}, body=json.dumps({"results": [P[nm]] if nm in P else []}))
asked = []
def cloud(route):
    r = route.request
    if r.method == "POST":
        asked.append(r.post_data or "")
        body = {"ok": True, "text": CLOUD}
    else: body = {"ok": True, "ai": True, "site_search": True, "model": "claude-stand-in", "left": {"day": 0.9, "month": 0.9}}
    route.fulfill(status=200, content_type="application/json", headers={"access-control-allow-origin": "*"}, body=json.dumps(body))
def ask(p, q):
    k = p.locator("#fc-thread .msg.ai").count(); before = len(asked)
    p.fill("#fc-q", q); p.click("#fc-go")
    p.wait_for_function("k => document.querySelectorAll('#fc-thread .msg.ai').length > k && !document.querySelector('#fc-thread .thinking') && document.querySelector('#fc-go').dataset.state === 'send'", arg=k, timeout=90000)
    m = p.locator("#fc-thread .msg.ai").last
    return m.inner_text(), len(asked) > before, m.locator("figure.viz, figure.tcard, .fig, .data-preview").count() > 0
def found(text, want):                               # a number shown rounded or with separators still counts; a word must appear
    if want is None: return True
    try: w = float(str(want).replace(",", ""))
    except ValueError: return str(want).lower() in text.lower()
    got = [float(x) for x in re.findall(r"-?\d+(?:\.\d+)?", text.replace(",", ""))]
    return any(abs(g - w) <= max(0.005 * abs(w), 0.051) for g in got)
tally = {}
def score(cat, ok): t = tally.setdefault(cat, [0, 0]); t[0] += ok; t[1] += 1
def main():
    with sync_playwright() as pw:
        b = pw.chromium.launch(); c, p, errs = make(b, public=True)
        c.route("https://geocoding-api.open-meteo.com/**", geo); c.route("https://open-data-ai.netlify.app/**", cloud)
        p.goto(BASE); p.wait_for_load_state("networkidle")
        for q, route, want in GENERAL:
            text, used_cloud, _ = ask(p, q)
            if route == "local": ok = not used_cloud and CLOUD not in text and (want is None or want.lower() in text.lower())
            else: ok = used_cloud and CLOUD in text
            score(route, ok); check(f"[{route}] {q}", ok, text.replace("\n", " ")[:160] + (" (cloud asked)" if used_cloud else ""))
        tmp = tempfile.mkdtemp(); F = os.path.join(tmp, "sales.csv"); df.to_csv(F, index=False)
        p.set_input_files("#file", F); p.wait_for_function("() => document.querySelector('#fc-file').textContent === 'sales.csv' && document.querySelector('#fc-thread .ov')", timeout=30000)
        for q, route, want in TABLE:
            text, used_cloud, visual = ask(p, q)
            if route == "data": ok = not used_cloud and CLOUD not in text and not re.search(r"needs an AI model|can.t work this one out|couldn.t", text) and found(text, want)
            else: ok = not used_cloud and want.lower() in text.lower() and not visual
            score(route, ok); check(f"[{route}] {q}", ok, text.replace("\n", " ")[:160] + (" (cloud asked)" if used_cloud else ""))
        check("no errors on the page", not errs, errs[:3])
        b.close()
    print("by route: " + ", ".join(f"{k} {v[0]}/{v[1]}" for k, v in tally.items()))
    print(f"{sum(res)}/{len(res)} checks passed"); sys.exit(0 if all(res) else 1)

if __name__ == "__main__":
    main()
