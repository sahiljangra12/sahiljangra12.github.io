"""margins, survival (stset, sts, stcox), mixed and svy in stata.py, checked in CPython against independent libraries:
statsmodels' own marginal effects, lifelines (Kaplan-Meier, log-rank, Cox), statsmodels MixedLM and samplics (Taylor
linearization for survey means). Run: python3 tools/data-ai-studio/check_stata_models.py"""
import os, re, sys, json, warnings
import numpy as np, pandas as pd
warnings.filterwarnings("ignore")
HERE = os.path.dirname(os.path.abspath(__file__))
SRC = open(os.path.join(HERE, "../../docs/data-ai-studio/assets/stata.py")).read()
G = {"NS": {}, "STATE": {}, "_finger": lambda d: (d.shape, int(pd.util.hash_pandas_object(d, index=False).sum())), "_tidy": lambda d: d}
exec(compile(SRC, "stata.py", "exec"), G)
res = []
def check(name, ok, detail=""):
    res.append(bool(ok)); print(("ok   " if ok else "FAIL ") + name + ((" | " + str(detail)[:300]) if detail else ""))
def run(df, text):
    G["NS"]["df"] = df.copy(); out = json.loads(G["stata_run"](text)); return out
def nums(line): return [float(x) for x in re.findall(r"-?\d*\.\d+(?:e[-+]\d+)?|-?\d+(?:e[-+]\d+)?", line.replace(",", ""))]
def row(out, name):                                   # the last table line for this name (margins come after the model)
    hit = None
    for l in out["out"].splitlines():
        if re.match(rf"^\s*{re.escape(name)}\s*\|", l): hit = nums(l.split("|", 1)[1])
    return hit
close = lambda a, b, tol=1e-3: a is not None and abs(a - b) <= tol * max(1, abs(b))

rng = np.random.default_rng(11); n = 800
x = rng.normal(0, 1, n); z = rng.normal(2, 1, n); g = rng.integers(0, 3, n)
p = 1 / (1 + np.exp(-(-0.4 + 0.8 * x - 0.3 * z + 0.5 * (g == 2))))
d = pd.DataFrame({"y": (rng.random(n) < p).astype(int), "x": x, "z": z, "g": g, "inc": 2 + 1.5 * x + 0.7 * z + 0.4 * x * z + rng.normal(0, 1, n)})
import statsmodels.api as sm
# --- margins after logit: average marginal effects against statsmodels
o = run(d, "logit y x z\nmargins, dydx(x z)")
ref = sm.Logit(d.y, sm.add_constant(d[["x", "z"]])).fit(disp=0).get_margeff(at="overall", method="dydx")
for i, v in enumerate(["x", "z"]):
    r = row(o, v); check(f"margins dydx after logit: {v} effect and delta-method SE match statsmodels", r and close(r[0], ref.margeff[i], 2e-4) and close(r[1], ref.margeff_se[i], 2e-3), (r, ref.margeff[i], ref.margeff_se[i]))
# --- margins after regress with an interaction: AME of x = b_x + b_xz * mean(z)
o = run(d, "regress inc x z c.x#c.z\nmargins, dydx(x)")
f = sm.OLS(d.inc, sm.add_constant(pd.DataFrame({"x": d.x, "z": d.z, "xz": d.x * d.z}))).fit()
ame = f.params["x"] + f.params["xz"] * d.z.mean(); grad = np.array([0, 1, 0, d.z.mean()]); se = float(np.sqrt(grad @ f.cov_params().values @ grad))
r = row(o, "x"); check("margins dydx after regress with x#z: b_x + b_xz·mean(z), with its SE", r and close(r[0], ame, 1e-4) and close(r[1], se, 1e-3), (r, ame, se))
# --- predictive margins by factor after logit
o = run(d, "logit y x i.g\nmargins i.g")
fit = sm.Logit(d.y, sm.add_constant(pd.DataFrame({"x": d.x, "g1": (d.g == 1) * 1.0, "g2": (d.g == 2) * 1.0}))).fit(disp=0)
for lev in (0, 1, 2):
    X = pd.DataFrame({"const": 1.0, "x": d.x, "g1": float(lev == 1), "g2": float(lev == 2)}); want = float(fit.predict(X).mean())
    r = row(o, f"{lev}.g"); check(f"margins i.g after logit: level {lev}", r and close(r[0], want, 1e-5), (r, want))
