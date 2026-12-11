import argparse
import os
import sys

import matplotlib
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import charts

plt = charts.plt


def idn(s):
    return s.replace(",", "X").replace(".", ",").replace("X", ".")


def fmt_id(v):
    return idn(FMT_ASLI(v))


FMT_ASLI = charts.fmt
charts.fmt = fmt_id


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", default="results/processed/s1-jaringan-single-tenant-gcp")
    a = ap.parse_args()
    out = os.path.join(a.src, "charts")
    os.makedirs(out, exist_ok=True)
    df = pd.read_csv(os.path.join(a.src, "hasil.csv"))

    sks = ["idle", "tcp", "udp", "http"]
    lab = ["Idle", "Blok TCP", "Blok UDP", "Blok HTTP"]
    spec = [("CPU agen utama (rata-rata per node)", "agent", "cpu_m", "millicore"),
            ("Memori agen utama (rata-rata per node)", "agent", "mem_mi", "MiB"),
            ("CPU seluruh pod CNI (total dua worker node)", "semua-pod-cni", "cpu_m", "millicore"),
            ("Memori seluruh pod CNI (total dua worker node)", "semua-pod-cni", "mem_mi", "MiB")]
    fig, axes = plt.subplots(1, 4, figsize=(14, 3.4), dpi=160, facecolor=charts.SURFACE)
    fig.text(0.01, 0.975, "Pemakaian sumber daya CNI per blok skenario S1", color=charts.TEXT, fontsize=11,
             va="top", weight="bold")
    charts.legend(fig, 0.99)
    for ax, (title, tes, metrik, unit) in zip(axes, spec):
        charts.style(ax)
        ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: idn(f"{v:,.10g}")))
        sub = df[(df.tes == tes) & (df.metrik == metrik)]
        groups = [s for s in sks if s in set(sub.skenario)]
        charts.bars(ax, groups, lambda s, c: sub[(sub.skenario == s) & (sub.cni == c)].nilai,
                    [lab[sks.index(s)] for s in groups], unit)
        ax.set_title(title, loc="left", color=charts.TEXT, fontsize=8.5, pad=6)
    fig.tight_layout(rect=(0, 0, 1, 0.9))
    path = os.path.join(out, "e2e-cni-blocks-id.png")
    fig.savefig(path, facecolor=charts.SURFACE)
    plt.close(fig)
    print(path)


if __name__ == "__main__":
    main()
