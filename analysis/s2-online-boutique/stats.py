import argparse
import csv
import math
import pathlib
import statistics as st
from functools import lru_cache

ROOT = pathlib.Path(__file__).resolve().parents[2]

METRICS = [("p50_ms", "Latency p50 (ms)"), ("p99_ms", "Latency p99 (ms)"), ("error_pct", "Error rate (%)"),
           ("agent_cpu_m", "Agent CPU, per node (m)"), ("agent_mem_mi", "Agent RAM, per node (MiB)"),
           ("cni_all_cpu_m", "All CNI pods CPU, 2 workers (m)"), ("cni_all_mem_mi", "All CNI pods RAM, 2 workers (MiB)"),
           ("host_cores_per_1k_rps", "Host CPU per 1,000 req/s (cores)"),
           ("jain_rps", "Jain's index, request rate"), ("jain_net", "Jain's index, bandwidth")]
PENDUKUNG = [("rps_total", "Request rate, all tenants (req/s, load check)"), ("app_cpu_m", "App pods CPU (m)"),
             ("host_worker_cores", "Host CPU worker (cores)"), ("host_worker2_cores", "Host CPU worker2 (cores)"),
             ("pod_mbps", "Pod traffic, all tenants (Mbit/s)")]


def num(v):
    try:
        x = float(v)
        return x if not math.isnan(x) else None
    except (TypeError, ValueError):
        return None


@lru_cache(maxsize=None)
def u_count(n1, n2, u):
    if u < 0:
        return 0
    if n1 == 0 or n2 == 0:
        return 1 if u == 0 else 0
    return u_count(n1 - 1, n2, u - n2) + u_count(n1, n2 - 1, u)


def mann_whitney(x, y):
    n1, n2 = len(x), len(y)
    if n1 == 0 or n2 == 0:
        return float("nan"), float("nan")
    allv = sorted((v, g) for g, vs in ((0, x), (1, y)) for v in vs)
    ranks, i = {}, 0
    rank_of = []
    while i < len(allv):
        j = i
        while j + 1 < len(allv) and allv[j + 1][0] == allv[i][0]:
            j += 1
        r = (i + j) / 2 + 1
        rank_of.extend([(allv[k], r) for k in range(i, j + 1)])
        i = j + 1
    r1 = sum(r for (v, g), r in rank_of if g == 0)
    u1 = r1 - n1 * (n1 + 1) / 2
    ties = len(set(v for v, _ in allv)) < len(allv)
    if not ties:
        total = math.comb(n1 + n2, n1)
        u_small = min(u1, n1 * n2 - u1)
        p = 2 * sum(u_count(n1, n2, k) for k in range(int(u_small) + 1)) / total
        return min(p, 1.0), u1
    n = n1 + n2
    counts = {}
    for v, _ in allv:
        counts[v] = counts.get(v, 0) + 1
    tie_term = sum(t ** 3 - t for t in counts.values()) / (n * (n - 1))
    sigma = math.sqrt(n1 * n2 / 12 * ((n + 1) - tie_term))
    if sigma == 0:
        return 1.0, u1
    z = (abs(u1 - n1 * n2 / 2) - 0.5) / sigma
    p = math.erfc(max(z, 0) / math.sqrt(2))
    return min(p, 1.0), u1


def jain(xs):
    xs = [x for x in xs if x is not None]
    if not xs or sum(x * x for x in xs) == 0:
        return float("nan")
    return sum(xs) ** 2 / (len(xs) * sum(x * x for x in xs))


def round_no(label):
    return int(label.lstrip("p")) if label.lstrip("p").isdigit() else 0


