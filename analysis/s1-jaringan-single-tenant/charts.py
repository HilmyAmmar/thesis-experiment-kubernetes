import argparse
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

CNIS = ["calico", "cilium"]
NAME = {"calico": "Calico eBPF", "cilium": "Cilium eBPF"}
COLOR = {"calico": "#2a78d6", "cilium": "#eb6834"}
TEXT, MUTED, GRID, SURFACE, EQUAL = "#0b0b0b", "#52514e", "#e4e3df", "#fcfcfb", "#c9c8c3"
PATHS = ["J0", "J1", "J2", "J3"]
PATH_LABEL = {"J0": "J0\nhost", "J1": "J1\nsame node", "J2": "J2\ncross node", "J3": "J3\nService"}
W = 0.36

PANELS = {
    "tcp": [("M1 Connection setup", "T-CRR", "conn_s", "connections/s"),
            ("M3 Throughput, 16 KB", "T-S16K", "throughput_gbps", "Gbit/s"),
            ("M3 Throughput, 64 B", "T-S64", "throughput_gbps", "Gbit/s"),
            ("M4 Latency, p50", "T-RR", "p50_us", "µs"),
            ("M4 Latency, p99", "T-RR", "p99_us", "µs"),
            ("M6 Retransmission", "blok", "retrans_pct", "% of segments"),
            ("M8 Host CPU per Gbit/s, 16 KB", "T-S16K", "core_per_gbps", "cores")],
    "udp": [("M3 Throughput, 1,400 B", "U-S1400", "throughput_gbps", "Gbit/s"),
            ("M3 Throughput, 64 B", "U-S64", "throughput_gbps", "Gbit/s"),
            ("M4 Latency, p50", "U-RR", "p50_us", "µs"),
            ("M4 Latency, p99", "U-RR", "p99_us", "µs"),
            ("M5a Packet loss, fixed load", "U-FIX", "loss_pct", "%"),
            ("M7 Jitter, fixed load", "U-FIX", "jitter_us", "µs"),
            ("M8 Host CPU per Gbit/s, 1,400 B", "U-S1400", "core_per_gbps", "cores")],
    "http": [("M1 Connection setup", "H-MAX-NKA", "conn_s", "requests/s"),
             ("M3 Throughput", "H-MAX-KA", "qps", "requests/s"),
             ("M4 Latency, p50", "H-FIX-KA", "p50_us", "µs"),
             ("M4 Latency, p99", "H-FIX-KA", "p99_us", "µs"),
             ("M5a Failed requests", "H-FIX-KA", "error_pct", "%"),
             ("M6 Retransmission", "blok", "retrans_pct", "% of segments"),
             ("M8 Host CPU per 1,000 requests/s", "H-MAX-KA", "core_per_1k", "cores")],
}
TITLE = {block: f"S1 Single-Tenant Network Performance · {block.upper()}" for block in ("tcp", "udp", "http")}
NOT_APPLICABLE = {"tcp": "M5a loss: n/a (reliable, see M6) · M7 jitter: n/a (see M4)",
                  "udp": "M1: n/a (connectionless) · M6: n/a (no retransmission)",
                  "http": "M7 jitter: n/a (see M4)"}
MATRIX_COLS = ["M1 connection setup", "M3 throughput",
               "M3 throughput (pesan kecil)", "M4 latency p50", "M4 latency p99", "M5a loss/error",
               "M6 retransmission", "M7 jitter", "M8 CPU host per unit", "M9 CPU agent",
               "M9 RAM agent"]
MATRIX_LABEL = ["M1\nconn.\nsetup", "M3\nthroughput\nbulk",
                "M3\nthroughput\nsmall", "M4\nlatency\np50", "M4\nlatency\np99", "M5a\nloss /\nerror",
                "M6\nretrans-\nmission", "M7\njitter", "M8\nhost CPU\nper unit",
                "M9\nagent\nCPU", "M9\nagent\nRAM"]


def style(ax):
    ax.set_facecolor(SURFACE)
    ax.tick_params(colors=MUTED, labelsize=7.5, length=0)
    ax.grid(axis="y", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    for s in ["top", "right", "left"]:
        ax.spines[s].set_visible(False)
    ax.spines["bottom"].set_color(GRID)
    ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:,.10g}"))


