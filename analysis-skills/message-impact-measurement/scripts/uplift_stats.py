#!/usr/bin/env python3
"""Uplift statistics for holdout (treatment vs control) tests. Pure Python, no dependencies.

Usage (run from the skill folder; one JSON object, or a list of objects, via --json '<json>' or a file path):

  python3 -I scripts/uplift_stats.py --json '{"type": "binary", ...}'
  python3 -I scripts/uplift_stats.py inputs.json

  Binary KPI (conversion-type):
    {"type": "binary", "n_t": 587, "x_t": 236, "n_c": 131, "x_c": 9,
     "higher_is_better": true, "min_meaningful_pp": 2.0, "delivered_share": 0.95}

  Continuous KPI (per-unit mean, e.g. active days, revenue, warnings per day):
    {"type": "continuous", "n_t": 233, "mean_t": 0.21, "sd_t": 0.40,
     "n_c": 76, "mean_c": 0.19, "sd_c": 0.38, "higher_is_better": false, "min_meaningful_abs": 0.05}

  Sample-ratio-mismatch check:
    {"type": "srm", "n_t": 3140, "n_c": 356, "expected_control_share": 0.10}

  Sample size for the next test (binary: baseline_rate; continuous: sd), at 80% power by default:
    {"type": "sample_size", "baseline_rate": 0.07, "min_meaningful_pp": 2.0, "control_share": 0.10}
    {"type": "sample_size", "sd": 1200, "min_meaningful_abs": 150, "control_share": 0.20, "power": 0.9}

Prints a JSON result: difference, relative lift, 95% CI, p-value, MDE at 80% power, verdict hint.
Optional fields: "alpha" (default 0.05), "window_complete" (default true), "delivered_share"
(share of the treatment group actually reached; gives a treatment-on-treated estimate = ITT / share),
"label" (echoed back, useful for scorecards and subgroups).
Invalid input exits with status 2 and an "error:" message instead of a traceback.
"""
import json, math, sys


class InputError(ValueError):
    pass


def need(o, *keys):
    missing = [k for k in keys if k not in o]
    if missing:
        raise InputError(f"{o.get('type')}: missing field(s) {', '.join(missing)}")


def check(ok, msg):
    if not ok:
        raise InputError(msg)


def as_num(o, *keys):
    """Accept numbers given as numbers or numeric strings (tdx query --json returns doubles as strings)."""
    for k in keys:
        if k not in o or o[k] is None:
            continue
        v = o[k]
        if isinstance(v, str):
            try:
                v = float(v)
            except ValueError:
                raise InputError(f"{o.get('type')}: {k} must be a number (got {o[k]!r})")
        check(isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v), f"{o.get('type')}: {k} must be a finite number (got {o[k]!r})")
        o[k] = v


def as_count(o, *keys):
    """Accept whole-number counts given as int, float or numeric string (query results may return 236.0 or "236")."""
    as_num(o, *keys)
    for k in keys:
        check(float(o[k]).is_integer(), f"{o.get('type')}: {k} must be a whole-number count (got {o[k]!r})")
        o[k] = int(o[k])


def check_common(o):
    as_num(o, "alpha", "delivered_share", "min_meaningful_pp", "min_meaningful_abs", "power", "control_share", "baseline_rate", "sd")
    alpha = o.get("alpha", 0.05)
    check(isinstance(alpha, (int, float)) and 0 < alpha < 1, "alpha must be between 0 and 1")
    ds = o.get("delivered_share")
    check(ds is None or (isinstance(ds, (int, float)) and 0 < ds <= 1), "delivered_share must be in (0, 1]")

def ncdf(z): return 0.5 * (1 + math.erf(z / math.sqrt(2)))
def ninv(p):
    # Acklam's rational approximation
    a = [-3.969683028665376e+01, 2.209460984245205e+02, -2.759285104469687e+02, 1.383577518672690e+02, -3.066479806614716e+01, 2.506628277459239e+00]
    b = [-5.447609879822406e+01, 1.615858368580409e+02, -1.556989798598866e+02, 6.680131188771972e+01, -1.328068155288572e+01]
    c = [-7.784894002430293e-03, -3.223964580411365e-01, -2.400758277161838e+00, -2.549732539343734e+00, 4.374664141464968e+00, 2.938163982698783e+00]
    d = [7.784695709041462e-03, 3.224671290700398e-01, 2.445134137142996e+00, 3.754408661907416e+00]
    pl = 0.02425
    if p < pl:
        q = math.sqrt(-2 * math.log(p)); return (((((c[0]*q+c[1])*q+c[2])*q+c[3])*q+c[4])*q+c[5]) / ((((d[0]*q+d[1])*q+d[2])*q+d[3])*q+1)
    if p > 1 - pl:
        q = math.sqrt(-2 * math.log(1 - p)); return -(((((c[0]*q+c[1])*q+c[2])*q+c[3])*q+c[4])*q+c[5]) / ((((d[0]*q+d[1])*q+d[2])*q+d[3])*q+1)
    q = p - 0.5; r = q * q
    return (((((a[0]*r+a[1])*r+a[2])*r+a[3])*r+a[4])*r+a[5])*q / (((((b[0]*r+b[1])*r+b[2])*r+b[3])*r+b[4])*r+1)

