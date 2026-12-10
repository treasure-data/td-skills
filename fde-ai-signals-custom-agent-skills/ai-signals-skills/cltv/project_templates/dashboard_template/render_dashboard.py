#!/usr/bin/env python3
"""Render a portable, offline CLTV dashboard from the aggregate collector bundle.

Standard library only. No database access, JavaScript, CDN, customer-ID export,
profile changes or remote publication. HTML escaping applies to all data labels.
"""
from __future__ import annotations

import argparse
import html
import json
import math
from pathlib import Path

# Charts intentionally use a single sequential hue; no categorical risk colors imply calibration.


def esc(value):
    return html.escape(str(value if value is not None else "Not available"), quote=True)


def num(value):
    if isinstance(value, bool):
        return None
    try:
        v = float(value)
        return v if math.isfinite(v) else None
    except (ValueError, TypeError):
        return None


def fmt(value, decimals=0, suffix=""):
    v = num(value)
    return f"{v:,.{decimals}f}{suffix}" if v is not None else "Not available"


def compact(value):
    v = num(value)
    if v is None:
        return "N/A"
    for divisor, suffix in [(1e9, "B"), (1e6, "M"), (1e3, "K")]:
        if abs(v) >= divisor:
            return f"{v / divisor:,.2f}{suffix}"
    return f"{v:,.2f}"


def rows(bundle, key):
    return bundle.get("queries", {}).get(key, [])


def first(bundle, key):
    values = rows(bundle, key)
    return values[0] if values else {}


def table(headers, values, caption=""):
    heading = "".join(f"<th scope='col'>{esc(x)}</th>" for x in headers)
    body = "".join("<tr>" + "".join(f"<td>{esc(x)}</td>" for x in row) + "</tr>" for row in values)
    if not body:
        body = f"<tr><td colspan='{len(headers)}'>No observations available.</td></tr>"
    return ("<div class='table-wrap'><table>" + (f"<caption>{esc(caption)}</caption>" if caption else "")
            + f"<thead><tr>{heading}</tr></thead><tbody>{body}</tbody></table></div>")


def bar_chart(labels, values, title, suffix="", color="#197c83"):
    valid = [(str(label), num(value)) for label, value in zip(labels, values)]
    valid = [(label, value) for label, value in valid if value is not None]
    if not valid:
        return "<p>No valid observations available.</p>"
    width, left, right = 800, 185, 120
    height = len(valid) * 38 + 22
    maximum = max(max(value, 0) for _, value in valid) or 1
    parts = [f"<svg viewBox='0 0 {width} {height}' role='img' aria-label='{esc(title)}'>",
             f"<title>{esc(title)}</title>"]
    for i, (label, value) in enumerate(valid):
        y = i * 38 + 8
        bar_width = max(value, 0) / maximum * (width - left - right)
        parts += [f"<text x='{left - 12}' y='{y + 18}' text-anchor='end' class='svg-label'>{esc(label)}</text>",
                  f"<rect x='{left}' y='{y}' width='{width-left-right}' height='25' rx='4' fill='#e7efeb'/>",
                  f"<rect x='{left}' y='{y}' width='{bar_width:.2f}' height='25' rx='4' fill='{color}'/>",
                  f"<text x='{width-right+12}' y='{y+18}' class='svg-label'>{esc(fmt(value, 2 if suffix else 0, suffix))}</text>"]
    return "".join(parts) + "</svg>"


def metric_rows(bundle):
    return [[key.replace("_", " ").title(), fmt(value, 6)] for key, value in first(bundle, "metrics").items()]


