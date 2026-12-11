import argparse
import csv
import json
import math
import pathlib
import re
import statistics as st
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "analysis/common"))
from uji_statistik import mann_whitney

CNIS = ("calico", "cilium")
NAME = {"calico": "Calico eBPF", "cilium": "Cilium eBPF"}
COLOR = {"calico": "#2a78d6", "cilium": "#eb6834"}
TEXT, MUTED, GRID, SURFACE = "#0b0b0b", "#52514e", "#e4e3df", "#fcfcfb"
PLACEMENTS = ("local", "cross")
PL_TITLE = {"local": "Local (same worker: W1 → W1)", "cross": "Cross-node (VXLAN: W1 → W2)"}
LEVELS = ("L0", "L1", "L2", "L3", "Lmax")
LOADED_LEVELS = ("L1", "L2", "L3", "Lmax")
MATCHED_LEVELS = ("L1", "L2", "L3")

SUMMARY_METRICS = [
    ("p50_ms", "Victim p50 (ms)", "lower"),
    ("p99_ms", "Victim p99 (ms)", "lower"),
    ("w1_cores", "Worker 1 busy CPU (cores)", "lower"),
    ("w2_cores", "Worker 2 busy CPU (cores)", "lower"),
    ("w1_softirq_pct", "Worker 1 softirq (%)", "lower"),
    ("w2_softirq_pct", "Worker 2 softirq (%)", "lower"),
]

CHECK_METRICS = [
    ("neighbour_gbps", "Neighbour throughput delivered (Gbit/s)"),
    ("actual_qps", "Victim achieved QPS"),
    ("error_pct", "Victim HTTP error (%)"),
    ("victim_retrans_pct", "Victim TCP retrans (%)"),
    ("net_drops", "Interface packet drops"),
]


def read_rows(path):
    return list(csv.DictReader(path.open())) if path.exists() else []


def round_no(label):
    s = label.lstrip("p")
    return int(s) if s.isdigit() else 0


def install_no(label):
    n = round_no(label)
    return (n - 1) // 5 + 1 if n >= 1 else 1


def fortio_metrics(path):
    j = json.loads(path.read_text())
    dh = j["DurationHistogram"]
    cnt = int(dh.get("Count", 0))
    ok200 = int(j.get("RetCodes", {}).get("200", 0))
    err_pct = 100.0 * (cnt - ok200) / cnt if cnt > 0 else float("nan")
    pcts = {float(p["Percentile"]): float(p["Value"]) * 1000.0 for p in dh.get("Percentiles", [])}
    return {
        "requests": cnt,
        "actual_qps": float(j.get("ActualQPS", float("nan"))),
        "error_pct": err_pct,
        "p50_ms": pcts.get(50.0, float("nan")),
        "p99_ms": pcts.get(99.0, float("nan")),
    }


def iperf_metrics(path, fortio_s_ms, fortio_e_ms, ip_s_ms):
    j = json.loads(path.read_text())
    srv = j.get("server_output_json") or {}
    ivs = srv.get("intervals") or j.get("intervals") or []
    rel_s = max(0.0, (fortio_s_ms - ip_s_ms) / 1000.0)
    rel_e = (fortio_e_ms - ip_s_ms) / 1000.0

    tot_bytes, tot_secs = 0.0, 0.0
    for iv in ivs:
        sm = iv.get("sum", {})
        a, b = float(sm.get("start", 0.0)), float(sm.get("end", 0.0))
        mid = 0.5 * (a + b)
        if rel_s <= mid <= rel_e and (b - a) > 0:
            tot_bytes += float(sm.get("bytes", 0.0))
            tot_secs += float(sm.get("seconds", b - a))

    if tot_secs > 0:
        gbps = 8.0 * tot_bytes / tot_secs / 1e9
    else:
        end_rx = (srv.get("end", {}).get("sum_received") or j.get("end", {}).get("sum_received") or {})
        gbps = float(end_rx.get("bits_per_second", float("nan"))) / 1e9
        tot_secs = float(end_rx.get("seconds", 0.0))

    retrans = int(j.get("end", {}).get("sum_sent", {}).get("retransmits", 0))
    return {"neighbour_gbps": gbps, "overlap_s": tot_secs, "neighbour_retrans": retrans}