def lfact(n): return math.lgamma(n + 1)
def fisher_two_sided(x_t, n_t, x_c, n_c):
    K, N = x_t + x_c, n_t + n_c
    def lp(k): return lfact(K) + lfact(N - K) + lfact(n_t) + lfact(n_c) - lfact(N) - lfact(k) - lfact(K - k) - lfact(n_t - k) - lfact(n_c - K + k)
    lo, hi = max(0, K - n_c), min(K, n_t)
    p_obs = lp(x_t)
    return min(1.0, sum(math.exp(lp(k)) for k in range(lo, hi + 1) if lp(k) <= p_obs + 1e-9))

def wilson(x, n, z):
    p = x / n; den = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return max(0.0, centre - half), min(1.0, centre + half)


def newcombe(x_t, n_t, x_c, n_c, z):
    """Newcombe hybrid score interval for p_t - p_c. Stays valid at 0% or 100% and for small counts, where Wald collapses."""
    p_t, p_c = x_t / n_t, x_c / n_c
    l_t, u_t = wilson(x_t, n_t, z); l_c, u_c = wilson(x_c, n_c, z)
    d = p_t - p_c
    return d - math.sqrt((p_t - l_t) ** 2 + (u_c - p_c) ** 2), d + math.sqrt((u_t - p_t) ** 2 + (p_c - l_c) ** 2)


def verdict(diff, lo, hi, p, alpha, better_high, min_meaningful, mde, window_complete):
    good = diff > 0 if better_high else diff < 0
    if not window_complete:
        prefix = "PROVISIONAL (measurement window not complete). "
    else:
        prefix = ""
    if p < alpha and good:
        return prefix + "CHANGED BEHAVIOR: significant improvement vs control."
    if p < alpha and not good:
        return prefix + "NEGATIVE: significant change in the wrong direction vs control."
    if min_meaningful is not None and max(abs(lo), abs(hi)) < min_meaningful:
        return prefix + "NO MEANINGFUL EFFECT: the 95% CI rules out any effect as large as the minimum meaningful effect."
    if min_meaningful is not None and mde > min_meaningful:
        return prefix + "INCONCLUSIVE (UNDERPOWERED): not significant, and the test could only detect effects larger than the minimum meaningful effect."
    return prefix + "INCONCLUSIVE: not significant; the CI still includes both zero and a meaningful effect."

