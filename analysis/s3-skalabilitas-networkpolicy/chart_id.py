import argparse
import csv
import math
import pathlib

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[2]
CNIS = ("calico", "cilium")
NAME = {"calico": "Calico eBPF", "cilium": "Cilium eBPF"}
COLOR = {"calico": "#2a78d6", "cilium": "#eb6834"}
TEXT, MUTED, GRID, SURFACE = "#0b0b0b", "#52514e", "#e4e3df", "#fcfcfb"
DEC = {"prop_deny_med_ms": 1, "prop_allow_med_ms": 1, "m2_p99_ms": 2, "m5_ready_s": 2,
       "idle_agent_ram_mi": 1, "idle_all_ram_mi": 1, "churn_agent_cpu_m": 2, "churn_all_cpu_m": 2}


def id_num(x, d):
    return f"{x:,.{d}f}".replace(",", "_").replace(".", ",").replace("_", ".")


def tick(y, _):
    s = f"{float(y):.6f}".rstrip("0").rstrip(".")
    return id_num(float(y), len(s.split(".")[1]) if "." in s else 0)


def values(rows, cni, n, key):
    out = []
    for r in rows:
        if r["cni"] == cni and int(r["n_tenants"]) == n and r.get(key) not in (None, ""):
            v = float(r[key])
            if not math.isnan(v):
                out.append(v)
    return np.asarray(out, float)


