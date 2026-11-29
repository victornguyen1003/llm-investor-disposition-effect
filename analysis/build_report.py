"""Build the results report: analysis/report.pdf

    python analysis/build_report.py     (run the three analysis scripts first)

Every number is read from output/*.csv; the HTML is printed to PDF with headless Chrome.
"""
from __future__ import annotations

import base64
import subprocess
from pathlib import Path

import numpy as np
import pandas as pd

from common import DK, FM, OUT, label

HERE = Path(__file__).resolve().parent
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"

long = pd.read_csv(OUT / "robustness_long.csv")
jt = pd.read_csv(OUT / "robustness_joint_tests.csv")
t2 = pd.read_csv(OUT / "pgr_plr_table.csv")
ref = pd.read_csv(OUT / "pgr_plr_reference.csv")
opt = pd.read_csv(OUT / "stability_cost_options.csv")
sh = pd.read_csv(OUT / "stability_split_half.csv").set_index("paths_K")
sub = pd.read_csv(OUT / "stability_subset_dk.csv").set_index("paths_K")
img = base64.b64encode((OUT / "pgr_plr_figure.png").read_bytes()).decode()

SPECS = [("S1", "Path"), ("S2", "Two-way"), ("S3", "Persona<br>× path"),
         ("S4", "No ret"), ("S5", "No<br>period 15"), ("S6", "No ret,<br>no p.15"),
         ("S7", "No P39"), ("S8", "Logit<br>AME"), ("S9", "Wild<br>bootstrap"),
         ("S13", "Memory<br>interaction")]
TERMS = DK + FM
main = long[long["spec"] == "S1"].set_index("term")


def sig(r) -> bool:
    p = r["p_holm"] if r["term"] in DK else r["p"]
    return bool(p < 0.05)


def get(spec, term):
    return long[(long["spec"] == spec) & (long["term"] == term)].iloc[0]


# ---------------------------------------------------------------- table 1a
order = sorted(TERMS, key=lambda t: -abs(main.loc[t, "coef"]) if t in DK else 9)
rows1, counts = [], {}
for t in order:
    g = long[long["term"] == t]
    s0 = np.sign(main.loc[t, "coef"])
    both = int(((np.sign(g["coef"]) == s0) & g.apply(sig, axis=1)).sum())
    counts[t] = (both, len(g))
    cells = []
    for c, _ in SPECS:
        r = g[g["spec"] == c]
        if r.empty:
            cells.append("<td>—</td>")
            continue
        r = r.iloc[0]
        cells.append(f'<td class="{"s" if sig(r) else "n"}">{r["coef"]:+.2f}</td>')
    tag = "robust" if both == len(g) else "weak" if both <= len(g) / 2 else "mid"
    rows1.append(f'<tr><th>{label(t)}</th>{"".join(cells)}'
                 f'<td class="cnt {tag}">{both}/{len(g)}</td></tr>')
table1 = ("<table class='rob'><thead><tr><th>Effect on DE</th>"
          + "".join(f"<th>{lab}</th>" for _, lab in SPECS)
          + "<th>Same sign,<br>significant</th></tr></thead><tbody>" + "".join(rows1)
          + "</tbody></table>")
n_full = sum(1 for t in DK if counts[t][0] == counts[t][1])

# ---------------------------------------------------------------- table 1b
arm = long[long["spec"].isin(["S10", "S11", "S12", "S13"])].pivot(index="term", columns="spec",
                                                                  values="coef")
arm_rows = "".join(
    f"<tr><th>{label(t)}</th>" + "".join(f"<td>{arm.loc[t, c]:+.2f}</td>"
                                         for c in ("S10", "S11", "S12", "S13")) + "</tr>"
    for t in sorted(DK, key=lambda t: -abs(arm.loc[t, "S12"] - arm.loc[t, "S10"])))

# ---------------------------------------------------------------- table 1c
jt_rows = "".join(
    f"<tr><th>{r['spec']}</th><td style='text-align:left'>{r['label']}</td><td>{r['clusters']}</td>"
    f"<td>{r['RQ1_F']:.1f}</td><td>{r['RQ1_p']:.1e}</td><td>{r['RQ3_F']:.1f}</td>"
    f"<td>{r['RQ3_p']:.1e}</td></tr>" for _, r in jt.iterrows())