def cpu_window(d, s_ms, e_ms):
    out = {"w1_cores": float("nan"), "w2_cores": float("nan"),
           "w1_softirq_pct": float("nan"), "w2_softirq_pct": float("nan")}
    cols = ("user", "nice", "system", "idle", "iowait", "irq", "softirq", "steal")
    for f in sorted(d.glob("cpu*.csv")):
        rs = [r for r in read_rows(f) if (s_ms - 500) <= int(r["waktu_ms"]) <= (e_ms + 500)]
        if len(rs) < 2:
            continue
        tot0 = sum(int(rs[0][k]) for k in cols)
        tot1 = sum(int(rs[-1][k]) for k in cols)
        dt = tot1 - tot0
        if dt <= 0:
            continue
        di = (int(rs[-1]["idle"]) + int(rs[-1]["iowait"])) - (int(rs[0]["idle"]) + int(rs[0]["iowait"]))
        dsq = int(rs[-1]["softirq"]) - int(rs[0]["softirq"])
        ncpu = int(rs[0].get("ncpu", 4))
        cores = (dt - di) / dt * ncpu
        sq_pct = 100.0 * dsq / dt
        if f.name == "cpu.csv" or f.stem.endswith("-worker"):
            out["w1_cores"], out["w1_softirq_pct"] = cores, sq_pct
        elif f.stem.endswith("-worker2"):
            out["w2_cores"], out["w2_softirq_pct"] = cores, sq_pct
    return out


def net_window(d, s_ms, e_ms):
    drops, found = 0, False
    for f in sorted(d.glob("net-*.csv")):
        by_if = {}
        for r in read_rows(f):
            t = int(r["waktu_ms"])
            if (s_ms - 500) <= t <= (e_ms + 500):
                by_if.setdefault(r["iface"], []).append(r)
        for iface, rs in by_if.items():
            if len(rs) < 2:
                continue
            found = True
            drops += (int(rs[-1]["rx_drop"]) - int(rs[0]["rx_drop"])) + (int(rs[-1]["tx_drop"]) - int(rs[0]["tx_drop"]))
    return {"net_drops": drops if found else float("nan")}


def parse_round(d):
    meta = (d / "meta.txt").read_text()
    cni = re.search(r"^cni *: (\S+)", meta, re.M).group(1)
    label = re.search(r"^label *: (\S+)", meta, re.M).group(1)
    inst = install_no(label)

    raw_conds = []
    for r in read_rows(d / "kondisi.csv"):
        pl, lv = r["placement"], r["level"]
        s_ms, e_ms = int(r["mulai_ms"]), int(r["selesai_ms"])
        target_gbps = int(r["target_bps"]) / 1e9 if int(r["target_bps"]) > 0 else 0.0
        row = {
            "cni": cni,
            "label": label,
            "install": inst,
            "run": d.name,
            "placement": pl,
            "level": lv,
            "target_gbps": target_gbps,
        }
        row.update(fortio_metrics(d / r["fortio_file"]))

        if r.get("out_sebelum") and r.get("out_sesudah"):
            d_out = int(r["out_sesudah"]) - int(r["out_sebelum"])
            d_ret = int(r["retrans_sesudah"]) - int(r["retrans_sebelum"])
            row["victim_retrans_pct"] = 100.0 * d_ret / d_out if d_out > 0 else 0.0
        else:
            row["victim_retrans_pct"] = float("nan")

        if lv == "L0":
            row.update({"neighbour_gbps": 0.0, "overlap_s": (e_ms - s_ms) / 1000.0,
                        "neighbour_retrans": 0, "target_err_pct": 0.0})
        else:
            ipm = iperf_metrics(d / r["iperf_file"], s_ms, e_ms, int(r["ip_mulai_ms"]))
            row.update(ipm)
            row["target_err_pct"] = ((ipm["neighbour_gbps"] - target_gbps) / target_gbps * 100.0
                                     if target_gbps > 0 else float("nan"))

        row.update(cpu_window(d, s_ms, e_ms))
        row.update(net_window(d, s_ms, e_ms))
        raw_conds.append(row)

    return raw_conds


def fmt_num(x, d=2):
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return ""
    if isinstance(x, int):
        return str(x)
    return f"{x:.{d}f}"


def fmt_disp(x, d=2):
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return "—"
    return f"{x:.{d}f}"


def write_csv(path, rows_list, fieldnames):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        for r in rows_list:
            w.writerow({k: (fmt_num(r.get(k), 4) if isinstance(r.get(k), float) else r.get(k, "")) for k in fieldnames})