def style_ax(ax):
    ax.set_facecolor(SURFACE)
    ax.tick_params(colors=MUTED, labelsize=8, length=0)
    ax.grid(axis="y", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    for s in ("top", "right", "left"):
        ax.spines[s].set_visible(False)
    ax.spines["bottom"].set_color(GRID)
    ax.yaxis.set_major_formatter(tick)


def finish_ax(ax, all_v, ylabel, title, xt, top=1.25):
    hi = max(all_v, default=1.0)
    ax.set_ylim(0.0, hi * top if hi > 0 else 1.0)
    ax.set_xticks(range(len(xt)), xt, color=MUTED, fontsize=8)
    ax.set_ylabel(ylabel, color=MUTED, fontsize=8)
    ax.set_title(title, fontsize=9, fontweight="bold", color=TEXT, loc="left", pad=6)


def legend(fig, probe=False, y=0.995):
    h = [plt.Rectangle((0, 0), 1, 1, color=COLOR[c]) for c in CNIS]
    lab = [NAME[c] for c in CNIS]
    if probe:
        h.append(plt.Line2D([0], [0], color=MUTED, linewidth=0.85, linestyle="--"))
        lab.append("interval probe 20 ms")
    fig.legend(h, lab, loc="upper right", frameon=False, fontsize=8.5, ncol=len(h), labelcolor=TEXT,
               bbox_to_anchor=(0.99, y))


def scale_lines(ax, rows, ns, key, ylabel, title, ref_y=None):
    style_ax(ax)
    all_v = []
    for cni, off in (("calico", -0.05), ("cilium", 0.05)):
        xs, med, lo, hi = [], [], [], []
        for i, n in enumerate(ns):
            v = values(rows, cni, n, key)
            if not len(v):
                continue
            all_v.extend(v)
            xs.append(i + off)
            med.append(float(np.median(v)))
            lo.append(float(v.min()))
            hi.append(float(v.max()))
        m, lo, hi = np.asarray(med), np.asarray(lo), np.asarray(hi)
        ax.plot(xs, m, marker="o", markersize=5, linewidth=1.8, color=COLOR[cni], zorder=3)
        ax.errorbar(xs, m, yerr=[m - lo, hi - m], fmt="none", ecolor=COLOR[cni], elinewidth=1.0, capsize=2.5,
                    alpha=0.65, zorder=2)
        left = cni == "calico"
        for x, v in zip(xs, med):
            ax.annotate(id_num(v, DEC[key]), (x, v), xytext=(-6 if left else 6, 0), textcoords="offset points",
                        ha="right" if left else "left", va="center", fontsize=6.8, color=COLOR[cni],
                        fontweight="bold", zorder=5,
                        bbox=dict(boxstyle="square,pad=0.1", facecolor=SURFACE, edgecolor="none", alpha=0.9))
    if ref_y is not None:
        ax.axhline(ref_y, color=MUTED, linewidth=0.8, linestyle="--", alpha=0.7, zorder=1)
        all_v.append(ref_y)
    finish_ax(ax, all_v, ylabel, title, [f"N = {n}\n({3 * n} policy)" for n in ns])
    ax.set_xlim(-0.5, len(ns) - 0.5)


def scale_bars(ax, rows, ns, key, ylabel, title, ref_y=None):
    style_ax(ax)
    w = 0.36
    rng = np.random.default_rng(42)
    all_v = []
    for i, n in enumerate(ns):
        for cni, off in (("calico", -w / 2), ("cilium", w / 2)):
            v = values(rows, cni, n, key)
            if not len(v):
                continue
            all_v.extend(v)
            med, lo, hi = float(np.median(v)), float(v.min()), float(v.max())
            ax.bar(i + off, med, w * 0.9, color=COLOR[cni], alpha=0.88, zorder=2)
            ax.errorbar(i + off, med, yerr=[[med - lo], [hi - med]], fmt="none", ecolor=TEXT, elinewidth=0.9,
                        capsize=2.4, alpha=0.7, zorder=4)
            jit = rng.uniform(-w * 0.18, w * 0.18, size=len(v))
            ax.scatter(np.full(len(v), i + off) + jit, v, s=10, color=TEXT, alpha=0.35, linewidths=0, zorder=3)
            ax.annotate(id_num(med, DEC[key]), (i + off, hi), xytext=(0, 3), textcoords="offset points",
                        ha="center", va="bottom", fontsize=6.6, color=TEXT)
    if ref_y is not None:
        ax.axhline(ref_y, color=TEXT, linewidth=0.85, linestyle="--", alpha=0.65, zorder=1)
        all_v.append(ref_y)
    finish_ax(ax, all_v, ylabel, title, [f"N = {n}" for n in ns], top=1.24)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", default=str(ROOT / "results/processed/s3-skalabilitas-networkpolicy-gcp"))
    a = ap.parse_args()
    src = pathlib.Path(a.src)
    rows = list(csv.DictReader((src / "skala.csv").open()))
    ns = sorted({int(r["n_tenants"]) for r in rows})
    nr = len({r["run"] for r in rows if r["cni"] == "calico"})
    out = src / "charts"

    fig, ax = plt.subplots(2, 3, figsize=(12.8, 7.0), facecolor=SURFACE)
    scale_lines(ax[0, 0], rows, ns, "prop_deny_med_ms", "ms", "Propagasi deny", ref_y=20.0)
    scale_lines(ax[0, 1], rows, ns, "prop_allow_med_ms", "ms", "Propagasi allow", ref_y=20.0)
    scale_lines(ax[0, 2], rows, ns, "idle_agent_ram_mi", "MiB per node", "RAM agen, idle")
    scale_lines(ax[1, 0], rows, ns, "churn_agent_cpu_m", "millicore per node", "CPU agen, churn")
    scale_lines(ax[1, 1], rows, ns, "m2_p99_ms", "ms", "Latensi koneksi baru p99")
    scale_lines(ax[1, 2], rows, ns, "m5_ready_s", "detik", "Waktu penyiapan tenant")
    fig.suptitle(f"Titik = median {nr} putaran per CNI, garis vertikal = rentang min-maks", fontsize=9.5, fontweight="bold",
                 color=TEXT, x=0.01, y=0.99, ha="left")
    legend(fig, probe=True, y=0.965)
    fig.tight_layout(rect=(0, 0, 1, 0.955))
    fig.savefig(out / "s1-overview-id.png", dpi=180)
    plt.close(fig)

    fig, ax = plt.subplots(1, 2, figsize=(10.0, 4.3), facecolor=SURFACE)
    scale_bars(ax[0], rows, ns, "prop_deny_med_ms", "ms", "Propagasi deny (allow-intra dihapus)", ref_y=20.0)
    scale_bars(ax[1], rows, ns, "prop_allow_med_ms", "ms", "Propagasi allow (allow-intra dibuat kembali)",
               ref_y=20.0)
    fig.suptitle(f"Batang = median {nr} putaran per CNI, garis = rentang min-maks, titik = nilai tiap putaran",
                 fontsize=9.5, fontweight="bold", color=TEXT, x=0.01, y=0.99, ha="left")
    legend(fig, probe=True, y=0.94)
    fig.tight_layout(rect=(0, 0, 1, 0.91))
    fig.savefig(out / "s1-propagation-id.png", dpi=180)
    plt.close(fig)

    fig, ax = plt.subplots(2, 2, figsize=(11.6, 6.8), facecolor=SURFACE)
    scale_bars(ax[0, 0], rows, ns, "idle_agent_ram_mi", "MiB per node", "RAM agen, idle")
    scale_bars(ax[0, 1], rows, ns, "churn_agent_cpu_m", "millicore per node", "CPU agen, churn")
    scale_bars(ax[1, 0], rows, ns, "idle_all_ram_mi", "MiB, total 2 worker", "RAM seluruh pod CNI, idle")
    scale_bars(ax[1, 1], rows, ns, "churn_all_cpu_m", "millicore, total 2 worker", "CPU seluruh pod CNI, churn")
    fig.suptitle(f"Batang = median {nr} putaran per CNI, garis = rentang min-maks, titik = nilai tiap putaran",
                 fontsize=9.5, fontweight="bold", color=TEXT, x=0.01, y=0.99, ha="left")
    legend(fig, y=0.965)
    fig.tight_layout(rect=(0, 0, 1, 0.955))
    fig.savefig(out / "s1-resources-id.png", dpi=180)
    plt.close(fig)

    for k in DEC:
        print(k, *(f"N={n} {c}: {id_num(float(np.median(values(rows, c, n, k))), DEC[k])}" for n in ns for c in CNIS))
    print("hasil:", out)


if __name__ == "__main__":
    main()