def fmt(x, d=2):
    return "—" if x is None or (isinstance(x, float) and math.isnan(x)) else f"{x:.{d}f}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="s2-online-boutique-v2")
    a = ap.parse_args()
    out = ROOT / "results/processed" / a.data
    rounds = list(csv.DictReader((out / "putaran.csv").open()))
    tenants = list(csv.DictReader((out / "tenant.csv").open()))

    def summary(key):
        vals = {c: [num(r.get(key)) for r in rounds if r["cni"] == c] for c in ("calico", "cilium")}
        vals = {c: [v for v in vs if v is not None] for c, vs in vals.items()}
        if not vals["calico"] or not vals["cilium"]:
            return None, None
        mc, ms = st.median(vals["calico"]), st.median(vals["cilium"])
        inst = {}
        for c in ("calico", "cilium"):
            groups = {}
            for r in rounds:
                v = num(r.get(key))
                if r["cni"] == c and v is not None and round_no(r["label"]) >= 1:
                    groups.setdefault((round_no(r["label"]) - 1) // 5 + 1, []).append(v)
            inst[c] = [st.median(groups[g]) for g in sorted(groups)]
        overlap = not (max(vals["calico"]) < min(vals["cilium"]) or max(vals["cilium"]) < min(vals["calico"]))
        row = {"metric": key, "calico_median": mc, "cilium_median": ms,
               "diff_pct": (ms - mc) / mc * 100 if mc else float("nan"),
               "calico_min": min(vals["calico"]), "calico_max": max(vals["calico"]),
               "cilium_min": min(vals["cilium"]), "cilium_max": max(vals["cilium"]),
               "ranges_overlap": "yes" if overlap else "no",
               "n_calico": len(vals["calico"]), "n_cilium": len(vals["cilium"])}
        for c in ("calico", "cilium"):
            for i, v in enumerate(inst[c], 1):
                row[f"{c}_inst{i}"] = v
        return row, vals

    def inst_cells(row):
        return " | ".join(" / ".join(fmt(row[k]) for k in row if k.startswith(f"{c}_inst"))
                          for c in ("calico", "cilium"))

    rows, md = [], ["# S2 Online Boutique Performance · Statistical checks", ""]
    md.append("| Metric | Calico median | Cilium median | Cilium vs Calico | Ranges overlap | Mann-Whitney p | "
              "Calico per installation | Cilium per installation |")
    md.append("|---|---|---|---|---|---|---|---|")
    for key, title in METRICS:
        row, vals = summary(key)
        if row is None:
            continue
        p, _ = mann_whitney(vals["calico"], vals["cilium"])
        row = {**row, "mw_p": p}
        rows.append(row)
        md.append(f"| {title} | {fmt(row['calico_median'])} | {fmt(row['cilium_median'])} | "
                  f"{fmt(row['diff_pct'], 1)}% | {row['ranges_overlap']} | {fmt(p, 3)} | {inst_cells(row)} |")

    drows = []
    md += ["", "Load check and supporting data (not compared, no verdict or p-value):", "",
           "| Value | Calico median [min–max] | Cilium median [min–max] | Cilium vs Calico | "
           "Calico per installation | Cilium per installation |", "|---|---|---|---|---|---|"]
    for key, title in PENDUKUNG:
        row, _ = summary(key)
        if row is None:
            continue
        drows.append(row)
        md.append(f"| {title} | {fmt(row['calico_median'])} [{fmt(row['calico_min'])}–{fmt(row['calico_max'])}] | "
                  f"{fmt(row['cilium_median'])} [{fmt(row['cilium_min'])}–{fmt(row['cilium_max'])}] | "
                  f"{fmt(row['diff_pct'], 1)}% | {inst_cells(row)} |")

    jrows = [{"cni": r["cni"], "label": r["label"], "jain_rps": num(r.get("jain_rps")),
              "jain_net": num(r.get("jain_net"))} for r in rounds]

    for name, data in (("statistik.csv", rows), ("pendukung.csv", drows), ("jain.csv", jrows)):
        with (out / name).open("w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(dict.fromkeys(k for d in data for k in d)), restval="")
            w.writeheader()
            for d in data:
                digits = 6 if "jain" in str(d.get("metric", "jain")) else 4
                w.writerow({k: (fmt(v, digits) if isinstance(v, float) else v) for k, v in d.items()})
    (out / "statistik.md").write_text("\n".join(md) + "\n")
    print("\n".join(md))


if __name__ == "__main__":
    main()