def findings(bundle):
    overview, quantiles, metrics = (first(bundle, x) for x in ["overview", "quantiles", "metrics"])
    config = bundle.get("config", {})
    threshold = config.get("thresholds", {})
    facts = [f"{fmt(overview.get('scored_customers'))} customers scored out of "
             f"{fmt(overview.get('customers_in_transactions'))} in the purchase base "
             f"({fmt(overview.get('coverage_pct'), 2)}%). Unscored does not mean zero CLTV."]
    facts.append(f"Total predicted {config.get('horizon_months', '?')}-month value is "
                 f"{fmt(overview.get('total_predicted_value'), 2)} {config.get('currency') or 'source amount units (currency unconfirmed)'}. "
                 "This is model output for scored repeat customers, not observed sales or an all-customer revenue forecast.")
    facts.append(f"Median predicted CLTV is {fmt(quantiles.get('p50'), 2)}, compared with mean "
                 f"{fmt(overview.get('mean_cltv'), 2)}; the 99th percentile is {fmt(quantiles.get('p99'), 2)}.")
    base, scored = num(overview.get('customers_in_transactions')), num(overview.get('scored_customers'))
    if base is not None and scored is not None:
        facts.append(f"{fmt(max(base - scored, 0))} input customers have no prediction. The dashboard totals cover only scored customers; excluded customers need a separate strategy, not a zero-value label.")
    coverage = rows(bundle, 'coverage')
    below_four = [r for r in coverage if r.get('purchase_day_band') in ('1', '2', '3')]
    four_plus = [r for r in coverage if r.get('purchase_day_band') in ('4–5', '6–10', '11+')]
    if below_four and four_plus and all(r.get('scored_customers') == 0 for r in below_four) and all(r.get('customers') == r.get('scored_customers') for r in four_plus):
        facts.append('In this snapshot, customers with one to three distinct purchase days are unscored and all customers with at least four purchase days are scored. This empirical cohort match does not prove a universal service eligibility rule.')
    for group in rows(bundle, "concentration"):
        if num(group.get("top_pct")) == 10:
            facts.append(f"The top 10% by predicted value contain {fmt(group.get('customers'))} customers and "
                         f"{fmt(group.get('value_share_pct'), 2)}% of total predicted value. This is concentration, not measured lift.")
    age = num(overview.get("days_since_last_purchase"))
    age_limit = threshold.get("freshness_warning_days", 30)
    if age is not None and age > age_limit:
        facts.append(f"STALE INPUT: the last purchase is {overview.get('last_purchase_utc')} "
                     f"({fmt(age)} days before the query date; warning threshold {age_limit} days). "
                     "A recent score-table write does not refresh transaction history or establish the forecast anchor.")
    if config.get("model_type") == "bggg":
        recall = num(metrics.get("churn_recall"))
        if recall is not None:
            facts.append(f"Holdout churn recall is {fmt(100 * recall, 4)}% at the service-reported operating point. "
                         "Do not equate value ranking performance with reliable churn classification.")
        high = [r for r in rows(bundle, "risk_distribution") if r.get("risk_band") == "High"]
        if high:
            facts.append(f"{fmt(high[0].get('customers'))} scored customers fall in the configured high-risk band "
                         f"(churn probability at least {fmt(100 * threshold.get('churn_high', .5), 0)}%). "
                         "Risk bands are configured rules, not calibrated guarantees.")
        low = [r for r in rows(bundle, 'risk_distribution') if r.get('risk_band') == 'Low']
        if low and scored and num(low[0].get('customers')) is not None:
            facts.append(f"{fmt(100 * num(low[0]['customers']) / scored, 3)}% of scored customers fall below the low-risk cutoff "
                         f"({fmt(100 * threshold.get('churn_low', .1), 0)}%). Such compressed probabilities do not demonstrate genuinely low business risk, especially with weak holdout recall.")
        retention = [r for r in rows(bundle, "value_risk") if r.get("value_band") == "High" and r.get("risk_band") == "High"]
        if retention:
            r = retention[0]
            facts.append(f"The high-value/high-risk review cohort has {fmt(r.get('customers'))} customers and "
                         f"{fmt(r.get('total_predicted_value'), 2)} total predicted value. This sum is not expected loss or causal retention ROI.")
    else:
        facts.append("Churn diagnostics are not applicable to FLAML. No churn probability is inferred or substituted.")
    return facts


