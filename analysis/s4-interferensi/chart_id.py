import argparse
import csv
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
LEVELS = ("L0", "L1", "L2", "L3", "Lmax")
PL = {"local": "Local (intra-node, W1)", "cross": "Cross (inter-node, W1 ke W2)"}
METRICS = [("p50_ms", "Latensi p50 tenant korban", "ms", 3), ("p99_ms", "Latensi p99 tenant korban", "ms", 2),
           ("w1_softirq_pct", "Porsi softirq W1", "% CPU node", 2)]


def id_num(x, d):
    return f"{float(x):,.{d}f}".replace(",", "_").replace(".", ",").replace("_", ".")


def tick(y, _):
    s = f"{float(y):.6f}".rstrip("0").rstrip(".")
    return id_num(float(y), len(s.split(".")[1]) if "." in s else 0)


def style_ax(ax):
    ax.set_facecolor(SURFACE)
    ax.tick_params(colors=MUTED, labelsize=8, length=0)
    ax.grid(axis="y", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    for s in ("top", "right", "left"):
        ax.spines[s].set_visible(False)
    ax.spines["bottom"].set_color(GRID)
    ax.yaxis.set_major_formatter(tick)


def bars(ax, rows, pl, key, ylabel, title, dec, out):
    style_ax(ax)
    w = 0.36
    rng = np.random.default_rng(42)
    all_v = []
    for i, lv in enumerate(LEVELS):
        for cni, off in (("calico", -w / 2), ("cilium", w / 2)):
            v = np.asarray([float(r[key]) for r in rows if r["cni"] == cni and r["placement"] == pl
                            and r["level"] == lv and r.get(key) not in (None, "")], float)
            if not len(v):
                continue
            all_v.extend(v)
            med, lo, hi = float(np.median(v)), float(v.min()), float(v.max())
            out.append((pl, lv, key, cni, id_num(med, dec), len(v)))
            ax.bar(i + off, med, w * 0.9, color=COLOR[cni], alpha=0.88, zorder=2)
            ax.errorbar(i + off, med, yerr=[[med - lo], [hi - med]], fmt="none", ecolor=TEXT, elinewidth=0.9,
                        capsize=2.5, alpha=0.7, zorder=4)
            jit = rng.uniform(-w * 0.18, w * 0.18, size=len(v))
            ax.scatter(np.full(len(v), i + off) + jit, v, s=11, color=TEXT, alpha=0.35, linewidths=0, zorder=3)
            ax.annotate(id_num(med, dec), (i + off, hi), xytext=(0, 3), textcoords="offset points",
                        ha="center", va="bottom", fontsize=5.4 if dec >= 3 else 6.3, color=TEXT)
    ax.set_ylim(0, max(all_v) * 1.22)
    ax.set_xticks(range(len(LEVELS)), LEVELS, color=MUTED, fontsize=8)
    ax.set_ylabel(ylabel, color=MUTED, fontsize=8)
    ax.set_title(title, fontsize=9, fontweight="bold", color=TEXT, loc="left", pad=6)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", default=str(ROOT / "results/processed/s4-interferensi-gcp"))
    a = ap.parse_args()
    src = pathlib.Path(a.src)
    rows = list(csv.DictReader((src / "kondisi.csv").open()))
    out = []
    fig, ax = plt.subplots(2, 3, figsize=(12.5, 6.8), facecolor=SURFACE)
    for r, pl in enumerate(PL):
        for c, (key, title, ylabel, dec) in enumerate(METRICS):
            bars(ax[r, c], rows, pl, key, ylabel, f"{PL[pl].split(' ')[0]}: {title}", dec, out)
    nr = {n for *_, n in out}
    fig.suptitle(f"Batang = median {max(nr)} putaran per CNI, garis = rentang min-maks, titik = nilai tiap putaran",
                 fontsize=9.5, fontweight="bold", color=TEXT, x=0.01, y=0.99, ha="left")
    h = [plt.Rectangle((0, 0), 1, 1, color=COLOR[c]) for c in CNIS]
    fig.legend(h, [NAME[c] for c in CNIS], loc="upper right", frameon=False, fontsize=8.5, ncol=2, labelcolor=TEXT,
               bbox_to_anchor=(0.99, 0.965))
    fig.tight_layout(rect=(0, 0, 1, 0.955))
    fig.savefig(src / "charts" / "s2-overview-id.png", dpi=180)
    for o in out:
        print(*o)
    print("hasil:", src / "charts" / "s2-overview-id.png")


if __name__ == "__main__":
    main()