o = run(d, "regress inc x z\nmargins, at(x=(-1 0 1))")
r = row(o, "x=1"); want = float(sm.OLS(d.inc, sm.add_constant(d[["x", "z"]])).fit().predict(pd.DataFrame({"const": 1.0, "x": 1.0, "z": d.z})).mean())
check("margins at(x=(-1 0 1)) after regress", r and close(r[0], want, 1e-5), (r, want))
o = run(d, "logit y x z\nlroc\ncoefplot")
from sklearn.metrics import roc_auc_score
fit = sm.Logit(d.y, sm.add_constant(d[["x", "z"]])).fit(disp=0); auc = roc_auc_score(d.y, fit.predict())
a = [nums(l)[-1] for l in o["out"].splitlines() if "Area under ROC curve" in l]
check("lroc: area under the ROC curve matches scikit-learn", a and close(a[0], auc, 2e-4), (a, auc))
fg = [g for g in o["graphs"] if g["kind"] == "forest"]
check("coefplot: the forest plot holds the logit estimates and intervals", fg and [r["name"] for r in fg[0]["rows"]] == ["x", "z"] and close(fg[0]["rows"][0]["b"], fit.params["x"], 1e-6) and close(fg[0]["rows"][0]["lo"], fit.conf_int().loc["x", 0], 1e-6), fg and fg[0]["rows"])
G["_ST"]["est"] = None; o = run(d, "margins")
check("margins without estimates says so", "r(301)" in o["out"], o["out"][-120:])