def build_sections(bundle):
    config = bundle.get("config", {})
    overview, quantiles, metrics = (first(bundle, x) for x in ["overview", "quantiles", "metrics"])
    thresholds = config.get("thresholds", {})
    currency = config.get("currency") or "source amount units; currency unconfirmed"
    horizon = config.get("horizon_months", "?")
    facts = findings(bundle)
    cards = [("Scored customers", fmt(overview.get("scored_customers")), f"{fmt(overview.get('coverage_pct'), 2)}% of input customers"),
             (f"Predicted {horizon}-month value", compact(overview.get("total_predicted_value")), currency),
             ("Median predicted CLTV", fmt(quantiles.get("p50"), 2), currency),
             ("Normalized Gini", fmt(metrics.get("normalized_gini"), 3), "Holdout ranking metric; not accuracy %")]
    content = "<div class='kpis'>" + "".join(f"<article class='card'><span>{esc(label)}</span><strong>{esc(value)}</strong><small>{esc(note)}</small></article>" for label,value,note in cards) + "</div>"
    content += "<article class='panel'><h3>What the outputs say</h3><ul>" + "".join(f"<li>{esc(x)}</li>" for x in facts) + "</ul></article>"
    source = [["Purchase history", f"{overview.get('first_purchase_utc', 'N/A')} → {overview.get('last_purchase_utc', 'N/A')}"],
              ["History / input purchases", f"{fmt(overview.get('history_months'))} whole months / {fmt(overview.get('purchases'))}"],
              ["Predicted CLTV min / mean / max", f"{fmt(overview.get('min_cltv'), 2)} / {fmt(overview.get('mean_cltv'), 2)} / {fmt(overview.get('max_cltv'), 2)}"],
              ["Valid scored-value rows", fmt(overview.get('valid_value_rows'))],
              ["Score-table write time (not forecast anchor)", f"{overview.get('score_write_time_min_utc', 'N/A')} → {overview.get('score_write_time_max_utc', 'N/A')}"],
              ["Analysis query date", overview.get("checked_date")],
              ["Database / model", f"{config.get('database', 'N/A')} / {config.get('model_name') or 'not specified'}"],
              ["Run context (user-supplied label)", json.dumps(config.get("run_context") or {}, ensure_ascii=False)]]
    content += "<article class='panel'><h3>Scope and provenance</h3>" + table(["Setting", "Value"],source) + "</article>"
    sections = [("overview", "Overview", content)]

    concentration = rows(bundle,"concentration")
    content = "<div class='two'><article class='panel'><h3>Value concentration</h3>" + bar_chart([f"Top {r['top_pct']}%" for r in concentration],[r.get("value_share_pct") for r in concentration],"Share of total predicted CLTV", "%") + "<p>Nested cohorts ranked by CLTV with deterministic ID tie-breaking. Cutoffs round up. These bars overlap; do not add them.</p></article>"
    content += "<article class='panel'><h3>Value quantiles</h3>" + table(["Percentile","Predicted CLTV"],[[key.upper(),fmt(quantiles.get(key),2)] for key in ["p1","p10","p25","p50","p75","p90","p95","p99"]]) + "<p>Approximate quantiles among valid scored values; not percentile-tier boundaries.</p></article></div>"
    content += "<article class='panel'><h3>Exact-rank concentration cohorts</h3>" + table(["Ranked cohort", "Customers", "Total predicted value", "Share of predicted value"], [[f"Top {r.get('top_pct')}%", fmt(r.get('customers')), fmt(r.get('predicted_value'), 2), fmt(r.get('value_share_pct'), 2, '%')] for r in concentration]) + "<p>Exact-rank cohorts differ from rounded service-percentile tiers. For example, percentile ≥ 80 need not contain exactly 20% of customers.</p></article>"
    distribution = rows(bundle,"value_distribution")
    content += "<article class='panel'><h3>Predicted-value distribution</h3>" + bar_chart([r.get("bin_label") for r in distribution],[r.get("customers") for r in distribution],"Customers by predicted CLTV band") + f"<p>Amount bands in {esc(currency)}. Configure edges for each use case.</p></article>"
    deciles = rows(bundle,"deciles")
    decile_table = [[r.get("decile"),fmt(r.get("customers")),fmt(r.get("mean_cltv"),2),fmt(r.get("total_predicted_value"),2)] for r in deciles]
    content += "<article class='panel'><h3>Score percentile deciles</h3>" + table(["Decile (low → high)","Customers","Mean CLTV","Total predicted value"],decile_table) + "<p>Service percentile bands [0,10), …, [90,100]. These are not an observed-outcome lift chart; bucket sizes may differ because of percentile rounding/ties.</p></article>"
    sections.append(("value","Value & concentration",content))

    if config.get("model_type") == "bggg":
        risk = rows(bundle,"risk_distribution")
        content = f"<p class='callout'>Configured risk bands: Low &lt; {esc(thresholds.get('churn_low',.1))}; Medium from {esc(thresholds.get('churn_low',.1))} to below {esc(thresholds.get('churn_high',.5))}; High ≥ {esc(thresholds.get('churn_high',.5))}. Low value is below percentile {esc(thresholds.get('value_low_percentile',20))}; High value is at or above percentile {esc(thresholds.get('value_high_percentile',80))}. These are planning defaults, not trained thresholds.</p>"
        content += "<article class='panel'><h3>Churn probability distribution</h3>" + table(["Risk band","Customers","Total predicted value","Mean churn probability"],[[r.get("risk_band"),fmt(r.get("customers")),fmt(r.get("total_predicted_value"),2),fmt(100*num(r["mean_churn"]),4,"%") if num(r.get("mean_churn")) is not None else "N/A"] for r in risk]) + "</article>"
        matrix = rows(bundle,"value_risk")
        matrix_lookup = {(r.get("value_band"),r.get("risk_band")):r for r in matrix}
        matrix_rows=[]
        for value in ["Low","Medium","High"]:
            row=[value]
            for risk_band in ["Low","Medium","High"]:
                group=matrix_lookup.get((value,risk_band),{})
                row.append(f"{fmt(group.get('customers',0))} customers · {fmt(group.get('total_predicted_value',0),2)} predicted value")
            matrix_rows.append(row)
        content += "<article class='panel'><h3>Value × churn review matrix</h3>" + table(["Value tier","Low risk","Medium risk","High risk"],matrix_rows) + "<p>High value / high risk is a review cohort only. Predicted spend and churn probability are not independent; multiplying them is not validated lost revenue or retention benefit.</p></article>"
        content += "<article class='panel'><h3>Holdout churn diagnostics</h3>" + table(["Metric","Value"],[[key.replace("_"," "),fmt(metrics.get(key),6)] for key in ["churn_auc","churn_precision","churn_recall","churn_f1","churn_brier_score","churn_ece"]]) + "<p>Precision/recall depend on the service evaluation threshold. AUC reflects ranking, not calibration. Low predicted churn is not proof customers are safe.</p></article>"
    else:
        content = "<article class='panel'><h3>Not applicable</h3><p>FLAML does not provide churn probabilities in this template. Churn charts and value/risk cohorts are intentionally omitted.</p></article>"
    sections.append(("risk","Churn & review cohorts",content))

    coverage=rows(bundle,"coverage")
    content = "<article class='panel'><h3>Coverage by distinct purchase days</h3>" + table(["Purchase days","Input customers","Scored customers","Coverage"],[[r.get("purchase_day_band"),fmt(r.get("customers")),fmt(r.get("scored_customers")),fmt(r.get("coverage_pct"),2,"%")] for r in coverage]) + "<p>Coverage is empirical for this model and input. Do not assume min_transactions counts raw rows or that unscored customers have zero value. Distinct purchase dates use the configured timestamp interpretation.</p></article>"
    quality_keys=["input_bad_ids","input_bad_amounts","input_bad_timestamps","missing_prediction_ids","duplicate_prediction_rows","invalid_cltv","negative_cltv","invalid_percentiles","orphan_prediction_customers"]
    if config.get("model_type")=="bggg":quality_keys.append("invalid_churn")
    content += "<div class='two'><article class='panel'><h3>Data and output checks</h3>" + table(["Check","Rows / customers"],[[key.replace("_"," "),fmt(overview.get(key))] for key in quality_keys]) + "<p>Use these checks before interpreting value. Negative predictions are reported rather than silently clamped.</p></article>"
    content += "<article class='panel'><h3>All holdout metrics</h3>" + table(["Metric","Value"],metric_rows(bundle)) + "<p>RMSE and MAE retain the amount unit. Normalized Gini is a ranking metric, not an accuracy percentage. Holdout metrics and full-history predictions represent different evaluation contexts.</p></article></div>"
    warnings=bundle.get("warnings",[])
    content += "<article class='panel'><h3>Collector warnings</h3>" + table(["Severity","Code","Message"],[[w.get("severity"),w.get("code"),w.get("message")] for w in warnings]) + "</article>"
    query_log=bundle.get("query_log",[])
    content += "<article class='panel'><h3>Audit trail</h3>" + table(["Query","TD job"],[[r.get("name"),r.get("job_id") or "not returned"] for r in query_log]) + "<p>Snapshot contains only aggregate results. Query SQL/logs remain local. No outcome trend, prior-run delta, confidence interval, or forecast anchor is invented from table write timestamps.</p></article>"
    sections.append(("quality","Coverage, quality & provenance",content))
    return sections