def binary(o):
    need(o, "n_t", "x_t", "n_c", "x_c"); check_common(o); as_count(o, "n_t", "x_t", "n_c", "x_c")
    n_t, x_t, n_c, x_c = o["n_t"], o["x_t"], o["n_c"], o["x_c"]
    check(n_t > 0 and n_c > 0, "binary: both groups need at least one unit (n_t > 0, n_c > 0)")
    check(0 <= x_t <= n_t and 0 <= x_c <= n_c, "binary: conversions must be between 0 and the group size")
    alpha = o.get("alpha", 0.05); z = ninv(1 - alpha / 2); zb = ninv(0.8)
    p_t, p_c = x_t / n_t, x_c / n_c
    diff = p_t - p_c
    se = math.sqrt(p_t * (1 - p_t) / n_t + p_c * (1 - p_c) / n_c) or 1e-12
    pp = (x_t + x_c) / (n_t + n_c)
    se0 = math.sqrt(pp * (1 - pp) * (1 / n_t + 1 / n_c)) or 1e-12
    p_z = 2 * (1 - ncdf(abs(diff) / se0))
    small = min(n_t * pp, n_c * pp, n_t * (1 - pp), n_c * (1 - pp)) < 5
    p_val = fisher_two_sided(x_t, n_t, x_c, n_c) if small else p_z
    # Small counts or a 0%/100% rate: Wald collapses (for example 0/63 vs 0/58 gives CI [0, 0]). Use Newcombe instead.
    edge = small or x_t in (0, n_t) or x_c in (0, n_c)
    lo, hi = newcombe(x_t, n_t, x_c, n_c, z) if edge else (diff - z * se, diff + z * se)
    # MDE from the control rate; if it is 0% or 100%, use the pooled rate, or the "rule of three" bound 3 / n
    p_m = p_c if 0 < p_c < 1 else pp if 0 < pp < 1 else min(0.5, 3 / (n_t + n_c))
    mde = (z + zb) * math.sqrt(p_m * (1 - p_m) * (1 / n_t + 1 / n_c))
    mm = o.get("min_meaningful_pp"); mm = mm / 100 if mm is not None else None
    res = dict(type="binary", rate_treatment=round(p_t, 5), rate_control=round(p_c, 5), diff_pp=round(diff * 100, 2),
               ci95_pp=[round(lo * 100, 2), round(hi * 100, 2)], relative_lift_pct=round(diff / p_c * 100, 1) if p_c else None,
               p_value=round(p_val, 5), test="fisher_exact" if small else "two_proportion_z",
               ci_method="newcombe" if edge else "wald", mde_pp_80power=round(mde * 100, 2),
               incremental_conversions_in_treatment=round(diff * n_t, 1),
               incremental_ci95=[round(lo * n_t, 1), round(hi * n_t, 1)])
    if o.get("delivered_share"):
        res["tot_diff_pp_if_reached"] = round(diff / o["delivered_share"] * 100, 2)
    res["verdict"] = verdict(diff, lo, hi, p_val, alpha, o.get("higher_is_better", True), mm, mde, o.get("window_complete", True))
    if x_t + x_c in (0, n_t + n_c):
        res["warning"] = "Every unit in both groups had the same outcome, so there is nothing to compare yet. Check the window, the KPI filter and the outcome mapping."
    return res

def continuous(o):
    need(o, "n_t", "mean_t", "sd_t", "n_c", "mean_c", "sd_c"); check_common(o); as_count(o, "n_t", "n_c")
    as_num(o, "mean_t", "sd_t", "mean_c", "sd_c")
    n_t, m_t, s_t, n_c, m_c, s_c = o["n_t"], o["mean_t"], o["sd_t"], o["n_c"], o["mean_c"], o["sd_c"]
    check(n_t > 1 and n_c > 1, "continuous: n_t and n_c must be greater than 1")
    check(all(isinstance(v, (int, float)) for v in (m_t, s_t, m_c, s_c)), "continuous: means and sds must be numbers")
    check(s_t >= 0 and s_c >= 0 and (s_t > 0 or s_c > 0), "continuous: sds must be >= 0 and not both 0")
    alpha = o.get("alpha", 0.05)
    diff = m_t - m_c
    se = math.sqrt(s_t ** 2 / n_t + s_c ** 2 / n_c) or 1e-12
    # Welch-Satterthwaite df; use a t quantile approximation via Cornish-Fisher for small df
    df = se ** 4 / ((s_t ** 2 / n_t) ** 2 / max(1, n_t - 1) + (s_c ** 2 / n_c) ** 2 / max(1, n_c - 1)) if s_t and s_c else n_t + n_c - 2
    z = ninv(1 - alpha / 2)
    tq = z + (z ** 3 + z) / (4 * df) + (5 * z ** 5 + 16 * z ** 3 + 3 * z) / (96 * df ** 2)
    t = diff / se
    # p from t via the same normal approximation adjusted for df
    tz = t * (1 - 1 / (4 * df)) / math.sqrt(1 + t * t / (2 * df))
    p_val = 2 * (1 - ncdf(abs(tz)))
    lo, hi = diff - tq * se, diff + tq * se
    mde = (z + ninv(0.8)) * se
    res = dict(type="continuous", mean_treatment=round(m_t, 5), mean_control=round(m_c, 5), diff=round(diff, 5),
               ci95=[round(lo, 5), round(hi, 5)], relative_lift_pct=round(diff / m_c * 100, 1) if m_c else None,
               p_value=round(p_val, 5), welch_df=round(df, 1), mde_80power=round(mde, 5),
               total_incremental_in_treatment=round(diff * n_t, 2))
    if o.get("delivered_share"):
        res["tot_diff_if_reached"] = round(diff / o["delivered_share"], 5)
    res["verdict"] = verdict(diff, lo, hi, p_val, alpha, o.get("higher_is_better", True), o.get("min_meaningful_abs"), mde, o.get("window_complete", True))
    return res