def fmt(v):
    a = abs(v)
    if a >= 1000:
        return f"{v:,.0f}"
    if a >= 100:
        return f"{v:.0f}"
    if a >= 10:
        return f"{v:.1f}"
    if a >= 0.1:
        return f"{v:.2f}"
    return f"{v:.3f}" if a >= 0.001 else "<0.001"


def bars(ax, groups, values, labels, ylabel=None):
    stats = {(g, c): np.asarray(values(g, c), float) for g in groups for c in CNIS}
    peak = max((v.max() for v in stats.values() if len(v)), default=0)
    for i, g in enumerate(groups):
        for cni, off in (("calico", -W / 2), ("cilium", W / 2)):
            y = stats[(g, cni)]
            if not len(y):
                continue
            med, lo, hi = float(np.median(y)), y.min(), y.max()
            ax.bar(i + off, med, W * 0.92, color=COLOR[cni], zorder=2)
            ax.errorbar(i + off, med, yerr=[[med - lo], [hi - med]], fmt="none", ecolor=TEXT, elinewidth=0.9,
                        capsize=2.5, alpha=0.6, zorder=3)
            if peak and med >= 0.12 * peak:
                ax.annotate(fmt(med), (i + off, hi), xytext=(0, 3), textcoords="offset points", ha="center",
                            va="bottom", fontsize=6.5, color=TEXT)
    ax.set_xticks(range(len(groups)), labels, color=MUTED, fontsize=7.5)
    ax.set_ylim(0, peak * 1.18 if peak > 0 else 1)
    if ylabel:
        ax.set_ylabel(ylabel, color=MUTED, fontsize=7.5)


def legend(fig, y=0.985):
    handles = [plt.Rectangle((0, 0), 1, 1, color=COLOR[c]) for c in CNIS]
    fig.legend(handles, [NAME[c] for c in CNIS], loc="upper right", frameon=False, fontsize=8, ncol=2,
               labelcolor=TEXT, bbox_to_anchor=(0.995, y))


def scenario_figure(df, sk, out):
    panels = PANELS[sk]
    ncol = 4
    nrow = int(np.ceil(len(panels) / ncol))
    fig, axes = plt.subplots(nrow, ncol, figsize=(14, 3.2 * nrow + 0.6), dpi=160, facecolor=SURFACE,
                             squeeze=False)
    fig.text(0.01, 0.985, TITLE[sk], color=TEXT, fontsize=11, va="top", weight="bold")
    fig.text(0.01, 0.985 - 0.32 / (3.2 * nrow + 0.6), NOT_APPLICABLE[sk], color=MUTED, fontsize=8, va="top")
    legend(fig)
    for ax, (title, tes, metrik, unit) in zip(axes.flat, panels):
        style(ax)
        sub = df[(df.skenario == sk) & (df.tes == tes) & (df.metrik == metrik)]
        groups = [p for p in PATHS if p in set(sub.jalur)]
        bars(ax, groups, lambda j, c: sub[(sub.jalur == j) & (sub.cni == c)].nilai,
             [PATH_LABEL[p] for p in groups], unit)
        ax.set_title(title, loc="left", color=TEXT, fontsize=8.5, pad=6)
    for ax in list(axes.flat)[len(panels):]:
        ax.axis("off")
    fig.tight_layout(rect=(0, 0, 1, 1 - 0.75 / (3.2 * nrow + 0.6)))
    fig.savefig(os.path.join(out, f"e2e-{sk}.png"), facecolor=SURFACE)
    plt.close(fig)


