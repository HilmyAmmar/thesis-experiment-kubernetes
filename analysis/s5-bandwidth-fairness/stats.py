import argparse
import csv
import math
import pathlib
import statistics as st
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "analysis/common"))
from uji_statistik import mann_whitney

CONDITIONS = ("unlim", "egress", "ingress")

KEY_METRICS = [
    ("jain_index", "Jain's Fairness Index (J)", 4),
    ("mean_abs_err_pct", "Mean abs. L2 rate error vs 1.50 Gbps (%)", 2),
    ("rtt_mean_ms", "Mean TCP RTT, 4-tenant mean (ms)", 2),
    ("retrans_total", "Total TCP retransmissions", 0),
    ("w1_cores_per_gbps", "Sender W1 CPU per Gbit/s (cores)", 3),
    ("w2_cores_per_gbps", "Receiver W2 CPU per Gbit/s (cores)", 3),
    ("w1_softirq_pct", "Sender W1 softirq (%)", 2),
    ("w2_softirq_pct", "Receiver W2 softirq (%)", 2),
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
    ap.add_argument("--data", default="s5-bandwidth-fairness-gcp")
    ap.add_argument("--src", default="")
    a = ap.parse_args()

    out = pathlib.Path(a.src) if a.src else (ROOT / "results/processed" / a.data)
    conds = list(csv.DictReader((out / "kondisi.csv").open()))
    tenants = list(csv.DictReader((out / "tenant.csv").open()))

    stat_rows = []
    md = ["# S5 Inter-Tenant Bandwidth Fairness — Statistical & Consistency Checks", ""]

    for cond in CONDITIONS:
        md.append(f"## 1. Condition `{cond}` — Mann-Whitney & per-installation medians")
        md.append("")
        md.append("| Metric | Calico median | Cilium median | Cilium vs Calico | Overlap | MW p | Calico per install | Cilium per install |")
        md.append("|---|---|---|---|---|---|---|---|")
        for key, title, dec in KEY_METRICS:
            if cond == "unlim" and key == "mean_abs_err_pct":
                continue
            rc = [r for r in conds if r["cni"] == "calico" and r["condition"] == cond]
            rs = [r for r in conds if r["cni"] == "cilium" and r["condition"] == cond]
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
                "condition": cond,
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

    md.append("## 2. Per-tenant conformance to the 1.50 Gbit/s L2 limit (1.432 Gbit/s TCP goodput)")
    md.append("")
    md.append("| Condition | CNI | Tenant | Streams | Median Gbps [min–max] | Median error % | Median RTT (ms) | Median retrans | Congestion |")
    md.append("|---|---|---|---|---|---|---|---|---|")
    for cond in ("egress", "ingress"):
        for cni in ("calico", "cilium"):
            for tk in ("t01", "t02", "t03", "t04"):
                rs = [r for r in tenants if r["cni"] == cni and r["condition"] == cond and r["tenant"] == tk]
                if not rs:
                    continue
                g = [num(r["rx_gbps"]) for r in rs if num(r.get("rx_gbps")) is not None]
                er = [num(r["target_err_pct"]) for r in rs if num(r.get("target_err_pct")) is not None]
                rt = [num(r["mean_rtt_ms"]) for r in rs if num(r.get("mean_rtt_ms")) is not None]
                rx = [num(r["retransmits"]) for r in rs if num(r.get("retransmits")) is not None]
                cc = sorted({r.get("congestion", "") for r in rs if r.get("congestion")})
                md.append(
                    f"| {cond} | {cni} | {tk} | {rs[0]['streams']} | "
                    f"{fmt(st.median(g), 3)} [{fmt(min(g), 3)}–{fmt(max(g), 3)}] | "
                    f"{fmt(st.median(er), 2)}% | "
                    f"{fmt(st.median(rt), 2)} | {fmt(st.median(rx), 0)} | {','.join(cc) or '—'} |"
                )
    md.append("")

    if stat_rows:
        max_inst = max((int(k.split("inst")[1]) for r in stat_rows for k in r if "inst" in k), default=0)
        fields = ["condition", "metric", "n_calico", "calico_median", "n_cilium", "cilium_median",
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
    print(f"Statistik S5 selesai -> {out / 'statistik.md'}")


if __name__ == "__main__":
    main()