def summarize(conds, is_uji=False):
    summary_rows = []
    for pl in PLACEMENTS:
        for lv in LEVELS:
            for key, title, direction in SUMMARY_METRICS:
                vals = {}
                for c in CNIS:
                    vs = [r[key] for r in conds if r["cni"] == c and r["placement"] == pl and r["level"] == lv
                          and isinstance(r.get(key), (int, float)) and not math.isnan(r[key])]
                    vals[c] = vs
                if not vals["calico"] or not vals["cilium"]:
                    continue
                vc, vs = vals["calico"], vals["cilium"]
                mc, lo_c, hi_c = st.median(vc), min(vc), max(vc)
                ms, lo_s, hi_s = st.median(vs), min(vs), max(vs)
                overlap = not (hi_c < lo_s or hi_s < lo_c)
                diff_pct = (ms - mc) / abs(mc) * 100.0 if mc != 0 else (0.0 if ms == 0 else float("nan"))
                p_val, _ = mann_whitney(vc, vs)

                if is_uji or len(vc) < 3 or len(vs) < 3:
                    verdict = "n<3"
                elif direction == "check":
                    verdict = "check"
                elif not overlap:
                    if direction == "lower":
                        verdict = "Calico" if hi_c < lo_s else "Cilium"
                    else:
                        verdict = "Calico" if lo_c > hi_s else "Cilium"
                elif p_val < 0.05 and mc != ms:
                    better = ("Calico" if mc < ms else "Cilium") if direction == "lower" else ("Calico" if mc > ms else "Cilium")
                    verdict = f"tendency: {better}"
                else:
                    verdict = "equivalent"

                summary_rows.append({
                    "placement": pl,
                    "level": lv,
                    "metric": key,
                    "title": title,
                    "n_calico": len(vc),
                    "calico_median": mc,
                    "calico_min": lo_c,
                    "calico_max": hi_c,
                    "n_cilium": len(vs),
                    "cilium_median": ms,
                    "cilium_min": lo_s,
                    "cilium_max": hi_s,
                    "diff_pct": diff_pct,
                    "ranges_overlap": "yes" if overlap else "no",
                    "mw_p": p_val,
                    "verdict": verdict,
                })
    return summary_rows


def summarize_checks(conds):
    rows = []
    for pl in PLACEMENTS:
        for lv in LEVELS:
            for key, title in CHECK_METRICS:
                if lv == "L0" and key == "neighbour_gbps":
                    continue
                row = {"placement": pl, "level": lv, "metric": key, "title": title}
                for c in CNIS:
                    vs = [r[key] for r in conds if r["cni"] == c and r["placement"] == pl and r["level"] == lv
                          and isinstance(r.get(key), (int, float)) and not math.isnan(r[key])]
                    row[f"n_{c}"] = len(vs)
                    row[f"{c}_median"] = float(st.median(vs)) if vs else float("nan")
                    row[f"{c}_min"] = float(min(vs)) if vs else float("nan")
                    row[f"{c}_max"] = float(max(vs)) if vs else float("nan")
                rows.append(row)
    return rows


def write_markdown(path, summary_rows, check_rows):
    lines = ["# S4 Inter-Tenant Interference — Summary Tables", ""]
    for pl in PLACEMENTS:
        lines.append(f"## {PL_TITLE[pl]}")
        lines.append("")
        lines.append("| Level | Metric | Calico median [min–max] | Cilium median [min–max] | Cilium vs Calico | Overlap | MW p | Reading |")
        lines.append("|---|---|---|---|---|---|---|---|")
        for r in [x for x in summary_rows if x["placement"] == pl]:
            c_str = f"{fmt_disp(r['calico_median'])} [{fmt_disp(r['calico_min'])}–{fmt_disp(r['calico_max'])}]"
            s_str = f"{fmt_disp(r['cilium_median'])} [{fmt_disp(r['cilium_min'])}–{fmt_disp(r['cilium_max'])}]"
            d_str = f"{fmt_disp(r['diff_pct'], 1)}%" if not math.isnan(r["diff_pct"]) else "—"
            lines.append(f"| {r['level']} | {r['title']} | {c_str} | {s_str} | {d_str} | "
                         f"{r['ranges_overlap']} | {fmt_disp(r['mw_p'], 3)} | {r['verdict']} |")
        lines.append("")
    lines += ["## Validity checks (not compared, no verdict or p-value)", "",
              "| Placement | Level | Check | Calico median [min–max] | Cilium median [min–max] |",
              "|---|---|---|---|---|"]
    for r in check_rows:
        cells = [f"{fmt_disp(r[f'{c}_median'])} [{fmt_disp(r[f'{c}_min'])}–{fmt_disp(r[f'{c}_max'])}]" for c in CNIS]
        lines.append(f"| {r['placement']} | {r['level']} | {r['title']} | {cells[0]} | {cells[1]} |")
    lines.append("")
    path.write_text("\n".join(lines) + "\n")