def blocks_figure(df, out):
    sks = ["idle", "tcp", "udp", "http"]
    lab = ["Idle", "TCP", "UDP", "HTTP"]
    spec = [("M9 CNI agent CPU (per node, mean)", "agent", "cpu_m", "millicores"),
            ("M9 CNI agent memory (per node, mean)", "agent", "mem_mi", "MiB"),
            ("M9 All CNI pods on workers, CPU (sum)", "semua-pod-cni", "cpu_m", "millicores"),
            ("M9 All CNI pods on workers, memory (sum)", "semua-pod-cni", "mem_mi", "MiB")]
    fig, axes = plt.subplots(1, 4, figsize=(14, 3.4), dpi=160, facecolor=SURFACE)
    fig.text(0.01, 0.975, "S1 · CNI resources per test block", color=TEXT, fontsize=11, va="top",
             weight="bold")
    legend(fig, 0.99)
    for ax, (title, tes, metrik, unit) in zip(axes, spec):
        style(ax)
        sub = df[(df.tes == tes) & (df.metrik == metrik)]
        groups = [s for s in sks if s in set(sub.skenario)]
        bars(ax, groups, lambda s, c: sub[(sub.skenario == s) & (sub.cni == c)].nilai,
             [lab[sks.index(s)] for s in groups], unit)
        ax.set_title(title, loc="left", color=TEXT, fontsize=8.5, pad=6)
    fig.tight_layout(rect=(0, 0, 1, 0.9))
    fig.savefig(os.path.join(out, "e2e-cni-blocks.png"), facecolor=SURFACE)
    plt.close(fig)


def matrix_figure(mx, out):
    rows = list(mx.skenario)
    fig, ax = plt.subplots(figsize=(14, 3.3), dpi=160, facecolor=SURFACE)
    ax.set_facecolor(SURFACE)
    ax.set_xlim(0, len(MATRIX_COLS))
    ax.set_ylim(len(rows), -0.9)
    ax.axis("off")
    for c, lab in enumerate(MATRIX_LABEL):
        ax.text(c + 0.5, -0.5, lab, ha="center", va="center", fontsize=7, color=TEXT)
    colour = {"Calico": COLOR["calico"], "Cilium": COLOR["cilium"], "=": EQUAL, "n<3": "#f0efeb"}
    for r, (_, row) in enumerate(mx.iterrows()):
        ax.text(-0.08, r + 0.5, row.skenario.removeprefix("E2E-"), ha="right", va="center", fontsize=8.5, color=TEXT, weight="bold")
        for c, col in enumerate(MATRIX_COLS):
            cell = str(row[col])
            ax.add_patch(plt.Rectangle((c + 0.03, r + 0.06), 0.94, 0.88, fc="none", ec=GRID, lw=0.8))
            if cell.startswith("—") or cell.startswith("("):
                ax.text(c + 0.5, r + 0.5, "n/a", ha="center", va="center", fontsize=7, color=MUTED)
                continue
            parts = [p.strip() for p in cell.split("·")]
            if len(parts) == 1:
                ax.add_patch(plt.Rectangle((c + 0.2, r + 0.25), 0.6, 0.5, fc=colour[parts[0]], ec="none"))
                continue
            for i, p in enumerate(parts):
                j, v = p.split(" ", 1)
                x = c + 0.08 + i * 0.215
                ax.add_patch(plt.Rectangle((x, r + 0.3), 0.19, 0.4, fc=colour[v], ec="none"))
                ax.text(x + 0.095, r + 0.84, j, ha="center", va="center", fontsize=5.5, color=MUTED)
    handles = [plt.Rectangle((0, 0), 1, 1, color=v) for v in (COLOR["calico"], COLOR["cilium"], EQUAL)]
    fig.legend(handles, ["Calico eBPF better", "Cilium eBPF better", "equivalent (ranges overlap)"],
               loc="lower center", ncol=3, frameon=False, fontsize=8, labelcolor=TEXT)
    fig.text(0.01, 0.97, "S1 Single-Tenant Network Performance · Summary by test block", color=TEXT, fontsize=11, va="top",
             weight="bold")
    fig.subplots_adjust(left=0.08, right=0.995, top=0.88, bottom=0.12)
    fig.savefig(os.path.join(out, "matrix.png"), facecolor=SURFACE)
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", default="results/processed/s1-jaringan-single-tenant-gcp")
    a = ap.parse_args()
    out = os.path.join(a.src, "charts")
    os.makedirs(out, exist_ok=True)
    df = pd.read_csv(os.path.join(a.src, "hasil.csv"))
    mx = pd.read_csv(os.path.join(a.src, "matriks.csv"))
    matrix_figure(mx, out)
    for sk in PANELS:
        scenario_figure(df, sk, out)
    blocks_figure(df, out)
    print("charts written to", out, sorted(os.listdir(out)))


if __name__ == "__main__":
    main()
