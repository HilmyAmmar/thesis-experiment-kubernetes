import argparse
import csv
import math
import pathlib
import statistics as st
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "analysis/common"))
from uji_statistik import mann_whitney

KEY_METRICS = [
    ("prop_deny_med_ms", "S3-M1 Propagation — deny (ms)", 1),
    ("prop_allow_med_ms", "S3-M1 Propagation — allow (ms)", 1),
    ("m2_p50_ms", "S3-M2 HTTP new-conn p50 (ms)", 2),
    ("m2_p99_ms", "S3-M2 HTTP new-conn p99 (ms)", 2),
    ("idle_agent_ram_mi", "S3-M4 Idle agent RAM, per node (MiB)", 1),
    ("idle_agent_cpu_m", "S3-M4 Idle agent CPU, per node (m)", 1),
    ("idle_all_cpu_m", "S3-M4 Idle all CNI pods CPU, 2 workers (m)", 1),
    ("idle_all_ram_mi", "S3-M4 Idle all CNI pods RAM, 2 workers (MiB)", 1),
    ("churn_agent_ram_mi", "S3-M4 Churn agent RAM, per node (MiB)", 1),
    ("churn_agent_cpu_m", "S3-M4 Churn agent CPU, per node (m)", 1),
    ("churn_all_cpu_m", "S3-M4 Churn all CNI pods CPU, 2 workers (m)", 1),
    ("churn_all_ram_mi", "S3-M4 Churn all CNI pods RAM, 2 workers (MiB)", 1),
    ("m5_ready_s", "S3-M5 Batch tenant readiness (s)", 2),
]

SLOPE_METRICS = [
    ("delta_ram_mi", "Agent RAM growth per node Δ(N_max − N_min) (MiB)", 2),
    ("ram_per_tenant_mi", "Agent RAM slope per node (MiB / tenant)", 3),
    ("delta_prop_deny_ms", "Deny propagation Δ(N_max − N_min) (ms)", 1),
    ("delta_prop_allow_ms", "Allow propagation Δ(N_max − N_min) (ms)", 1),
    ("delta_m2_p99_ms", "M2 new-conn p99 Δ(N_max − N_min) (ms)", 2),
    ("delta_m5_ready_s", "M5 readiness Δ(N_max − N_min) (s)", 2),
]


def num(v):
    try:
        x = float(v)
        return x if not math.isnan(x) else None
    except (TypeError, ValueError):
        return None


def fmt(x, d=2):
    return "—" if x is None or (isinstance(x, float) and math.isnan(x)) else f"{x:.{d}f}"