def srm(o):
    need(o, "n_t", "n_c", "expected_control_share"); as_count(o, "n_t", "n_c"); as_num(o, "expected_control_share")
    n_t, n_c, q = o["n_t"], o["n_c"], o["expected_control_share"]
    check(n_t >= 0 and n_c >= 0 and n_t + n_c > 0, "srm: n_t and n_c must be non-negative, not both 0")
    check(isinstance(q, (int, float)) and 0 < q < 1, "srm: expected_control_share must be between 0 and 1 (e.g. 0.10 for a 10% holdout)")
    n = n_t + n_c
    e_c, e_t = n * q, n * (1 - q)
    chi = (n_c - e_c) ** 2 / e_c + (n_t - e_t) ** 2 / e_t
    p = 2 * (1 - ncdf(math.sqrt(chi)))   # chi-square with 1 df
    return dict(type="srm", observed_control_share=round(n_c / n, 4), expected_control_share=q, chi_square=round(chi, 3),
                p_value=round(p, 5), srm_flag=p < 0.001,
                note="p < 0.001 means the split does not match the planned holdout; check eligibility/assignment before trusting results." if p < 0.001 else "Split matches the planned holdout.")

def sample_size(o):
    """Units needed so a two-sided test at `alpha` detects the minimum meaningful effect with `power`.
    Uses the baseline (control) variance for both groups, matching the MDE reported by binary()."""
    check_common(o)
    q, alpha, power = o.get("control_share"), o.get("alpha", 0.05), o.get("power", 0.8)
    check(isinstance(q, (int, float)) and 0 < q < 1, "sample_size: control_share must be between 0 and 1")
    check(isinstance(power, (int, float)) and 0.5 <= power < 1, "sample_size: power must be in [0.5, 1)")
    if "baseline_rate" in o:
        need(o, "min_meaningful_pp"); p0, d = o["baseline_rate"], o["min_meaningful_pp"] / 100
        check(isinstance(p0, (int, float)) and 0 < p0 < 1, "sample_size: baseline_rate must be between 0 and 1")
        var, unit = p0 * (1 - p0), "pp"
    else:
        need(o, "sd", "min_meaningful_abs"); var, d, unit = o["sd"] ** 2, o["min_meaningful_abs"], "abs"
        check(o["sd"] > 0, "sample_size: sd must be > 0")
    check(isinstance(d, (int, float)) and d > 0, "sample_size: the minimum meaningful effect must be > 0")
    k = (ninv(1 - alpha / 2) + ninv(power)) ** 2 * var / d ** 2
    n_total = math.ceil(k * (1 / (1 - q) + 1 / q))
    n_c = math.ceil(n_total * q)
    return dict(type="sample_size", n_total=n_total, n_control=n_c, n_treatment=n_total - n_c, control_share=q,
                alpha=alpha, power=power, min_meaningful_effect=o.get("min_meaningful_pp", o.get("min_meaningful_abs")), effect_unit=unit,
                note="Units per campaign send. Halving the effect you need to detect needs about 4x the units; a smaller control share needs more units in total.")


TESTS = {"binary": binary, "continuous": continuous, "srm": srm, "sample_size": sample_size}


def run(argv):
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__); return 0 if argv else 2
    if argv[0] == "--json":
        check(len(argv) == 2, "--json needs exactly one JSON argument")
        raw = argv[1]
    else:
        try:
            with open(argv[0]) as f: raw = f.read()
        except OSError as e:
            raise InputError(f"cannot read {argv[0]}: {e.strerror}")
    try:
        objs = json.loads(raw)
    except json.JSONDecodeError as e:
        raise InputError(f"invalid JSON: {e}")
    objs = objs if isinstance(objs, list) else [objs]
    out = []
    for o in objs:
        check(isinstance(o, dict), "each input must be a JSON object")
        check(o.get("type") in TESTS, f"type must be one of {', '.join(TESTS)} (got {o.get('type')!r})")
        r = TESTS[o["type"]](o)
        if "label" in o: r = {"label": o["label"], **r}
        out.append(r)
    print(json.dumps(out if len(out) > 1 else out[0], indent=1))
    return 0


def main():
    try:
        sys.exit(run(sys.argv[1:]))
    except InputError as e:
        print(f"error: {e}", file=sys.stderr); sys.exit(2)


if __name__ == "__main__":
    main()