CSS = """
:root{--ink:#143b40;--muted:#54696a;--line:#d6e4df;--paper:#f3f6f1;--card:#fff;--accent:#125e66}*{box-sizing:border-box}body{margin:0;background:var(--paper);color:var(--ink);font:15px/1.6 system-ui,-apple-system,Segoe UI,sans-serif}header{background:#123d43;color:#fff;padding:40px max(5vw,20px) 32px}header .eyebrow{text-transform:uppercase;letter-spacing:.16em;color:#b6dacc;font-size:12px}h1{font-size:clamp(30px,4vw,48px);line-height:1.12;letter-spacing:-.04em;margin:12px 0}header p{color:#c9ded8;max-width:900px;margin-bottom:0}nav{position:sticky;top:0;background:#fff;border-bottom:1px solid var(--line);padding:13px max(5vw,20px);display:flex;gap:24px;flex-wrap:wrap;z-index:1}a{color:var(--accent)}nav a{font-weight:650;text-decoration:none;font-size:13px}main{max-width:1360px;margin:auto;padding:24px max(3vw,16px)}section{scroll-margin-top:110px;margin:0 0 48px}h2{font-size:27px;margin:18px 0}h3{margin:0 0 16px;font-size:18px}.kpis{display:grid;grid-template-columns:repeat(4,1fr);gap:16px}.card,.panel{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:22px;margin-bottom:18px}.card span{display:block;text-transform:uppercase;font-size:11px;letter-spacing:.09em;font-weight:700;color:var(--muted)}.card strong{display:block;font-size:32px;line-height:1.2;margin:12px 0}.card small{color:var(--muted)}.two{display:grid;grid-template-columns:1fr 1fr;gap:18px}.panel p{color:var(--muted);font-size:13px}.callout{background:#fff0d2;border-left:4px solid #b68124;padding:16px 20px;border-radius:4px}.table-wrap{overflow-x:auto}table{width:100%;border-collapse:collapse;font-size:13px}caption{text-align:left;color:var(--muted);padding:0 0 10px}th{font-size:11px;text-transform:uppercase;letter-spacing:.04em;background:#f3f7f4;text-align:left;color:var(--muted)}th,td{padding:10px;border-bottom:1px solid #e5ede8;vertical-align:top}td{overflow-wrap:anywhere}li{margin-bottom:10px}svg{width:100%;height:auto;display:block}.svg-label{font:15px system-ui;fill:#244c50}footer{padding:20px 5vw 40px;color:var(--muted);font-size:12px}@media(max-width:900px){.kpis{grid-template-columns:repeat(2,1fr)}.two{grid-template-columns:1fr}nav{position:static;gap:12px}}@media(max-width:500px){.kpis{grid-template-columns:1fr}.card strong{font-size:28px}}@media print{nav{position:static}header{background:#fff;color:var(--ink);padding:16px}header p,header .eyebrow{color:var(--muted)}.panel,.card{break-inside:avoid}section{break-before:page}section:first-child{break-before:auto}body{background:white}main{max-width:none;padding:0}}
"""