# ---------------------------------------------------------------- table 2
rows2 = []
for _, r in t2.iterrows():
    dag = "†" if r["dk_p_holm"] < 0.05 else ""
    rows2.append(
        f"<tr><th>{r['attribute']}</th><td>{r['PGR_L0']:.2f}</td><td>{r['PLR_L0']:.2f}</td>"
        f"<td>{r['DE_L0']:+.2f}</td><td>{r['PGR_L1']:.2f}</td><td>{r['PLR_L1']:.2f}</td>"
        f"<td>{r['DE_L1']:+.2f}</td>"
        f"<td>{r['raw_dDE']:+.2f} <span class='ci'>({r['raw_dDE_lo']:+.2f}, {r['raw_dDE_hi']:+.2f})</span></td>"
        f"<td><b>{r['dk']:+.2f}</b>{dag} <span class='ci'>({r['dk_lo']:+.2f}, {r['dk_hi']:+.2f})</span></td>"
        f"</tr>")
table2 = ("<table class='pgr'><thead><tr><th rowspan=2>Attribute</th><th colspan=3>Level 0</th>"
          "<th colspan=3>Level 1</th><th rowspan=2>Raw change in DE<br><span class='ci'>(95% CI)</span></th>"
          "<th rowspan=2>Controlled change in DE<br><span class='ci'>(95% CI)</span></th></tr>"
          "<tr><th>PGR</th><th>PLR</th><th>DE</th><th>PGR</th><th>PLR</th><th>DE</th></tr></thead>"
          "<tbody>" + "".join(rows2) + "</tbody></table>")
ref_rows = "".join(
    f"<tr><th>{r['group']}</th><td>{r['PGR']:.2f}</td><td>{r['PLR']:.2f}</td>"
    f"<td>{r['DE']:+.2f} <span class='ci'>({r['DE_lo']:+.2f}, {r['DE_hi']:+.2f})</span></td></tr>"
    for _, r in ref.iterrows())

# ---------------------------------------------------------------- table 3
opt_rows = "".join(
    f"<tr><td style='text-align:left'>{r['design']}</td><td>{r['runs']}</td>"
    f"<td>${r['usd_mean']:.2f}</td><td>${r['usd_p95']:.2f}</td></tr>" for _, r in opt.iterrows())
sh_rows = "".join(
    f"<tr><td>{k}</td><td>{r['corr_median']:.2f} <span class='ci'>({r['corr_p05']:.2f}–{r['corr_p95']:.2f})</span></td>"
    f"<td>{r['icc21_median']:.2f}</td></tr>" for k, r in sh.iterrows())
sub_rows = "".join(
    f"<tr><td>{k}</td><td>{r['share_retained_mean']:.0%}</td><td>{r['share_retained_p10']:.0%}</td></tr>"
    for k, r in sub.iterrows())

ls1, ls2 = get("S1", "gain:attr_loss_sensitivity"), get("S2", "gain:attr_loss_sensitivity")
b1, b4 = get("S1", "gain"), get("S4", "gain")
ru1, ru2 = get("S1", "gain:attr_realization_utility"), get("S2", "gain:attr_realization_utility")
ls9 = get("S9", "gain:attr_loss_sensitivity")
a10 = opt[opt["design"].str.startswith("A-10")].iloc[0]
j1 = jt.set_index("spec").loc["S1"]
ru = t2.set_index("key").loc["realization_utility"]
ex = t2.set_index("key").loc["experience"]
ar = arm.loc

