import argparse
import csv
import math
import pathlib
import statistics as st
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "analysis/common"))
from uji_statistik import mann_whitney

PLACEMENTS = ("local", "cross")
LEVELS = ("L0", "L1", "L2", "L3", "Lmax")

KEY_METRICS = [
    ("p50_ms", "Victim p50 (ms)"),
    ("p99_ms", "Victim p99 (ms)"),
    ("w1_cores", "Worker 1 busy CPU (cores)"),
    ("w2_cores", "Worker 2 busy CPU (cores)"),
    ("w1_softirq_pct", "Worker 1 softirq (%)"),
    ("w2_softirq_pct", "Worker 2 softirq (%)"),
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
    ap.add_argument("--data", default="s4-interferensi-gcp")
    ap.add_argument("--src", default="")
    a = ap.parse_args()

    out = pathlib.Path(a.src) if a.src else (ROOT / "results/processed" / a.data)
    conds = list(csv.DictReader((out / "kondisi.csv").open()))

    stat_rows = []
    md = ["# S4 Inter-Tenant Interference — Statistical & Consistency Checks", ""]

    for pl in PLACEMENTS:
        md.append(f"## 1. {pl.capitalize()} placement — Mann-Whitney & per-installation medians")
        md.append("")
        md.append("| Level | Metric | Calico median | Cilium median | Cilium vs Calico | Overlap | MW p | Calico per install | Cilium per install |")
        md.append("|---|---|---|---|---|---|---|---|---|")
        for lv in LEVELS:
            for key, title in KEY_METRICS:
                rc = [r for r in conds if r["cni"] == "calico" and r["placement"] == pl and r["level"] == lv]
                rs = [r for r in conds if r["cni"] == "cilium" and r["placement"] == pl and r["level"] == lv]
                vc = [num(r.get(key)) for r in rc]
                vs = [num(r.get(key)) for r in rs]
                vc = [v for v in vc if v is not None]
                vs = [v for v in vs if v is not None]
                if not vc or not vs:
                    continue
                mc, ms = st.median(vc), st.median(vs)
                overlap = not (max(vc) < min(vs) or max(vs) < min(vc))
                diff = (ms - mc) / abs(mc) * 100.0 if mc != 0 else (0.0 if ms == 0 else float("nan"))
                p_val, _ = mann_whitney(vc, vs)
                ic = inst_medians(rc, key)
                is_ = inst_medians(rs, key)

                row = {
                    "placement": pl,
                    "level": lv,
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
                    f"| {lv} | {title} | {fmt(mc)} | {fmt(ms)} | {fmt(diff, 1)}% | "
                    f"{'yes' if overlap else 'no'} | {fmt(p_val, 3)} | "
                    f"{' / '.join(fmt(v) for v in ic)} | {' / '.join(fmt(v) for v in is_)} |"
                )
        md.append("")

    md.append("## 2. Load-matching validation (±5% tolerance)")
    md.append("")
    md.append("| Placement | Level | CNI | Target | Median achieved | Rounds within ±5% | HTTP errors > 0 |")
    md.append("|---|---|---|---|---|---|---|")
    for pl in PLACEMENTS:
        for lv in ("L0", "L1", "L2", "L3"):
            for cni in ("calico", "cilium"):
                rs = [r for r in conds if r["cni"] == cni and r["placement"] == pl and r["level"] == lv]
                if not rs:
                    continue
                errs = sum(1 for r in rs if (num(r.get("error_pct")) or 0.0) > 0.0)
                if lv == "L0":
                    qs = [num(r["actual_qps"]) for r in rs if num(r.get("actual_qps")) is not None]
                    ok_n = sum(1 for q in qs if abs(q - 1000.0) / 1000.0 <= 0.05)
                    md.append(f"| {pl} | L0 | {cni} | 1000.0 req/s | {fmt(st.median(qs), 1)} req/s | {ok_n}/{len(qs)} | {errs}/{len(rs)} |")
                else:
                    tgt = num(rs[0].get("target_gbps")) or 0.0
                    gs = [num(r["neighbour_gbps"]) for r in rs if num(r.get("neighbour_gbps")) is not None]
                    ok_n = sum(1 for g in gs if tgt > 0 and abs(g - tgt) / tgt <= 0.05)
                    md.append(f"| {pl} | {lv} | {cni} | {fmt(tgt, 2)} Gbit/s | {fmt(st.median(gs), 2)} Gbit/s | {ok_n}/{len(gs)} | {errs}/{len(rs)} |")
    md.append("")

    if stat_rows:
        max_inst = max((int(k.split("inst")[1]) for r in stat_rows for k in r if "inst" in k), default=0)
        fields = ["placement", "level", "metric", "n_calico", "calico_median", "n_cilium", "cilium_median",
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
    print(f"Statistik S4 selesai -> {out / 'statistik.md'}")


if __name__ == "__main__":
    main()