def render_html(bundle):
    if bundle.get("schema_version") != 1:
        raise ValueError("Unsupported analysis bundle schema_version; expected 1")
    config=bundle.get("config",{})
    sections=build_sections(bundle)
    title=config.get("title") or "CLTV · Value & customer health"
    nav="".join(f"<a href='#{key}'>{esc(label)}</a>" for key,label,_ in sections)
    body="".join(f"<section id='{key}'><h2>{esc(label)}</h2>{content}</section>" for key,label,content in sections)
    return ("<!doctype html><html lang='en'><head><meta charset='utf-8'>"
            "<meta name='viewport' content='width=device-width,initial-scale=1'>"
            "<meta http-equiv='Content-Security-Policy' content=\"default-src 'none'; style-src 'unsafe-inline'; img-src data:; base-uri 'none'; form-action 'none'\">"
            f"<title>{esc(title)}</title><style>{CSS}</style></head><body>"
            f"<header><div class='eyebrow'>Customer lifetime value / {esc(config.get('model_type','unknown').upper())}</div><h1>{esc(title)}</h1>"
            f"<p>{esc(config.get('horizon_months','?'))}-month model output · snapshot generated {esc(bundle.get('generated_at'))}. "
            "Aggregate analysis only. No activation or customer-level exports.</p></header>"
            f"<nav aria-label='Dashboard sections'>{nav}</nav><main>{body}</main>"
            "<footer>Prepared with Treasure Work · Offline dashboard: no external scripts, fonts, tracking, or network requests. "
            "<a href='https://docs.treasure.ai/products/customer-data-platform/machine-learning/ai-signals/cltv-ai-signals'>AI Signals CLTV documentation</a></footer></body></html>")