def style_ax(ax):
    ax.set_facecolor(SURFACE)
    ax.tick_params(colors=MUTED, labelsize=8, length=0)
    ax.grid(axis="y", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    for s in ("top", "right", "left"):
        ax.spines[s].set_visible(False)
    ax.spines["bottom"].set_color(GRID)


def fmt_bar(v):
    a = abs(v)
    if a >= 1000:
        return f"{v:,.0f}"
    if a >= 100:
        return f"{v:.0f}"
    if a >= 10:
        return f"{v:.1f}"
    return f"{v:.2f}"


def draw_grouped_bars(ax, conds, pl, levels, key, ylabel, title):
    style_ax(ax)
    w = 0.36
    rng = np.random.default_rng(42)
    all_vals = []
    for i, lv in enumerate(levels):
        for cni, off in (("calico", -w / 2), ("cilium", w / 2)):
            ys = [r[key] for r in conds if r["cni"] == cni and r["placement"] == pl and r["level"] == lv
                  and isinstance(r.get(key), (int, float)) and not math.isnan(r[key])]
            if not ys:
                continue
            arr = np.asarray(ys, float)
            all_vals.extend(ys)
            med, lo, hi = float(np.median(arr)), float(arr.min()), float(arr.max())
            ax.bar(i + off, med, w * 0.9, color=COLOR[cni], alpha=0.88, zorder=2)
            ax.errorbar(i + off, med, yerr=[[max(0.0, med - lo)], [max(0.0, hi - med)]],
                        fmt="none", ecolor=TEXT, elinewidth=0.9, capsize=2.5, alpha=0.7, zorder=4)
            if len(arr) > 1:
                jit = rng.uniform(-w * 0.18, w * 0.18, size=len(arr))
                ax.scatter(np.full(len(arr), i + off) + jit, arr, s=11, color=TEXT, alpha=0.35, linewidths=0, zorder=3)
            ax.annotate(fmt_bar(med), (i + off, max(hi, 0.0)), xytext=(0, 3), textcoords="offset points",
                        ha="center", va="bottom", fontsize=6.8, color=TEXT)

    lo_all = min(all_vals, default=0.0)
    hi_all = max(all_vals, default=1.0)
    ymin = min(0.0, lo_all * 1.15)
    ymax = hi_all * 1.22 if hi_all > 0 else 1.0
    if ymin < 0:
        ax.axhline(0, color=MUTED, linewidth=0.7, linestyle="--", zorder=1)
    ax.set_ylim(ymin, ymax if ymax > ymin else ymin + 1.0)
    ax.set_xticks(range(len(levels)), levels, color=MUTED, fontsize=8)
    ax.set_ylabel(ylabel, color=MUTED, fontsize=8)
    ax.set_title(title, fontsize=9, fontweight="bold", color=TEXT, loc="left", pad=6)


def add_legend(fig, y=0.99):
    handles = [plt.Rectangle((0, 0), 1, 1, color=COLOR[c]) for c in CNIS]
    fig.legend(handles, [NAME[c] for c in CNIS], loc="upper right", frameon=False,
               fontsize=8.5, ncol=2, labelcolor=TEXT, bbox_to_anchor=(0.99, y))


def make_charts(conds, chart_dir):
    chart_dir.mkdir(parents=True, exist_ok=True)

    fig, axes = plt.subplots(2, 3, figsize=(12.5, 6.8), facecolor=SURFACE)
    for row_i, pl in enumerate(PLACEMENTS):
        p_short = "Local" if pl == "local" else "Cross"
        draw_grouped_bars(axes[row_i, 0], conds, pl, LEVELS, "p50_ms", "ms", f"{p_short} · Victim p50")
        draw_grouped_bars(axes[row_i, 1], conds, pl, LEVELS, "p99_ms", "ms", f"{p_short} · Victim p99")
        draw_grouped_bars(axes[row_i, 2], conds, pl, LEVELS, "w1_softirq_pct", "% of node CPU",
                          f"{p_short} · Worker 1 softirq")
    fig.suptitle("S4 Inter-Tenant Interference — Overview", fontsize=11, fontweight="bold",
                 color=TEXT, x=0.01, y=0.99, ha="left")
    add_legend(fig, y=0.995)
    fig.tight_layout(rect=(0, 0, 1, 0.95))
    fig.savefig(chart_dir / "s2-overview.png", dpi=180)
    plt.close(fig)

    fig, axes = plt.subplots(1, 2, figsize=(11.0, 4.2), facecolor=SURFACE)
    for ax, pl in zip(axes, PLACEMENTS):
        style_ax(ax)
        ax.grid(axis="x", color=GRID, linewidth=0.6)
        for cni in CNIS:
            xs_m, ys_m, xlo, xhi, ylo, yhi = [], [], [], [], [], []
            for lv in ("L0", "L1", "L2", "L3"):
                rs = [r for r in conds if r["cni"] == cni and r["placement"] == pl and r["level"] == lv
                      and not math.isnan(r["p99_ms"]) and not math.isnan(r["neighbour_gbps"])]
                if not rs:
                    continue
                gx = [r["neighbour_gbps"] for r in rs]
                gy = [r["p99_ms"] for r in rs]
                xm, ym = st.median(gx), st.median(gy)
                xs_m.append(xm); ys_m.append(ym)
                xlo.append(xm - min(gx)); xhi.append(max(gx) - xm)
                ylo.append(ym - min(gy)); yhi.append(max(gy) - ym)
            if xs_m:
                ax.errorbar(xs_m, ys_m, xerr=[xlo, xhi], yerr=[ylo, yhi], fmt="-o", color=COLOR[cni],
                            markersize=5.5, linewidth=1.6, elinewidth=0.9, capsize=2.5, label=NAME[cni], zorder=3)
            rs_max = [r for r in conds if r["cni"] == cni and r["placement"] == pl and r["level"] == "Lmax"
                      and not math.isnan(r["p99_ms"]) and not math.isnan(r["neighbour_gbps"])]
            if rs_max:
                gx = [r["neighbour_gbps"] for r in rs_max]
                gy = [r["p99_ms"] for r in rs_max]
                xm, ym = st.median(gx), st.median(gy)
                if xs_m:
                    ax.plot([xs_m[-1], xm], [ys_m[-1], ym], linestyle=":", linewidth=1.1, color=COLOR[cni], alpha=0.8)
                ax.errorbar([xm], [ym],
                            xerr=[[xm - min(gx)], [max(gx) - xm]],
                            yerr=[[ym - min(gy)], [max(gy) - ym]],
                            fmt="s", mfc=SURFACE, mec=COLOR[cni], mew=1.6, ecolor=COLOR[cni],
                            markersize=6, elinewidth=0.9, capsize=2.5, zorder=4)
                ax.annotate("Lmax", (xm, ym), xytext=(4, 4), textcoords="offset points",
                            fontsize=7, color=COLOR[cni])
        ax.set_ylim(bottom=0)
        ax.set_xlabel("Delivered neighbour throughput (Gbit/s)", color=MUTED, fontsize=8.5)
        ax.set_ylabel("Victim p99 (ms)", color=MUTED, fontsize=8.5)
        ax.set_title(PL_TITLE[pl], fontsize=9.5, fontweight="bold", color=TEXT, loc="left", pad=6)
    fig.suptitle("S4 · Victim p99 vs Delivered Neighbour Bitrate (L0 at 0 Gbit/s, open square = uncapped Lmax)",
                 fontsize=10.5, fontweight="bold", color=TEXT, x=0.01, y=0.99, ha="left")
    add_legend(fig, y=0.995)
    fig.tight_layout(rect=(0, 0, 1, 0.93))
    fig.savefig(chart_dir / "s2-curve.png", dpi=180)
    plt.close(fig)

    for pl in PLACEMENTS:
        fig, axes = plt.subplots(2, 3, figsize=(12.5, 6.8), facecolor=SURFACE)
        draw_grouped_bars(axes[0, 0], conds, pl, LEVELS, "p50_ms", "ms", "1. Victim p50")
        draw_grouped_bars(axes[0, 1], conds, pl, LEVELS, "p99_ms", "ms", "2. Victim p99")
        draw_grouped_bars(axes[0, 2], conds, pl, LEVELS, "w1_cores", "cores", "3. Worker 1 busy CPU")
        draw_grouped_bars(axes[1, 0], conds, pl, LEVELS, "w2_cores", "cores", "4. Worker 2 busy CPU")
        draw_grouped_bars(axes[1, 1], conds, pl, LEVELS, "w1_softirq_pct", "% of node CPU", "5. Worker 1 softirq")
        draw_grouped_bars(axes[1, 2], conds, pl, LEVELS, "w2_softirq_pct", "% of node CPU", "6. Worker 2 softirq")
        fig.suptitle(f"S4 Inter-Tenant Interference — {PL_TITLE[pl]}", fontsize=11, fontweight="bold",
                     color=TEXT, x=0.01, y=0.99, ha="left")
        add_legend(fig, y=0.995)
        fig.tight_layout(rect=(0, 0, 1, 0.95))
        fig.savefig(chart_dir / f"s2-{pl}.png", dpi=180)
        plt.close(fig)


def print_ringkas(round_dir):
    conds = parse_round(pathlib.Path(round_dir))
    print(f"Ringkasan S4 {conds[0]['cni']} {conds[0]['label']}:")
    for r in conds:
        print(f"  {r['placement']:5s} {r['level']:4s} | p50={r['p50_ms']:6.2f}ms p99={r['p99_ms']:6.2f}ms | "
              f"w1={fmt_disp(r['w1_cores'])} w2={fmt_disp(r['w2_cores'])} cores "
              f"w1_sirq={fmt_disp(r['w1_softirq_pct'],1)}% w2_sirq={fmt_disp(r['w2_softirq_pct'],1)}% | "
              f"qps={r['actual_qps']:6.1f} err={fmt_disp(r['error_pct'])}% nb={r['neighbour_gbps']:5.2f}Gbps "
              f"retrans={fmt_disp(r['victim_retrans_pct'])}% drops={fmt_num(r['net_drops'])}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ringkas", help="Print a concise summary for a single round directory")
    ap.add_argument("--data", default="s4-interferensi-gcp", help="Dataset directory name under results/raw/")
    ap.add_argument("--out", default="", help="Output directory (default: results/processed/<data>)")
    ap.add_argument("--uji", action="store_true", help="Include dry-run (*-uji) directories and suppress verdicts")
    a = ap.parse_args()

    if a.ringkas:
        print_ringkas(a.ringkas)
        return

    raw_root = ROOT / "results/raw" / a.data
    out_dir = pathlib.Path(a.out) if a.out else (ROOT / "results/processed" / a.data)
    pattern = "*-uji" if a.uji else "*-p[0-9]*"

    all_conds, n_rounds = [], 0
    for cni in CNIS:
        cdir = raw_root / cni
        if not cdir.exists():
            continue
        dirs = sorted([p for p in cdir.glob(pattern) if (p / "DONE").exists()],
                      key=lambda p: (round_no(p.name.split("-")[-1]), p.name))
        for d in dirs:
            all_conds.extend(parse_round(d))
            n_rounds += 1

    if not all_conds:
        raise SystemExit(f"Tidak ada putaran selesai di {raw_root} (pola {pattern})")

    cond_fields = [
        "cni", "label", "install", "run", "placement", "level", "target_gbps",
        "p50_ms", "p99_ms", "w1_cores", "w2_cores", "w1_softirq_pct", "w2_softirq_pct",
        "requests", "actual_qps", "error_pct", "victim_retrans_pct",
        "neighbour_gbps", "target_err_pct", "overlap_s", "neighbour_retrans", "net_drops",
    ]
    check_fields = ["placement", "level", "metric", "title"] + [
        f"{p}{c}{s}" for c in CNIS for p, s in (("n_", ""), ("", "_median"), ("", "_min"), ("", "_max"))]
    sum_fields = [
        "placement", "level", "metric", "title",
        "n_calico", "calico_median", "calico_min", "calico_max",
        "n_cilium", "cilium_median", "cilium_min", "cilium_max",
        "diff_pct", "ranges_overlap", "mw_p", "verdict",
    ]

    summary_rows = summarize(all_conds, is_uji=a.uji)
    check_rows = summarize_checks(all_conds)
    write_csv(out_dir / "kondisi.csv", all_conds, cond_fields)
    write_csv(out_dir / "ringkasan.csv", summary_rows, sum_fields)
    write_csv(out_dir / "pendukung.csv", check_rows, check_fields)
    write_markdown(out_dir / "tabel.md", summary_rows, check_rows)
    make_charts(all_conds, out_dir / "charts")
    print(f"Analisis S4 selesai -> {out_dir} ({n_rounds} putaran total)")


if __name__ == "__main__":
    main()