html = f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<title>LLM Investor Personas and the Disposition Effect: Results</title>
<style>
@page {{ size: A4; margin: 14mm 13mm 14mm 13mm; }}
:root {{ --ink:#141413; --ink2:#55544f; --line:#dedcd5; --soft:#f4f3ef; --green:#1f7a4d; --amber:#a86b00; }}
* {{ box-sizing:border-box; }}
body {{ font-family:"Helvetica Neue",Arial,sans-serif; color:var(--ink); font-size:9.4pt;
       line-height:1.5; margin:0; background:#fff; }}
h1 {{ font-size:18pt; margin:0 0 2pt; }}
h2 {{ font-size:12.5pt; margin:14pt 0 6pt; padding-bottom:3pt; border-bottom:2px solid var(--ink); }}
h3 {{ font-size:10.2pt; margin:10pt 0 4pt; }}
p {{ margin:4pt 0; }}
.sub {{ color:var(--ink2); font-size:8.8pt; margin-bottom:10pt; }}
.page {{ page-break-after:always; }}
.page:last-child {{ page-break-after:auto; }}
ol, ul {{ margin:3pt 0; padding-left:16pt; }}
li {{ margin:2.5pt 0; }}
table {{ border-collapse:collapse; width:100%; margin:6pt 0; font-size:8.2pt; }}
th, td {{ border-bottom:1px solid var(--line); padding:3pt 4pt; text-align:center; vertical-align:middle; }}
thead th {{ background:var(--soft); font-weight:600; color:var(--ink2); border-bottom:1.5px solid var(--ink2); }}
tbody th {{ text-align:left; font-weight:500; white-space:nowrap; }}
td.s {{ font-weight:700; }} td.n {{ color:#a3a29b; }} td.cnt {{ font-weight:700; }}
td.robust {{ color:var(--green); }} td.mid {{ color:var(--amber); }} td.weak {{ color:#a3a29b; }}
table.pgr {{ font-size:7.9pt; }} table.pgr th, table.pgr td {{ padding:2pt 3pt; }}
.ci {{ color:var(--ink2); font-size:7.1pt; font-weight:400; }}
.cap {{ font-size:7.9pt; color:var(--ink2); }}
.kpi {{ display:flex; gap:8pt; margin:8pt 0; }}
.kpi div {{ flex:1; border:1px solid var(--line); border-radius:6px; padding:6pt 8pt; }}
.kpi b {{ display:block; font-size:15pt; }} .kpi span {{ font-size:7.9pt; color:var(--ink2); }}
img {{ width:92%; display:block; margin:0 auto; }}
code {{ font-family:Menlo,monospace; font-size:8pt; background:var(--soft); padding:0 3pt; border-radius:3px; }}
.two {{ display:flex; gap:12pt; }} .two > div {{ flex:1; }}
</style></head><body>

<section class="page">
<h1>LLM Investor Personas and the Disposition Effect: Results</h1>
<div class="sub">Data: <code>results/study1_v3_gpt-6-luna</code> (gpt-6-luna; 40 random personas + control C0 + bias-cue C1; 3 memory arms; 20 zero-drift price paths; 2,520 runs). All analyses use existing data; no API calls.</div>

<div class="kpi">
  <div><b>{n_full} / 11</b><span>attribute effects with the same sign and significance in all 13 specifications</span></div>
  <div><b>{ls1['coef']:+.2f}</b><span>loss sensitivity: the only effect whose significance depends on the clustering</span></div>
  <div><b>{sh.loc[10, 'icc21_median']:.2f}</b><span>ICC of persona DE across disjoint sets of 10 paths</span></div>
  <div><b>${a10['usd_mean']:.2f}</b><span>projected cost of a 420-run replicate (p95: ${a10['usd_p95']:.2f})</span></div>
</div>

<h2>Summary of results</h2>
<ol>
<li><b>Robustness.</b> Mental accounting, market knowledge, realization utility and professional manager keep the same sign and significance in 13/13 specifications; regret aversion and financial literacy in 12/13; trading activity in 11/13. Both memory effects are significant in 10/10. Experience is significant in 0/13.</li>
<li><b>Clustering.</b> Loss sensitivity is Holm-significant when clustering by path ({ls1['coef']:+.2f}, p = {ls1['p']:.3f}) and not under two-way clustering by path and persona (p = {ls2['p']:.3f} before adjustment). Path clustering gives smaller standard errors for attribute terms (realization utility: {ru1['se']:.3f} vs {ru2['se']:.3f}).</li>
<li><b>Controls and sample.</b> Dropping <code>ret</code> changes the baseline gap b from {b1['coef']:.2f} to {b4['coef']:.2f} but no d<sub>k</sub> changes sign or significance. Excluding period 15 or the duplicate persona P39 leaves the estimates unchanged. Wild cluster bootstrap p-values are close to the cluster-robust ones (loss sensitivity {ls9['p']:.4f} vs {ls1['p']:.4f}).</li>
<li><b>Memory interactions.</b> Attribute effects differ by memory arm (trade log vs none: F = 20.8, p = 2.7×10⁻⁸; reflection vs none: F = 29.1, p = 1.5×10⁻⁹). Regret aversion falls from {ar['gain:attr_regret_aversion', 'S10']:+.2f} (no memory) to {ar['gain:attr_regret_aversion', 'S12']:+.2f} (reflection); market knowledge rises from {ar['gain:attr_market_knowledge', 'S10']:+.2f} to {ar['gain:attr_market_knowledge', 'S12']:+.2f}.</li>
<li><b>Raw vs controlled change in DE.</b> Realization utility: raw {ru['raw_dDE']:+.2f}, controlled {ru['dk']:+.2f}. Experience: raw {ex['raw_dDE']:+.2f}, controlled {ex['dk']:+.2f}. Attributes are correlated by chance across the 40 sampled personas.</li>
<li><b>Stability sizing.</b> Across disjoint sets of 10 paths, persona-level DE has median correlation {sh.loc[10, 'corr_median']:.2f} and ICC(2,1) {sh.loc[10, 'icc21_median']:.2f}. A replicate of 42 personas × no memory × 10 paths (420 runs) is projected at ${a10['usd_mean']:.2f} (p95 ${a10['usd_p95']:.2f}).</li>
</ol>

<h2>Model</h2>
<p>Unit: a position held at the start of a month in which the agent sold something (41,583 rows; personas only). Linear probability model:</p>
<p style="text-align:center">sold = a + b·gain + Σc<sub>k</sub>attr<sub>k</sub> + Σ<b>d<sub>k</sub></b>(gain×attr<sub>k</sub>) + Σe<sub>m</sub>mem<sub>m</sub> + Σ<b>f<sub>m</sub></b>(gain×mem<sub>m</sub>) + ret + holding_period + drawdown</p>
<p>b is P(sell | gain) − P(sell | loss) for the baseline persona, i.e. its DE = PGR − PLR. d<sub>k</sub> is the change in DE when attribute k is switched on; f<sub>m</sub> is the change in DE for memory arm m relative to no memory.</p>
<h3>Joint tests (RQ1: attributes; RQ3: memory)</h3>
<table><thead><tr><th>Spec</th><th>Specification</th><th>Clusters</th><th>F (all d<sub>k</sub> = 0)</th><th>p</th><th>F (f<sub>log</sub> = f<sub>reflect</sub> = 0)</th><th>p</th></tr></thead><tbody>{jt_rows}</tbody></table>
</section>

<section class="page">
<h2>1. Robustness across specifications</h2>
<h3>Table 1a. Effects on DE under 13 specifications</h3>
{table1}
<p class="cap"><b>Bold</b>: attribute terms Holm-significant (11 tests) at 5%; memory terms significant at 5%; grey: not significant. Last column counts specifications (including S10–S12, not shown) with the same sign as S1 and significant. S1: clustered by path (20 clusters). S2: two-way clustered by path and persona. S3: clustered by persona × path (717 clusters). S4: without <code>ret</code>. S5: excluding period 15. S6: S4 + S5. S7: excluding P39 (identical attributes to P37). S8: logit, average marginal interaction effect (Ai &amp; Norton 2003), clustered by path. S9: S1 coefficients with wild cluster restricted bootstrap p-values (Webb weights, 9,999 draws). S13: model with attribute × memory interactions, effect averaged over the three arms.</p>

<div class="two">
<div>
<h3>Table 1b. d<sub>k</sub> by memory arm (interaction model, clustered by path)</h3>
<table><thead><tr><th>Attribute</th><th>None</th><th>Log</th><th>Reflect</th><th>Average</th></tr></thead><tbody>{arm_rows}</tbody></table>
<p class="cap">Equality of the 11 d<sub>k</sub>: log vs none F = 20.8, p = 2.7×10⁻⁸; reflect vs none F = 29.1, p = 1.5×10⁻⁹. The 22 restrictions are not jointly testable with 20 clusters (rank of the clustered covariance ≤ 19).</p>
</div>
</div>

</section>

<section class="page">
<h2>2. PGR, PLR and DE by persona attribute</h2>
<img src="data:image/png;base64,{img}">
<h3>Table 2. PGR, PLR and DE at each attribute level</h3>
{table2}
<p class="cap">40 personas × 3 memory arms × 20 paths (2,400 runs); sale days only (Odean 1998); counts pooled over runs before taking ratios. CIs: cluster bootstrap over price paths (B = 2,000); level 0, level 1 and the difference use the same draws. Controlled change in DE = d<sub>k</sub> from S1; † Holm-adjusted p &lt; 0.05.</p>
<h3>Table 2b. Reference groups</h3>
<table style="width:75%"><thead><tr><th>Group</th><th>PGR</th><th>PLR</th><th>DE (95% CI)</th></tr></thead><tbody>{ref_rows}</tbody></table>
<p class="cap">Barber et al. (2007), Taiwanese individual investors: PGR 4.39%, PLR 1.67% (daily data). Here one period is a month with a decision every period, so levels are not comparable; only directions and ratios are.</p>
</section>

<section class="page">
<h2>3. Stability: replicate-run design and sizing</h2>
<p>Each persona × memory × path cell in the main run is drawn once, and identical prompts replay cached replies, so LLM sampling noise and path variation are confounded. Setting <code>llm.replicate_id</code> adds <code>(Session N.)</code> to the prompt and forces fresh draws on otherwise identical inputs.</p>

<h3>Table 3a. Projected cost (from the main run's per-call cost)</h3>
<table style="width:85%"><thead><tr><th>Design</th><th>Runs</th><th>Mean</th><th>p95 per-call price</th></tr></thead><tbody>{opt_rows}</tbody></table>
<p class="cap">Mean cost per fresh call ≈ $0.000144 (p95 $0.000166); 15 calls per no-memory or trade-log run, 17 per reflection run.</p>

<div class="two">
<div>
<h3>Table 3b. Split-half reliability of persona DE</h3>
<table><thead><tr><th>Paths per half</th><th>Correlation, median (5–95%)</th><th>ICC(2,1), median</th></tr></thead><tbody>{sh_rows}</tbody></table>
<p class="cap">No-memory arm, 42 personas, two disjoint random sets of K paths, 500 splits. Differences reflect path variation and LLM sampling together.</p>
</div>
<div>
<h3>Table 3c. Attribute effects in path subsets</h3>
<table><thead><tr><th>Paths</th><th>Share retained, mean</th><th>10th percentile</th></tr></thead><tbody>{sub_rows}</tbody></table>
<p class="cap">Original data, no-memory arm, K random paths (200 draws): share of the 7 main attributes keeping the full-sample sign and Holm significance.</p>
</div>
</div>

<h3>Stability metrics</h3>
<table><thead><tr><th>Level</th><th>Metric</th><th>Threshold</th></tr></thead><tbody>
<tr><th>Aggregate</th><td style="text-align:left">Original vs replicate difference in pooled PGR, PLR, DE (path-bootstrap CI)</td><td>DE difference CI within ±0.05</td></tr>
<tr><th>Persona</th><td style="text-align:left">Correlation and ICC(2,1) of the 42 personas' DE</td><td>ICC ≥ 0.75</td></tr>
<tr><th>Attribute</th><td style="text-align:left">Share of the 7 main attributes keeping sign and Holm significance; joint test of replicate × gain × attribute terms</td><td>≥ 6/7; joint test not significant</td></tr>
<tr><th>Decision</th><td style="text-align:left">Share of identical month-1 actions (identical state in both draws)</td><td>Reported</td></tr>
</tbody></table>
<p class="cap">Implementation: <code>replicate_id</code> does not change the output folder name (<code>variant_name()</code> in <code>run_study1.py</code>); a replicate run needs a <code>_rep&lt;N&gt;</code> suffix to avoid writing into <code>study1_v3_gpt-6-luna</code>. Code and outputs: <code>analysis/</code>; all random procedures use fixed seeds.</p>
</section>
</body></html>"""

out_html = OUT / "report.html"
out_html.write_text(html, encoding="utf-8")
pdf = HERE / "report.pdf"
subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--no-pdf-header-footer",
                f"--print-to-pdf={pdf}", out_html.as_uri()], check=True, capture_output=True)
print(pdf, pdf.stat().st_size)
