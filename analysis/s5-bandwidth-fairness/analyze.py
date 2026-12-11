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
from uji_statistik import jain, mann_whitney

CNIS = ("calico", "cilium")
NAME = {"calico": "Calico eBPF", "cilium": "Cilium eBPF"}
COLOR = {"calico": "#2a78d6", "cilium": "#eb6834"}
TEXT, MUTED, GRID, SURFACE = "#0b0b0b", "#52514e", "#e4e3df", "#fcfcfb"
CONDITIONS = ("unlim", "egress", "ingress")
LIMITED_CONDS = ("egress", "ingress")
COND_LABEL = {"unlim": "Unlimited\n(no limiter)", "egress": "Egress limit\n(1.5 Gbit/s)", "ingress": "Ingress limit\n(1.5 Gbit/s)"}
COND_TITLE = {
    "unlim": "Condition 1: Unlimited (TCP CUBIC without bandwidth annotations)",
    "egress": "Condition 2: Egress Limit (kubernetes.io/egress-bandwidth: 1500M on W1 clients)",
    "ingress": "Condition 3: Ingress Limit (kubernetes.io/ingress-bandwidth: 1500M on W2 servers)",
}
TENANTS = ("01", "02", "03", "04")
L2_TO_TCP_GOODPUT = 1398.0 / 1464.0

SUMMARY_METRICS = [
    ("jain_index", "Jain's Fairness Index (J)", "higher"),
    ("mean_abs_err_pct", "Mean abs. L2 rate error vs 1.50 Gbps (%)", "lower"),
    ("rtt_mean_ms", "Mean TCP RTT, 4-tenant mean (ms)", "lower"),
    ("retrans_total", "Total TCP retransmissions", "lower"),
    ("w1_cores_per_gbps", "Sender W1 CPU per Gbit/s (cores)", "lower"),
    ("w2_cores_per_gbps", "Receiver W2 CPU per Gbit/s (cores)", "lower"),
    ("w1_softirq_pct", "Sender W1 softirq (%)", "lower"),
    ("w2_softirq_pct", "Receiver W2 softirq (%)", "lower"),
]