def render_markdown(bundle):
    config=bundle.get("config",{})
    overview=first(bundle,"overview")
    text=["# CLTV output analysis", "", "Prepared with Treasure Work.", "", f"Snapshot: {bundle.get('generated_at')}", "",
          f"Scope: `{config.get('database')}` · {config.get('model_type')} · {config.get('horizon_months')}-month horizon.", "", "## Findings", ""]
    text += ["- "+fact for fact in findings(bundle)]
    text += ["", "## Holdout metrics", "", "| Metric | Value |", "|---|---:|"]
    text += [f"| {key} | {fmt(value,6)} |" for key,value in first(bundle,"metrics").items()]
    text += ["", "## Quality", "", f"Prediction rows: {fmt(overview.get('prediction_rows'))}; distinct customers: {fmt(overview.get('scored_customers'))}."]
    for key in ["input_bad_ids","input_bad_amounts","input_bad_timestamps","missing_prediction_ids","duplicate_prediction_rows","invalid_cltv","negative_cltv","invalid_percentiles","orphan_prediction_customers","invalid_churn"]:
        if overview.get(key) is not None:text.append(f"- {key}: {fmt(overview[key])}")
    text += ["", "## Interpretation and next steps", "", "1. Confirm freshness, currency, timezone assumptions and the intended forecast anchor before business use.",
             "2. Review high-value cohorts first; value concentration is not incremental revenue or treatment lift.",
             "3. Inspect holdout churn recall/calibration before using absolute risk bands for retention targeting.",
             "4. Unscored customers are an excluded cohort, not zero-value customers; inspect purchase-day coverage in dashboard.html.",
             "5. Preserve the metrics and snapshot for comparisons. Current output tables alone cannot establish a trend or prior-run improvement.", "",
             "Full distributions, concentration cohorts, value/risk matrix, coverage and query audit trail are in `dashboard.html`. "
             "No additional run, schedule, activation or export was performed by this analysis.", "",
             "More detail: https://docs.treasure.ai/products/customer-data-platform/machine-learning/ai-signals/cltv-ai-signals", ""]
    return "\n".join(text)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input",required=True,type=Path,help="Aggregate analysis bundle JSON")
    parser.add_argument("--output-dir",required=True,type=Path,help="New, empty output directory")
    args=parser.parse_args()
    if args.output_dir.exists() and any(args.output_dir.iterdir()):
        parser.error("Output directory must be new or empty; existing reports are not overwritten")
    bundle=json.loads(args.input.read_text())
    output=render_html(bundle)
    markdown=render_markdown(bundle)
    args.output_dir.mkdir(parents=True,exist_ok=True)
    (args.output_dir/"dashboard.html").write_text(output)
    (args.output_dir/"analysis.md").write_text(markdown)
    print(json.dumps({"dashboard":str(args.output_dir/"dashboard.html"),"analysis":str(args.output_dir/"analysis.md")}))


if __name__ == "__main__":
    main()