# --- survival
from lifelines import KaplanMeierFitter, CoxPHFitter
from lifelines.statistics import logrank_test
n = 300; grp = rng.integers(0, 2, n); age = rng.normal(60, 8, n)
T = rng.exponential(10 / np.exp(0.6 * grp + 0.03 * (age - 60)), n); C = rng.exponential(15, n)
s = pd.DataFrame({"time": np.round(np.minimum(T, C), 6) + 1e-3, "died": (T <= C).astype(int), "grp": grp, "age": age})
o = run(s, "stset time, failure(died)\nsts list")
km = KaplanMeierFitter().fit(s.time, s.died)
lines = [nums(l) for l in o["out"].splitlines() if re.match(r"^\s*\d", l) and len(nums(l)) >= 5]
mid = lines[len(lines) // 2]; sf = km.survival_function_; want = float(sf.iloc[int(np.argmin(np.abs(sf.index.values - mid[0])))].iloc[0])
check("sts list: Kaplan-Meier survivor function matches lifelines", close(mid[3], want, 1e-3), (mid, want))
check("stset: counts failures", f"{int(s.died.sum()):,}  failures" in o["out"], o["out"][:400])
o = run(s, "stset time, failure(died)\nsts test grp")
lr = logrank_test(s.time[s.grp == 0], s.time[s.grp == 1], s.died[s.grp == 0], s.died[s.grp == 1])
chi = [nums(l)[-1] for l in o["out"].splitlines() if "chi2(1)" in l]
check("sts test: log-rank chi2 matches lifelines", chi and close(chi[0], lr.test_statistic, 2e-3), (chi, lr.test_statistic))
o = run(s, "stset time, failure(died)\nsts graph, by(grp)")
check("sts graph: one survival curve per group", len(o["graphs"]) == 1 and len(o["graphs"][0]["series"]) == 2, [g["title"] for g in o["graphs"]])
o = run(s, "stset time, failure(died)\nstcox grp age")
cph = CoxPHFitter().fit(s[["time", "died", "grp", "age"]], "time", "died")
for v in ("grp", "age"):
    r = row(o, v); check(f"stcox: hazard ratio for {v} matches lifelines (no tied times)", r and close(r[0], float(np.exp(cph.params_[v])), 2e-3), (r, float(np.exp(cph.params_[v]))))
G["_ST"].pop("st", None); o = run(s, "stcox grp")
check("stcox before stset says so", "r(119)" in o["out"])

# --- multilevel
m = 40; schools = np.repeat(np.arange(m), 25); u = rng.normal(0, 2, m)[schools]; hrs = rng.normal(5, 2, len(schools))
md = pd.DataFrame({"score": 50 + 1.2 * hrs + u + rng.normal(0, 3, len(schools)), "hours": hrs, "school": schools})
o = run(md, "mixed score hours || school:")
ref = sm.MixedLM.from_formula("score ~ hours", md, groups="school").fit(reml=False)
r = row(o, "hours"); check("mixed: fixed effect matches statsmodels MixedLM (ML)", r and close(r[0], ref.fe_params["hours"], 1e-4) and close(r[1], ref.bse_fe["hours"], 1e-3), (r, ref.fe_params["hours"]))
vc = [nums(l)[-1] for l in o["out"].splitlines() if "var(_cons)" in l]
check("mixed: school variance matches", vc and close(vc[0], float(ref.cov_re.iloc[0, 0]), 1e-3), (vc, float(ref.cov_re.iloc[0, 0])))
check("mixed: LR test against the linear model and the intraclass correlation are shown", "chibar2(01)" in o["out"] and "Intraclass correlation" in o["out"])
o = run(md, "mixed score hours || school: hours")
check("mixed with a random slope runs and reports var(hours)", "var(hours)" in o["out"] and not o["error"], o["out"][-300:])

# --- survey: means against samplics; regression against an independent linearization
from samplics.estimation import TaylorEstimator
n = 600; st = rng.integers(0, 4, n); psu = st * 10 + rng.integers(0, 6, n); w = rng.uniform(1, 5, n)
sv = pd.DataFrame({"inc": 30 + 5 * st + rng.normal(0, 4, n), "edu": rng.normal(12, 2, n), "st": st, "psu": psu, "w": w})
o = run(sv, "svyset psu [pw=w], strata(st)\nsvy: mean inc")
from samplics.utils.types import PopParam
te = TaylorEstimator(PopParam.mean); te.estimate(y=sv.inc.values, samp_weight=sv.w.values, stratum=sv.st.values, psu=sv.psu.values, remove_nan=True)
r = row(o, "inc"); check("svy: mean estimate and linearized SE match samplics", r and close(r[0], float(te.point_est), 1e-6) and close(r[1], float(te.stderror), 1e-4), (r, te.point_est, te.stderror))
check("svy: design df = PSUs − strata", f"Design df       = {sv.groupby('st').psu.nunique().sum() - 4:>9,}" in o["out"])
o = run(sv, "svyset psu [pw=w], strata(st)\nsvy: regress inc edu")
X = np.column_stack([sv.edu, np.ones(n)]); W = sv.w.values; A = (X.T * W) @ X; b = np.linalg.solve(A, (X.T * W) @ sv.inc.values); e = sv.inc.values - X @ b
Gm = np.zeros((2, 2))
for h, part in sv.assign(e=e).groupby("st"):
    zz = (np.column_stack([part.edu, np.ones(len(part))]) * (part.w * part.e).values[:, None]); tot = pd.DataFrame(zz).groupby(part.psu.values).sum().values
    Gm += len(tot) / (len(tot) - 1) * (tot - tot.mean(0)).T @ (tot - tot.mean(0))
Ai = np.linalg.inv(A); se = np.sqrt(np.diag(Ai @ Gm @ Ai))
r = row(o, "edu"); check("svy: regress coefficient and linearized SE", r and close(r[0], b[0], 1e-6) and close(r[1], se[0], 1e-5), (r, b[0], se[0]))
o = run(sv.assign(hi=(sv.inc > 38).astype(int)), "svyset psu [pw=w], strata(st)\nsvy: logit hi edu")
check("svy: logit runs", "Logistic regression" in o["out"] and row(o, "edu") is not None, o["out"][-300:])
print(f"{sum(res)} of {len(res)} checks passed"); sys.exit(0 if all(res) else 1)