SUPPORT_METRICS = [
    ("total_rx_gbps", "Total throughput, 4 tenants (Gbit/s)"),
    ("t01_gbps", "Aggressive tenant-01 (-P 8) (Gbit/s)"),
    ("normal_mean_gbps", "Normal tenants 02..04 (-P 1) mean (Gbit/s)"),
    ("t01_share_pct", "Tenant-01 share of total (%)"),
    ("rtt_t01_ms", "Mean TCP RTT, tenant-01 (ms)"),
    ("retrans_t01", "Tenant-01 TCP retransmissions"),
    ("w1_cores", "Sender W1 busy CPU (cores)"),
    ("w2_cores", "Receiver W2 busy CPU (cores)"),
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


def parse_iperf_tenant(path, target_gbps):
    j = json.loads(path.read_text())
    end = j["end"]
    srv = j.get("server_output_json") or {}
    srv_end = srv.get("end", {}).get("sum_received")
    rx_obj = srv_end or end.get("sum_received") or {}
    tx_obj = end.get("sum_sent") or {}

    rx_gbps = float(rx_obj.get("bits_per_second", float("nan"))) / 1e9
    tx_gbps = float(tx_obj.get("bits_per_second", float("nan"))) / 1e9
    retrans = int(tx_obj.get("retransmits", 0))
    cc = end.get("sender_tcp_congestion", "")

    streams = end.get("streams", [])
    w_rtt, w_bytes, max_rtt_us = 0.0, 0.0, 0.0
    for s in streams:
        snd = s.get("sender") or {}
        b = float(snd.get("bytes", 0.0))
        mr = float(snd.get("mean_rtt", 0.0))
        xr = float(snd.get("max_rtt", 0.0))
        if b > 0 and mr > 0:
            w_rtt += b * mr
            w_bytes += b
        if xr > max_rtt_us:
            max_rtt_us = xr
    mean_rtt_ms = (w_rtt / w_bytes / 1000.0) if w_bytes > 0 else float("nan")
    max_rtt_ms = max_rtt_us / 1000.0 if max_rtt_us > 0 else float("nan")

    eff_target_gbps = target_gbps * L2_TO_TCP_GOODPUT
    err_pct = (rx_gbps - eff_target_gbps) / eff_target_gbps * 100.0 if eff_target_gbps > 0 else float("nan")
    return {
        "rx_gbps": rx_gbps,
        "tx_gbps": tx_gbps,
        "target_err_pct": err_pct,
        "abs_target_err_pct": abs(err_pct) if not math.isnan(err_pct) else float("nan"),
        "mean_rtt_ms": mean_rtt_ms,
        "max_rtt_ms": max_rtt_ms,
        "retransmits": retrans,
        "congestion": cc,
    }


def cpu_window(d, s_ms, e_ms):
    out = {"w1_cores": float("nan"), "w2_cores": float("nan"),
           "w1_softirq_pct": float("nan"), "w2_softirq_pct": float("nan")}
    cols = ("user", "nice", "system", "idle", "iowait", "irq", "softirq", "steal")
    for f in sorted(d.glob("cpu*.csv")):
        rs = [r for r in read_rows(f) if (s_ms - 500) <= int(r["waktu_ms"]) <= (e_ms + 500)]
        if len(rs) < 2:
            continue
        dt = sum(int(rs[-1][k]) for k in cols) - sum(int(rs[0][k]) for k in cols)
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

    cond_rows, ten_rows = [], []
    for r in read_rows(d / "kondisi.csv"):
        cond = r["condition"]
        tgt_gbps = int(r["target_bps"]) / 1e9 if int(r["target_bps"]) > 0 else 0.0
        s_ukur, e_ms = int(r["mulai_ukur_ms"]), int(r["selesai_ms"])

        t_list = []
        for nn in TENANTS:
            tm = parse_iperf_tenant(d / f"raw/iperf-{cond}-t{nn}.json", tgt_gbps)
            trow = {
                "cni": cni,
                "label": label,
                "install": inst,
                "run": d.name,
                "condition": cond,
                "tenant": f"t{nn}",
                "role": "aggressive" if nn == "01" else "normal",
                "streams": 8 if nn == "01" else 1,
                "target_gbps": tgt_gbps,
            }
            trow.update(tm)
            t_list.append(trow)
            ten_rows.append(trow)

        rxs = [x["rx_gbps"] for x in t_list]
        tot_rx = sum(rxs)
        t01 = t_list[0]
        norms = t_list[1:]
        valid_rtts = [x["mean_rtt_ms"] for x in t_list if not math.isnan(x["mean_rtt_ms"])]
        valid_errs = [x["abs_target_err_pct"] for x in t_list if not math.isnan(x["abs_target_err_pct"])]

        crow = {
            "cni": cni,
            "label": label,
            "install": inst,
            "run": d.name,
            "condition": cond,
            "target_gbps": tgt_gbps,
            "jain_index": jain(rxs),
            "total_rx_gbps": tot_rx,
            "t01_gbps": t01["rx_gbps"],
            "normal_mean_gbps": st.mean(x["rx_gbps"] for x in norms),
            "t01_share_pct": 100.0 * t01["rx_gbps"] / tot_rx if tot_rx > 0 else float("nan"),
            "mean_abs_err_pct": st.mean(valid_errs) if valid_errs else float("nan"),
            "rtt_mean_ms": st.mean(valid_rtts) if valid_rtts else float("nan"),
            "rtt_t01_ms": t01["mean_rtt_ms"],
            "retrans_total": sum(x["retransmits"] for x in t_list),
            "retrans_t01": t01["retransmits"],
            "retrans_normal": sum(x["retransmits"] for x in norms),
        }
        crow.update(cpu_window(d, s_ukur, e_ms))
        crow.update(net_window(d, s_ukur, e_ms))
        crow["w1_cores_per_gbps"] = (crow["w1_cores"] / tot_rx) if tot_rx > 0 and not math.isnan(crow["w1_cores"]) else float("nan")
        crow["w2_cores_per_gbps"] = (crow["w2_cores"] / tot_rx) if tot_rx > 0 and not math.isnan(crow["w2_cores"]) else float("nan")
        cond_rows.append(crow)

    return cond_rows, ten_rows


def fmt_num(x, d=4):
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
    out = []
    for cond in CONDITIONS:
        for key, title, direction in SUMMARY_METRICS:
            if cond == "unlim" and key == "mean_abs_err_pct":
                continue
            vals = {}
            for c in CNIS:
                vals[c] = [r[key] for r in conds if r["cni"] == c and r["condition"] == cond
                           and isinstance(r.get(key), (int, float)) and not math.isnan(r[key])]
            if not vals["calico"] or not vals["cilium"]:
                continue
            vc, vs = vals["calico"], vals["cilium"]
            mc, lo_c, hi_c = st.median(vc), min(vc), max(vc)
            ms, lo_s, hi_s = st.median(vs), min(vs), max(vs)
            overlap = not (hi_c < lo_s or hi_s < lo_c)
            diff_pct = (ms - mc) / abs(mc) * 100.0 if abs(mc) >= 1e-3 else (0.0 if abs(ms) < 1e-3 else float("nan"))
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

            out.append({
                "condition": cond,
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
    return out


def summarize_support(conds):
    rows = []
    for cond in CONDITIONS:
        for key, title in SUPPORT_METRICS:
            row = {"condition": cond, "metric": key, "title": title}
            for c in CNIS:
                vs = [r[key] for r in conds if r["cni"] == c and r["condition"] == cond
                      and isinstance(r.get(key), (int, float)) and not math.isnan(r[key])]
                row[f"n_{c}"] = len(vs)
                row[f"{c}_median"] = float(st.median(vs)) if vs else float("nan")
                row[f"{c}_min"] = float(min(vs)) if vs else float("nan")
                row[f"{c}_max"] = float(max(vs)) if vs else float("nan")
            rows.append(row)
    return rows


def write_markdown(path, summary_rows, support_rows):
    lines = ["# S5 Inter-Tenant Bandwidth Fairness — Summary Tables", ""]
    for cond in CONDITIONS:
        lines.append(f"## {COND_TITLE[cond]}")
        lines.append("")
        lines.append("| Metric | Calico median [min–max] | Cilium median [min–max] | Cilium vs Calico | Overlap | MW p | Reading |")
        lines.append("|---|---|---|---|---|---|---|")
        for r in [x for x in summary_rows if x["condition"] == cond]:
            d = 4 if r["metric"] == "jain_index" else (3 if r["metric"] in ("w1_cores_per_gbps", "w2_cores_per_gbps") else 2)
            c_str = f"{fmt_disp(r['calico_median'], d)} [{fmt_disp(r['calico_min'], d)}–{fmt_disp(r['calico_max'], d)}]"
            s_str = f"{fmt_disp(r['cilium_median'], d)} [{fmt_disp(r['cilium_min'], d)}–{fmt_disp(r['cilium_max'], d)}]"
            d_str = f"{fmt_disp(r['diff_pct'], 1)}%" if not math.isnan(r["diff_pct"]) else "—"
            lines.append(f"| {r['title']} | {c_str} | {s_str} | {d_str} | "
                         f"{r['ranges_overlap']} | {fmt_disp(r['mw_p'], 3)} | {r['verdict']} |")
        lines.append("")
    lines += ["## Supporting values (not compared, no verdict or p-value)", "",
              "| Condition | Value | Calico median [min–max] | Cilium median [min–max] |", "|---|---|---|---|"]
    for r in support_rows:
        cells = [f"{fmt_disp(r[f'{c}_median'])} [{fmt_disp(r[f'{c}_min'])}–{fmt_disp(r[f'{c}_max'])}]" for c in CNIS]
        lines.append(f"| {r['condition']} | {r['title']} | {cells[0]} | {cells[1]} |")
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


def fmt_bar(v, key=""):
    if key == "jain_index":
        return f"{v:.3f}"
    if v == 0 and ("retrans" in key or "drop" in key):
        return "0"
    a = abs(v)
    if a >= 1000:
        return f"{v:,.0f}"
    if a >= 100:
        return f"{v:.0f}"
    if a >= 10:
        return f"{v:.1f}"
    return f"{v:.2f}" if a >= 0.05 else f"{v:.3f}"


def draw_cond_bars(ax, conds, groups, xlabels, key, ylabel, title, ymax_fixed=None):
    style_ax(ax)
    w = 0.36
    rng = np.random.default_rng(42)
    all_vals = []
    for i, g in enumerate(groups):
        for cni, off in (("calico", -w / 2), ("cilium", w / 2)):
            ys = [r[key] for r in conds if r["cni"] == cni and r["condition"] == g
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
            ax.annotate(fmt_bar(med, key), (i + off, hi), xytext=(0, 3), textcoords="offset points",
                        ha="center", va="bottom", fontsize=6.8, color=TEXT)

    hi_all = max(all_vals, default=1.0)
    ax.set_ylim(0.0, ymax_fixed if ymax_fixed is not None else (hi_all * 1.22 if hi_all > 0 else 1.0))
    ax.set_xticks(range(len(groups)), xlabels, color=MUTED, fontsize=8)
    ax.set_ylabel(ylabel, color=MUTED, fontsize=8)
    ax.set_title(title, fontsize=9, fontweight="bold", color=TEXT, loc="left", pad=6)


def add_legend(fig, y=0.995):
    handles = [plt.Rectangle((0, 0), 1, 1, color=COLOR[c]) for c in CNIS]
    fig.legend(handles, [NAME[c] for c in CNIS], loc="upper right", frameon=False,
               fontsize=8.5, ncol=2, labelcolor=TEXT, bbox_to_anchor=(0.99, y))


def make_charts(conds, tenants, chart_dir):
    chart_dir.mkdir(parents=True, exist_ok=True)
    xlabs = [COND_LABEL[c] for c in CONDITIONS]
    lim_labs = [COND_LABEL[c] for c in LIMITED_CONDS]

    fig, axes = plt.subplots(2, 4, figsize=(16.0, 7.0), facecolor=SURFACE)
    draw_cond_bars(axes[0, 0], conds, CONDITIONS, xlabs, "jain_index", "Jain's Index (0–1)",
                   "1. Jain's Fairness Index (J)", ymax_fixed=1.16)
    axes[0, 0].axhline(1.0, color=MUTED, linewidth=0.7, linestyle="--", zorder=1)
    draw_cond_bars(axes[0, 1], conds, LIMITED_CONDS, lim_labs, "mean_abs_err_pct", "%",
                   "2. Mean Abs. Rate Error vs 1.50 Gbit/s")
    draw_cond_bars(axes[0, 2], conds, CONDITIONS, xlabs, "rtt_mean_ms", "ms",
                   "3. Mean TCP RTT")
    draw_cond_bars(axes[0, 3], conds, CONDITIONS, xlabs, "retrans_total", "segments",
                   "4. Total TCP Retransmissions")
    draw_cond_bars(axes[1, 0], conds, CONDITIONS, xlabs, "w1_cores_per_gbps", "cores per Gbit/s",
                   "5a. Sender (W1) CPU per Gbit/s")
    draw_cond_bars(axes[1, 1], conds, CONDITIONS, xlabs, "w2_cores_per_gbps", "cores per Gbit/s",
                   "5b. Receiver (W2) CPU per Gbit/s")
    draw_cond_bars(axes[1, 2], conds, CONDITIONS, xlabs, "w1_softirq_pct", "% of W1 CPU",
                   "5c. Sender (W1) softirq")
    draw_cond_bars(axes[1, 3], conds, CONDITIONS, xlabs, "w2_softirq_pct", "% of W2 CPU",
                   "5d. Receiver (W2) softirq")
    fig.suptitle("S5 Inter-Tenant Bandwidth Fairness — Overview", fontsize=11, fontweight="bold",
                 color=TEXT, x=0.01, y=0.99, ha="left")
    add_legend(fig)
    fig.tight_layout(rect=(0, 0, 1, 0.95))
    fig.savefig(chart_dir / "s3-overview.png", dpi=180)
    plt.close(fig)

    fig, axes = plt.subplots(1, 3, figsize=(12.8, 4.2), facecolor=SURFACE)
    tlabs = ["t01\n(-P 8)", "t02\n(-P 1)", "t03\n(-P 1)", "t04\n(-P 1)"]
    tkeys = ["t01", "t02", "t03", "t04"]
    w = 0.36
    rng = np.random.default_rng(42)
    for ax, cond in zip(axes, CONDITIONS):
        style_ax(ax)
        vals_panel = []
        for i, tk in enumerate(tkeys):
            for cni, off in (("calico", -w / 2), ("cilium", w / 2)):
                ys = [r["rx_gbps"] for r in tenants if r["cni"] == cni and r["condition"] == cond and r["tenant"] == tk
                      and not math.isnan(r["rx_gbps"])]
                if not ys:
                    continue
                arr = np.asarray(ys, float)
                vals_panel.extend(ys)
                med, lo, hi = float(np.median(arr)), float(arr.min()), float(arr.max())
                ax.bar(i + off, med, w * 0.9, color=COLOR[cni], alpha=0.88, zorder=2)
                ax.errorbar(i + off, med, yerr=[[max(0.0, med - lo)], [max(0.0, hi - med)]],
                            fmt="none", ecolor=TEXT, elinewidth=0.9, capsize=2.3, alpha=0.7, zorder=4)
                if len(arr) > 1:
                    jit = rng.uniform(-w * 0.16, w * 0.16, size=len(arr))
                    ax.scatter(np.full(len(arr), i + off) + jit, arr, s=10, color=TEXT, alpha=0.35, linewidths=0, zorder=3)
                ax.annotate(f"{med:.2f}", (i + off, hi), xytext=(0, 3), textcoords="offset points",
                            ha="center", va="bottom", fontsize=6.5, color=TEXT)
        if cond in LIMITED_CONDS:
            ax.axhline(1.50 * L2_TO_TCP_GOODPUT, color=TEXT, linewidth=0.9, linestyle="--", alpha=0.65, zorder=1)
        hi_p = max(vals_panel + ([1.6] if cond in LIMITED_CONDS else [1.0]))
        ax.set_ylim(0.0, hi_p * 1.22)
        ax.set_xticks(range(4), tlabs, color=MUTED, fontsize=8)
        ax.set_ylabel("Delivered throughput (Gbit/s)", color=MUTED, fontsize=8)
        ax.set_title(COND_LABEL[cond].replace("\n", " · "), fontsize=9, fontweight="bold", color=TEXT, loc="left", pad=6)
    fig.suptitle("S5 · Per-Tenant Throughput: Aggressive t01 (-P 8) vs Normal t02..t04 (-P 1)",
                 fontsize=10.8, fontweight="bold", color=TEXT, x=0.01, y=0.99, ha="left")
    t_handles = [plt.Rectangle((0, 0), 1, 1, color=COLOR[c]) for c in CNIS] + [
        plt.Line2D([0], [0], color=TEXT, linewidth=0.9, linestyle="--", alpha=0.7)
    ]
    fig.legend(t_handles, [NAME[c] for c in CNIS] + ["1.50 Gbit/s L2 cap (1.43 Gbit/s TCP)"], loc="upper right",
               frameon=False, fontsize=8.5, ncol=3, labelcolor=TEXT, bbox_to_anchor=(0.99, 0.995))
    fig.tight_layout(rect=(0, 0, 1, 0.93))
    fig.savefig(chart_dir / "s3-tenants.png", dpi=180)
    plt.close(fig)


def print_ringkas(round_dir):
    conds, _ = parse_round(pathlib.Path(round_dir))
    print(f"Ringkasan S5 {conds[0]['cni']} {conds[0]['label']}:")
    for r in conds:
        print(f"  {r['condition']:7s} | J={r['jain_index']:.4f} tot={r['total_rx_gbps']:5.2f}G "
              f"(t01={r['t01_gbps']:4.2f}G, norm={r['normal_mean_gbps']:4.2f}G) err={fmt_disp(r['mean_abs_err_pct'],1)}% | "
              f"RTT={fmt_disp(r['rtt_mean_ms'],2)}ms retr={r['retrans_total']:5d} | "
              f"w1={fmt_disp(r['w1_cores_per_gbps'],3)} w2={fmt_disp(r['w2_cores_per_gbps'],3)}c/G "
              f"sirq w1={fmt_disp(r['w1_softirq_pct'],1)}% w2={fmt_disp(r['w2_softirq_pct'],1)}%")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ringkas", help="Print a concise summary for a single round directory")
    ap.add_argument("--data", default="s5-bandwidth-fairness-gcp", help="Dataset directory name under results/raw/")
    ap.add_argument("--out", default="", help="Output directory (default: results/processed/<data>)")
    ap.add_argument("--uji", action="store_true", help="Include dry-run (*-uji) directories and suppress verdicts")
    a = ap.parse_args()

    if a.ringkas:
        print_ringkas(a.ringkas)
        return

    raw_root = ROOT / "results/raw" / a.data
    out_dir = pathlib.Path(a.out) if a.out else (ROOT / "results/processed" / a.data)
    pattern = "*-uji" if a.uji else "*-p[0-9]*"

    all_conds, all_tenants, n_rounds = [], [], 0
    for cni in CNIS:
        cdir = raw_root / cni
        if not cdir.exists():
            continue
        dirs = sorted([p for p in cdir.glob(pattern) if (p / "DONE").exists()],
                      key=lambda p: (round_no(p.name.split("-")[-1]), p.name))
        for d in dirs:
            cs, ts = parse_round(d)
            all_conds.extend(cs)
            all_tenants.extend(ts)
            n_rounds += 1

    if not all_conds:
        raise SystemExit(f"Tidak ada putaran selesai di {raw_root} (pola {pattern})")

    cond_fields = [
        "cni", "label", "install", "run", "condition", "target_gbps",
        "jain_index", "total_rx_gbps", "t01_gbps", "normal_mean_gbps", "t01_share_pct",
        "mean_abs_err_pct", "rtt_mean_ms", "rtt_t01_ms", "retrans_total", "retrans_t01", "retrans_normal",
        "w1_cores", "w2_cores", "w1_softirq_pct", "w2_softirq_pct",
        "w1_cores_per_gbps", "w2_cores_per_gbps", "net_drops",
    ]
    ten_fields = [
        "cni", "label", "install", "run", "condition", "tenant", "role", "streams", "target_gbps",
        "rx_gbps", "tx_gbps", "target_err_pct", "abs_target_err_pct",
        "mean_rtt_ms", "max_rtt_ms", "retransmits", "congestion",
    ]
    support_fields = ["condition", "metric", "title"] + [
        f"{p}{c}{s}" for c in CNIS for p, s in (("n_", ""), ("", "_median"), ("", "_min"), ("", "_max"))]
    sum_fields = [
        "condition", "metric", "title",
        "n_calico", "calico_median", "calico_min", "calico_max",
        "n_cilium", "cilium_median", "cilium_min", "cilium_max",
        "diff_pct", "ranges_overlap", "mw_p", "verdict",
    ]

    summary_rows = summarize(all_conds, is_uji=a.uji)
    support_rows = summarize_support(all_conds)
    write_csv(out_dir / "kondisi.csv", all_conds, cond_fields)
    write_csv(out_dir / "tenant.csv", all_tenants, ten_fields)
    write_csv(out_dir / "ringkasan.csv", summary_rows, sum_fields)
    write_csv(out_dir / "pendukung.csv", support_rows, support_fields)
    write_markdown(out_dir / "tabel.md", summary_rows, support_rows)
    make_charts(all_conds, all_tenants, out_dir / "charts")
    print(f"Analisis S5 selesai -> {out_dir} ({n_rounds} putaran total)")


if __name__ == "__main__":
    main()
