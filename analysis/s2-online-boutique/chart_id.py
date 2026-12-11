import argparse
import csv
import pathlib
import statistics as st
from decimal import ROUND_HALF_UP, Decimal

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = pathlib.Path(__file__).resolve().parents[2]
COLORS = {"calico": "#2a6fdb", "cilium": "#e8743b"}
NAMES = {"calico": "Calico eBPF", "cilium": "Cilium eBPF"}

PANELS = [
    ("p50_ms", "Latensi p50 (ms)", 2),
    ("p99_ms", "Latensi p99 (ms)", 2),
    ("error_pct", "Error rate (%)", 3),
    ("host_cores_per_1k_rps", "CPU host per 1.000 request/detik (core)", 2),
    ("agent_cpu_m", "CPU agen per node (millicore)", 2),
    ("agent_mem_mi", "RAM agen per node (MiB)", 2),
    ("cni_all_cpu_m", "CPU seluruh pod CNI, 2 worker (millicore)", 2),
    ("cni_all_mem_mi", "RAM seluruh pod CNI, 2 worker (MiB)", 2),
    ("jain_rps", "Jain's fairness index laju request", 4),
    ("jain_net", "Jain's fairness index bandwidth", 4),
    ("rps_total", "Laju request total (request/detik, cek beban)", 1),
    None,
]


def id_num(x, d):
    x = Decimal(repr(float(x))).quantize(Decimal(1).scaleb(-d), rounding=ROUND_HALF_UP)
    return f"{x:,.{d}f}".replace(",", "_").replace(".", ",").replace("_", ".")


def tick(y, _):
    s = f"{float(y):.6f}".rstrip("0").rstrip(".")
    return id_num(y, len(s.split(".")[1]) if "." in s else 0)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", default=str(ROOT / "results/processed/s2-online-boutique-v2"))
    a = ap.parse_args()
    src = pathlib.Path(a.src)
    rows = list(csv.DictReader((src / "putaran.csv").open()))
    cnis = [c for c in ("calico", "cilium") if any(r["cni"] == c for r in rows)]
    n = {c: sum(r["cni"] == c for r in rows) for c in cnis}

    fig, axes = plt.subplots(3, 4, figsize=(16, 10.5))
    for ax, p in zip(axes.flat, PANELS):
        if p is None:
            ax.axis("off")
            continue
        key, title, dec = p
        for i, c in enumerate(cnis):
            v = [float(r[key]) for r in rows if r["cni"] == c and r.get(key)]
            med = st.median(v)
            ax.bar(i, med, color=COLORS[c], width=0.6)
            ax.errorbar(i, med, yerr=[[med - min(v)], [max(v) - med]], color="black", capsize=6)
            ax.scatter([i] * len(v), v, color="black", s=10, zorder=3)
            ax.annotate(id_num(med, dec), (i + 0.31, med), textcoords="offset points", xytext=(2, 0),
                        ha="left", va="center", fontsize=9)
            print(f"{key:24s} {c}: {id_num(med, dec)} [{id_num(min(v), dec)}-{id_num(max(v), dec)}]")
        ax.set_xticks(range(len(cnis)), [NAMES[c] for c in cnis])
        ax.set_xlim(-0.5, len(cnis) - 0.5 + 0.3)
        ax.set_ylim(bottom=0)
        ax.set_title(title, fontsize=11)
        ax.yaxis.set_major_formatter(tick)
    nr = min(n.values())
    fig.suptitle(f"Batang = median {nr} putaran per CNI, garis = rentang min-maks, titik = nilai tiap putaran",
                 fontsize=11)
    fig.tight_layout()
    out = src / "online-boutique-id.png"
    fig.savefig(out, dpi=130)
    print("hasil:", out)


if __name__ == "__main__":
    main()
