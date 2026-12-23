import argparse
import math
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

TEXT, MUTED, GRID, SURFACE = "#15191d", "#4a5158", "#e1e5e8", "#ffffff"

ROWS = [
    ("TCP 16 KB: throughput", "tcp", "T-S16K", "throughput_gbps"),
    ("TCP 16 KB: CPU host per Gbit/s", "tcp", "T-S16K", "core_per_gbps"),
    ("TCP 64 B: throughput", "tcp", "T-S64", "throughput_gbps"),
    ("TCP 64 B: CPU host per Gbit/s", "tcp", "T-S64", "core_per_gbps"),
    ("TCP CRR: laju koneksi baru", "tcp", "T-CRR", "conn_s"),
    ("TCP CRR: latensi p50", "tcp", "T-CRR", "p50_us"),
    ("TCP RR: latensi p50", "tcp", "T-RR", "p50_us"),
    ("TCP RR: latensi p99", "tcp", "T-RR", "p99_us"),
    ("UDP 1.400 B: throughput", "udp", "U-S1400", "throughput_gbps"),
    ("UDP 1.400 B: CPU host per Gbit/s", "udp", "U-S1400", "core_per_gbps"),
    ("UDP 64 B: throughput", "udp", "U-S64", "throughput_gbps"),
    ("UDP 64 B: CPU host per Gbit/s", "udp", "U-S64", "core_per_gbps"),
    ("UDP RR: CPU per 10.000 transaksi/detik", "udp", "U-RR", "core_per_10k"),
    ("UDP RR: latensi p99", "udp", "U-RR", "p99_us"),
    ("HTTP keep-alive: laju maksimum", "http", "H-MAX-KA", "qps"),
    ("HTTP keep-alive: latensi p50", "http", "H-FIX-KA", "p50_us"),
    ("HTTP koneksi baru: laju maksimum", "http", "H-MAX-NKA", "conn_s"),
    ("HTTP koneksi baru: latensi p99", "http", "H-FIX-NKA", "p99_us"),
]
PATHS = [("J1", "J1 (intra-node)"), ("J2", "J2 (inter-node)"), ("J3", "J3 (inter-node, Service)")]
STYLE = {
    "berbeda": dict(marker="o", s=45, facecolor="#22446a", edgecolor="#22446a", linewidth=1.1, zorder=4),
    "kecenderungan": dict(marker="D", s=30, facecolor="#737d87", edgecolor="#4a5158", linewidth=1.1, zorder=3),
    "setara": dict(marker="o", s=33, facecolor=SURFACE, edgecolor="#737d87", linewidth=1.1, zorder=3),
}
LABEL = {
    "berbeda": "Berbeda · rentang terpisah",
    "kecenderungan": "Kecenderungan · rentang beririsan, p < 0,05",
    "setara": "Tidak terbukti berbeda · rentang beririsan, p ≥ 0,05",
}


def kategori(r):
    if r.putusan in ("calico", "cilium"):
        return "berbeda"
    return "kecenderungan" if pd.notna(r.mw_p) and r.mw_p < 0.05 else "setara"


def signed_percent(value, decimals=0):
    if value == 0:
        return "0%"
    return f"{value:+.{decimals}f}%".replace("-", "−").replace(".", ",")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", default="results/processed/s1-jaringan-single-tenant-gcp")
    a = ap.parse_args()
    df = pd.read_csv(os.path.join(a.src, "perbandingan.csv"))
    df["kategori"] = df.apply(kategori, axis=1)
    metric_keys = [(sk, tes, met) for _, sk, tes, met in ROWS]
    data = df[df.jalur.isin([jalur for jalur, _ in PATHS])]
    data = data.set_index(["skenario", "tes", "metrik"])
    data = data.loc[data.index.isin(metric_keys)]
    directions = data["lebih_baik"].to_dict()
    data = data.set_index("jalur", append=True)
    max_delta = data["selisih_pct"].abs().max()
    tick_limit = max(20, math.ceil(max_delta / 10) * 10) if pd.notna(max_delta) else 20

    n = len(ROWS)
    fig, axes = plt.subplots(1, 3, figsize=(12, 0.34 * n + 1.6), dpi=200, sharey=True, facecolor=SURFACE)
    for ax, (jalur, judul) in zip(axes, PATHS):
        ax.set_facecolor(SURFACE)
        ax.axvline(0, color=MUTED, linewidth=0.9, zorder=1)
        for i, (_, sk, tes, met) in enumerate(ROWS):
            ax.axhline(i, color=GRID, linewidth=0.6, zorder=0)
            key = (sk, tes, met, jalur)
            if key not in data.index:
                continue
            r = data.loc[key]
            x = r.selisih_pct
            if not math.isfinite(x):
                continue
            ax.scatter([x], [i], **STYLE[r.kategori])
            if r.kategori == "berbeda" or key == ("udp", "U-RR", "p99_us", "J1"):
                ax.annotate(signed_percent(x, 1), (x, i), xytext=(0, 5),
                            textcoords="offset points", ha="center", va="bottom", fontsize=7.5, color=TEXT)
        ax.set_xlim(-tick_limit - 3, tick_limit + 3)
        ax.set_ylim(n - 0.4, -0.8)
        ax.set_title(judul, loc="left", color=TEXT, fontsize=10, weight="bold", pad=6)
        ax.set_xticks(range(-tick_limit, tick_limit + 1, 10))
        ax.tick_params(colors=MUTED, labelsize=8.5, length=0)
        ax.xaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: signed_percent(v)))
        for s in ["top", "right", "left"]:
            ax.spines[s].set_visible(False)
        ax.spines["bottom"].set_color(GRID)
    arrows = {"tinggi": "↑", "rendah": "↓"}
    row_labels = [f"{label}  {arrows.get(directions.get(key), '')}"
                  for (label, *_), key in zip(ROWS, metric_keys)]
    axes[0].set_yticks(range(n), row_labels, color=TEXT, fontsize=8.5)

    fig.tight_layout(rect=(0, 0.14, 1, 0.94))
    panel_center = (axes[0].get_position().x0 + axes[-1].get_position().x1) / 2
    fig.text(panel_center, 0.112, "Selisih median Cilium terhadap Calico (%)",
             ha="center", color=TEXT, fontsize=10, weight="bold")
    fig.text(panel_center, 0.082, "Negatif = nilai Cilium lebih rendah     ·     Positif = nilai Cilium lebih tinggi",
             ha="center", color=MUTED, fontsize=8.5)
    fig.text(0.5, 0.972, "↑ Lebih tinggi lebih baik     ·     ↓ Lebih rendah lebih baik",
             ha="center", va="top", color=MUTED, fontsize=9)
    handles = [axes[0].scatter([], [], **style) for style in STYLE.values()]
    fig.legend(handles, list(LABEL.values()), loc="lower center", ncol=3, frameon=False, fontsize=8.5,
               labelcolor=TEXT, bbox_to_anchor=(0.5, 0.012), handletextpad=0.4, columnspacing=1.4)
    out = os.path.join(a.src, "charts", "e2e-selisih.png")
    fig.savefig(out, facecolor=SURFACE)
    plt.close(fig)
    print(out)

    print(df[df.jalur != "J0"].kategori.value_counts().to_dict())


if __name__ == "__main__":
    main()
