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
CONDS = ("unlim", "egress", "ingress")
XL = {"unlim": "Tanpa\npembatas", "egress": "Batas egress\n(1.500 Mbit/s)", "ingress": "Batas ingress\n(1.500 Mbit/s)"}
GOODPUT = 1.5 * 1398.0 / 1464.0
PANELS = [
    ("jain_index", "Jain's fairness index", "indeks (0-1)", 4, CONDS),
    ("mean_abs_err_pct", "Rate error rata-rata mutlak", "%", 3, ("egress", "ingress")),
    ("rtt_mean_ms", "Mean TCP RTT", "ms", 2, CONDS),
    ("retrans_total", "Retransmisi TCP total", "segmen", 0, CONDS),
    ("w1_cores_per_gbps", "CPU per Gbit/s W1 (pengirim)", "core per Gbit/s", 3, CONDS),
    ("w2_cores_per_gbps", "CPU per Gbit/s W2 (penerima)", "core per Gbit/s", 3, CONDS),
    ("w1_softirq_pct", "Porsi softirq W1 (pengirim)", "% CPU W1", 2, CONDS),
    ("w2_softirq_pct", "Porsi softirq W2 (penerima)", "% CPU W2", 2, CONDS),
]


def id_num(x, d):
    x = float(x)
    if d == 0 and x != int(x):
        d = 1
    return f"{x:,.{d}f}".replace(",", "_").replace(".", ",").replace("_", ".")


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


def group_bars(ax, series, xlabels, dec, fs=6.6, label_med=None):
    w = 0.36
    rng = np.random.default_rng(42)
    all_v, meds = [], []
    for i, grp in enumerate(series):
        for cni, off in (("calico", -w / 2), ("cilium", w / 2)):
            v = grp.get(cni)
            if v is None or not len(v):
                continue
            all_v.extend(v)
            med, lo, hi = float(np.median(v)), float(v.min()), float(v.max())
            txt = id_num(label_med[i][cni] if label_med else med, dec)
            meds.append((i, cni, txt))
            ax.bar(i + off, med, w * 0.9, color=COLOR[cni], alpha=0.88, zorder=2)
            ax.errorbar(i + off, med, yerr=[[med - lo], [hi - med]], fmt="none", ecolor=TEXT, elinewidth=0.9,
                        capsize=2.5, alpha=0.7, zorder=4)
            jit = rng.uniform(-w * 0.18, w * 0.18, size=len(v))
            ax.scatter(np.full(len(v), i + off) + jit, v, s=10, color=TEXT, alpha=0.35, linewidths=0, zorder=3)
            ax.annotate(txt, (i + off, hi), xytext=(0, 3), textcoords="offset points", ha="center",
                        va="bottom", fontsize=fs, color=TEXT)
    ax.set_xticks(range(len(xlabels)), xlabels, color=MUTED, fontsize=7.5)
    return all_v, meds


def legend(fig, extra=None, y=0.965):
    h = [plt.Rectangle((0, 0), 1, 1, color=COLOR[c]) for c in CNIS]
    lab = [NAME[c] for c in CNIS]
    if extra:
        h.append(plt.Line2D([0], [0], color=TEXT, linewidth=0.9, linestyle="--", alpha=0.7))
        lab.append(extra)
    fig.legend(h, lab, loc="upper right", frameon=False, fontsize=8.5, ncol=len(h), labelcolor=TEXT,
               bbox_to_anchor=(0.99, y))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", default=str(ROOT / "results/processed/s5-bandwidth-fairness-gcp"))
    a = ap.parse_args()
    src = pathlib.Path(a.src)
    kond = list(csv.DictReader((src / "kondisi.csv").open()))
    ten = list(csv.DictReader((src / "tenant.csv").open()))
    ring = {(r["condition"], r["metric"]): {c: float(r[f"{c}_median"]) for c in CNIS}
            for r in csv.DictReader((src / "ringkasan.csv").open())}

    def vals(rows, cni, **f):
        out = []
        for r in rows:
            if r["cni"] == cni and all(r[k] == v for k, v in f.items()):
                out.append(r)
        return out

    note = "Batang = median 20 putaran per CNI, garis = rentang min-maks, titik = nilai tiap putaran"
    fig, axes = plt.subplots(2, 4, figsize=(16.0, 7.0), facecolor=SURFACE)
    for ax, (key, title, ylab, dec, conds) in zip(axes.flat, PANELS):
        style_ax(ax)
        series = [{c: np.asarray([float(r[key]) for r in vals(kond, c, condition=cd) if r[key] != ""], float)
                   for c in CNIS} for cd in conds]
        all_v, meds = group_bars(ax, series, [XL[c] for c in conds], dec, label_med=[ring[(cd, key)] for cd in conds])
        if key == "jain_index":
            ax.axhline(1.0, color=MUTED, linewidth=0.7, linestyle="--", zorder=1)
            ax.set_ylim(0, 1.16)
        else:
            ax.set_ylim(0, max(all_v) * 1.22)
        ax.set_ylabel(ylab, color=MUTED, fontsize=8)
        ax.set_title(title, fontsize=9, fontweight="bold", color=TEXT, loc="left", pad=6)
        for i, c, m in meds:
            print("kondisi", key, conds[i], c, m)
    fig.suptitle(note, fontsize=9.5, fontweight="bold", color=TEXT, x=0.01, y=0.99, ha="left")
    legend(fig)
    fig.tight_layout(rect=(0, 0, 1, 0.955))
    fig.savefig(src / "charts" / "s3-overview-id.png", dpi=180)
    plt.close(fig)

    tk = ["t01", "t02", "t03", "t04"]
    tl = ["tenant-01\n(8 aliran)", "tenant-02\n(1 aliran)", "tenant-03\n(1 aliran)", "tenant-04\n(1 aliran)"]
    fig, axes = plt.subplots(1, 3, figsize=(12.8, 4.2), facecolor=SURFACE)
    for ax, cd in zip(axes, CONDS):
        style_ax(ax)
        series = [{c: np.asarray([float(r["rx_gbps"]) for r in vals(ten, c, condition=cd, tenant=t)], float)
                   for c in CNIS} for t in tk]
        all_v, meds = group_bars(ax, series, tl, 3, fs=6.0)
        if cd != "unlim":
            ax.axhline(GOODPUT, color=TEXT, linewidth=0.9, linestyle="--", alpha=0.65, zorder=1)
        ax.set_ylim(0, max(all_v + ([1.6] if cd != "unlim" else [1.0])) * 1.22)
        ax.set_ylabel("Throughput payload TCP (Gbit/s)", color=MUTED, fontsize=8)
        ax.set_title(XL[cd].replace("\n", " "), fontsize=9, fontweight="bold", color=TEXT, loc="left", pad=6)
        for i, c, m in meds:
            print("tenant", cd, tk[i], c, m)
    fig.suptitle(note, fontsize=9.5, fontweight="bold", color=TEXT, x=0.01, y=0.99, ha="left")
    legend(fig, extra="batas 1.500 Mbit/s (payload TCP 1,432 Gbit/s)", y=0.93)
    fig.tight_layout(rect=(0, 0, 1, 0.89))
    fig.savefig(src / "charts" / "s3-tenants-id.png", dpi=180)
    plt.close(fig)
    print("hasil:", src / "charts")


if __name__ == "__main__":
    main()