def inst_medians(rows, key):
    groups = {}
    for r in rows:
        v = num(r.get(key))
        inst = int(r.get("install", 0) or 0)
        if v is not None and inst >= 1:
            groups.setdefault(inst, []).append(v)
    return [st.median(groups[g]) for g in sorted(groups)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="s3-skalabilitas-networkpolicy-gcp")
    ap.add_argument("--src", default="")
    a = ap.parse_args()

    out = pathlib.Path(a.src) if a.src else (ROOT / "results/processed" / a.data)
    scales = list(csv.DictReader((out / "skala.csv").open()))
    trials = list(csv.DictReader((out / "trials-all.csv").open())) if (out / "trials-all.csv").exists() else []
    slopes = list(csv.DictReader((out / "putaran-slope.csv").open())) if (out / "putaran-slope.csv").exists() else []

    stat_rows = []
    md = ["# S3 Policy Scalability — Statistical, Scaling & Validity Checks", ""]

    n_values = sorted({int(r["n_tenants"]) for r in scales})
    for n_ten in n_values:
        md.append(f"## 1. Scale `N = {n_ten}` — Mann-Whitney & per-installation medians")
        md.append("")
        md.append("| Metric | Calico median | Cilium median | Cilium vs Calico | Overlap | MW p | Calico per install | Cilium per install |")
        md.append("|---|---|---|---|---|---|---|---|")
        for key, title, dec in KEY_METRICS:
            rc = [r for r in scales if r["cni"] == "calico" and int(r["n_tenants"]) == n_ten]
            rs = [r for r in scales if r["cni"] == "cilium" and int(r["n_tenants"]) == n_ten]
            vc = [num(r.get(key)) for r in rc if num(r.get(key)) is not None]
            vs = [num(r.get(key)) for r in rs if num(r.get(key)) is not None]
            if not vc or not vs:
                continue
            mc, ms = st.median(vc), st.median(vs)
            overlap = not (max(vc) < min(vs) or max(vs) < min(vc))
            diff = (ms - mc) / abs(mc) * 100.0 if abs(mc) >= 1e-3 else (0.0 if abs(ms) < 1e-3 else float("nan"))
            p_val, _ = mann_whitney(vc, vs)
            ic, is_ = inst_medians(rc, key), inst_medians(rs, key)

            row = {
                "group": f"N={n_ten}",
                "metric": key,
                "n_calico": len(vc),
                "calico_median": mc,
                "n_cilium": len(vs),
                "cilium_median": ms,
                "diff_pct": diff,
                "ranges_overlap": "yes" if overlap else "no",
                "mw_p": p_val,
            }
            for i, v in enumerate(ic, 1):
                row[f"calico_inst{i}"] = v
            for i, v in enumerate(is_, 1):
                row[f"cilium_inst{i}"] = v
            stat_rows.append(row)

            md.append(
                f"| {title} | {fmt(mc, dec)} | {fmt(ms, dec)} | {fmt(diff, 1)}% | "
                f"{'yes' if overlap else 'no'} | {fmt(p_val, 3)} | "
                f"{' / '.join(fmt(v, dec) for v in ic)} | {' / '.join(fmt(v, dec) for v in is_)} |"
            )
        md.append("")

    if slopes:
        n_lo, n_hi = slopes[0]["n_min"], slopes[0]["n_max"]
        md.append(f"## 2. Within-round scaling growth (`N = {n_lo} -> {n_hi}`), supporting (not compared)")
        md.append("")
        md.append("| Value | Calico median [min–max] | Cilium median [min–max] | Calico per install | Cilium per install |")
        md.append("|---|---|---|---|---|")
        for key, title, dec in SLOPE_METRICS:
            rc = [r for r in slopes if r["cni"] == "calico"]
            rs = [r for r in slopes if r["cni"] == "cilium"]
            vc = [num(r.get(key)) for r in rc if num(r.get(key)) is not None]
            vs = [num(r.get(key)) for r in rs if num(r.get(key)) is not None]
            if not vc or not vs:
                continue
            mc, ms = st.median(vc), st.median(vs)
            ic, is_ = inst_medians(rc, key), inst_medians(rs, key)
            md.append(
                f"| {title} | {fmt(mc, dec)} [{fmt(min(vc), dec)}–{fmt(max(vc), dec)}] | "
                f"{fmt(ms, dec)} [{fmt(min(vs), dec)}–{fmt(max(vs), dec)}] | "
                f"{' / '.join(fmt(v, dec) for v in ic)} | {' / '.join(fmt(v, dec) for v in is_)} |"
            )
        md.append("")

    n_first = n_values[0]
    asc_rows = [r for r in scales if int(r["n_tenants"]) == n_first and r["sweep_order"] == "asc"]
    desc_rows = [r for r in scales if int(r["n_tenants"]) == n_first and r["sweep_order"] == "desc"]
    if asc_rows and desc_rows:
        md.append(f"## 3. Sweep-order hysteresis check at `N = {n_first}` (`asc` fresh vs `desc` after larger N)")
        md.append("")
        md.append("| CNI | Metric | `asc` median (`N` first) | `desc` median (`N` after `50`) | `desc − asc` | MW p |")
        md.append("|---|---|---|---|---|---|")
        for cni in ("calico", "cilium"):
            for key, label, dec in (("idle_agent_ram_mi", "Idle agent RAM (MiB)", 1),
                                    ("prop_allow_med_ms", "Allow propagation (ms)", 1)):
                va = [num(r[key]) for r in asc_rows if r["cni"] == cni and num(r.get(key)) is not None]
                vd = [num(r[key]) for r in desc_rows if r["cni"] == cni and num(r.get(key)) is not None]
                if va and vd:
                    ma, md_v = st.median(va), st.median(vd)
                    pv, _ = mann_whitney(va, vd)
                    md.append(f"| {cni} | {label} | {fmt(ma, dec)} | {fmt(md_v, dec)} | {fmt(md_v - ma, dec)} | {fmt(pv, 3)} |")
        md.append("")

    md.append("## 4. Propagation trial validity & HTTP audit")
    md.append("")
    md.append("| CNI | `N` | Valid `deny` | Valid `allow` | `t1 < t0_after` count | Median probe step (ms) | M2 QPS [min–max] | M2 err % |")
    md.append("|---|---|---|---|---|---|---|---|")
    for cni in ("calico", "cilium"):
        for n_ten in n_values:
            tr_n = [t for t in trials if t["cni"] == cni and int(t["n_tenants"]) == n_ten]
            d_all = [t for t in tr_n if t["arah"] == "deny"]
            a_all = [t for t in tr_n if t["arah"] == "allow"]
            d_ok = sum(1 for t in d_all if int(t["valid"]) == 1)
            a_ok = sum(1 for t in a_all if int(t["valid"]) == 1)
            neg = sum(1 for t in tr_n if int(t["valid"]) == 1 and (num(t.get("propagasi_ms")) or 0.0) < 0.0)
            steps = [num(t.get("probe_step_ms")) for t in tr_n if num(t.get("probe_step_ms")) is not None]
            sc_n = [r for r in scales if r["cni"] == cni and int(r["n_tenants"]) == n_ten]
            m2q = [num(r["m2_qps"]) for r in sc_n if num(r.get("m2_qps")) is not None]
            m2e = max((num(r["m2_err_pct"]) or 0.0) for r in sc_n) if sc_n else 0.0
            md.append(
                f"| {cni} | {n_ten} | {d_ok}/{len(d_all)} | {a_ok}/{len(a_all)} | {neg} | "
                f"{fmt(st.median(steps) if steps else None, 2)} | "
                f"{fmt(st.median(m2q), 1)} [{fmt(min(m2q), 1)}–{fmt(max(m2q), 1)}] | {fmt(m2e, 2)}% |"
            )
    md.append("")

    if stat_rows:
        max_inst = max((int(k.split("inst")[1]) for r in stat_rows for k in r if "inst" in k), default=0)
        fields = ["group", "metric", "n_calico", "calico_median", "n_cilium", "cilium_median",
                  "diff_pct", "ranges_overlap", "mw_p"]
        fields += [f"calico_inst{i}" for i in range(1, max_inst + 1)]
        fields += [f"cilium_inst{i}" for i in range(1, max_inst + 1)]
        with (out / "statistik.csv").open("w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=fields)
            w.writeheader()
            for r in stat_rows:
                w.writerow({k: (f"{r[k]:.4f}" if isinstance(r.get(k), float) and not math.isnan(r[k]) else r.get(k, ""))
                            for k in fields})

    (out / "statistik.md").write_text("\n".join(md) + "\n")
    print(f"Statistik S3 selesai -> {out / 'statistik.md'}")


if __name__ == "__main__":
    main()
