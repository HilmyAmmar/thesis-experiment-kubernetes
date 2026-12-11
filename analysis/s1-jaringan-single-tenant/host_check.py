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
TEXT, MUTED, GRID, SURFACE = "#0b0b0b", "#52514e", "#e4e3df", "#fcfcfb"
RATES = [("tcp", "T-S16K", "throughput_gbps", "TCP throughput 16 KB"),
         ("tcp", "T-S64", "throughput_gbps", "TCP throughput 64 B"),
         ("tcp", "T-RR", "trans_s", "TCP_RR transactions/s"),
         ("tcp", "T-CRR", "conn_s", "TCP_CRR connections/s"),
         ("udp", "U-S1400", "throughput_gbps", "UDP throughput 1,400 B"),
         ("udp", "U-S64", "throughput_gbps", "UDP throughput 64 B"),
         ("udp", "U-RR", "trans_s", "UDP_RR transactions/s"),
         ("http", "H-MAX-KA", "qps", "HTTP max requests/s, keep-alive"),
         ("http", "H-MAX-NKA", "conn_s", "HTTP max requests/s, new connection")]


def putusan(a, b):
    if len(a) < 3 or len(b) < 3:
        return "n<3"
    if a.min() > b.max():
        return "calico"
    if b.min() > a.max():
        return "cilium"
    return "setara"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", default="results/processed/s1-jaringan-single-tenant-gcp")
    a = ap.parse_args()
    h = pd.read_csv(os.path.join(a.src, "hasil.csv"))
    rows_j0, rows_r = [], []
    for sk, tes, m, lab in RATES:
        sub = h[(h.skenario == sk) & (h.tes == tes) & (h.metrik == m)]
        p = sub.pivot_table(index=["cni", "putaran"], columns="jalur", values="nilai")
        for (cni, k), r in p.iterrows():
            rows_j0.append(dict(tes=tes, label=lab, cni=cni, putaran=k, j0=r.get("J0")))
        for j in ["J1", "J2", "J3"]:
            if j not in p or "J0" not in p:
                continue
            ratio = (p[j] / p["J0"]).rename("rasio").reset_index()
            raw = p[j].rename("nilai").reset_index()
            va = ratio[ratio.cni == "calico"].rasio.values
            vb = ratio[ratio.cni == "cilium"].rasio.values
            ra = raw[raw.cni == "calico"].nilai.values
            rb = raw[raw.cni == "cilium"].nilai.values
            rows_r.append(dict(tes=tes, label=lab, jalur=j,
                               rasio_calico_median=np.median(va), rasio_calico_min=va.min(), rasio_calico_max=va.max(),
                               rasio_cilium_median=np.median(vb), rasio_cilium_min=vb.min(), rasio_cilium_max=vb.max(),
                               selisih_rasio_pct=(np.median(vb) / np.median(va) - 1) * 100,
                               putusan_rasio=putusan(va, vb), putusan_mentah=putusan(ra, rb)))
    j0 = pd.DataFrame(rows_j0)
    rr = pd.DataFrame(rows_r)
    j0.to_csv(os.path.join(a.src, "host-check-j0.csv"), index=False)
    rr.to_csv(os.path.join(a.src, "host-check-rasio.csv"), index=False)

    with open(os.path.join(a.src, "host-check.md"), "w") as f:
        f.write("# S1 Kinerja Jaringan Single-Tenant · Kondisi host per putaran (kontrol J0)\n\n## J0 per putaran\n\n")
        wide = j0.pivot_table(index=["label", "cni"], columns="putaran", values="j0")
        f.write("| Metrik | CNI | " + " | ".join(f"p{c}" for c in wide.columns) + " |\n|---|---|"
                + "---|" * len(wide.columns) + "\n")
        for (lab, cni), r in wide.iterrows():
            f.write(f"| {lab} | {cni} | " + " | ".join(f"{v:,.3g}" for v in r.values) + " |\n")
        f.write("\n## Rasio Jx/J0 per putaran: median [min–maks]\n\n| Metrik | Jalur | Calico | Cilium | "
                "Selisih | Putusan rasio | Putusan nilai mentah |\n|---|---|---|---|---|---|---|\n")
        for _, r in rr.iterrows():
            f.write(f"| {r.label} | {r.jalur} | {r.rasio_calico_median:.3f} [{r.rasio_calico_min:.3f}–"
                    f"{r.rasio_calico_max:.3f}] | {r.rasio_cilium_median:.3f} [{r.rasio_cilium_min:.3f}–"
                    f"{r.rasio_cilium_max:.3f}] | {r.selisih_rasio_pct:+.1f}% | {r.putusan_rasio} | "
                    f"{r.putusan_mentah} |\n")

    os.makedirs(os.path.join(a.src, "charts"), exist_ok=True)
    fig, axes = plt.subplots(1, 2, figsize=(12, 3.8), dpi=160, facecolor=SURFACE,
                             gridspec_kw={"width_ratios": [1, 1.6]})
    for ax in axes:
        ax.set_facecolor(SURFACE)
        ax.tick_params(colors=MUTED, labelsize=7.5, length=0)
        ax.grid(axis="y", color=GRID, linewidth=0.8)
        ax.set_axisbelow(True)
        for s in ["top", "right", "left"]:
            ax.spines[s].set_visible(False)
        ax.spines["bottom"].set_color(GRID)
    t = j0[j0.tes == "T-S16K"]
    max_k = int(t.putaran.max()) if len(t) else 5
    bw = 0.36 if max_k <= 10 else 0.38
    off_abs = 0.18 if max_k <= 10 else 0.20
    for cni, off in (("calico", -off_abs), ("cilium", off_abs)):
        s = t[t.cni == cni].sort_values("putaran")
        axes[0].bar(s.putaran + off, s.j0, bw, color=COLOR[cni], label=NAME[cni])
        if max_k <= 8:
            for x, y in zip(s.putaran + off, s.j0):
                axes[0].annotate(f"{y:.1f}", (x, y), xytext=(0, 3), textcoords="offset points", ha="center",
                                 fontsize=6.5, color=TEXT)
    if max_k > 8:
        ticks = [1] + [k for k in range(5, max_k + 1, 5)]
        if ticks[-1] != max_k:
            ticks.append(max_k)
        axes[0].set_xticks(ticks, [f"p{k}" for k in ticks], color=MUTED, fontsize=7.5)
        mc = t[t.cni == "calico"].j0.median()
        ms = t[t.cni == "cilium"].j0.median()
        axes[0].text(0.5, 0.93, f"median: Calico {mc:.2f} · Cilium {ms:.2f} Gbit/s (all rounds {t.j0.min():.2f}–{t.j0.max():.2f})",
                     transform=axes[0].transAxes, ha="center", va="top", fontsize=7.0, color=MUTED)
    else:
        axes[0].set_xticks(range(1, max_k + 1), [f"round {k}" for k in range(1, max_k + 1)], color=MUTED, fontsize=7.5)
    axes[0].set_ylabel("Gbit/s", color=MUTED, fontsize=7.5)
    axes[0].set_ylim(0, t.j0.max() * 1.18)
    axes[0].set_title("J0 (host → host) TCP throughput 16 KB, per round", loc="left", color=TEXT, fontsize=8.5)
    sel = rr[(rr.jalur == "J1") & rr.tes.isin(["T-S16K", "T-S64", "U-S1400", "U-S64"])]
    lab = ["TCP 16 KB", "TCP 64 B", "UDP 1,400 B", "UDP 64 B"]
    for i, (_, r) in enumerate(sel.iterrows()):
        for cni, off in (("calico", -0.18), ("cilium", 0.18)):
            med, lo, hi = r[f"rasio_{cni}_median"], r[f"rasio_{cni}_min"], r[f"rasio_{cni}_max"]
            axes[1].bar(i + off, med, 0.34, color=COLOR[cni])
            axes[1].errorbar(i + off, med, yerr=[[med - lo], [hi - med]], fmt="none", ecolor=TEXT, elinewidth=0.9,
                             capsize=2.5, alpha=0.6)
            axes[1].annotate(f"{med:.2f}", (i + off, hi), xytext=(0, 3), textcoords="offset points", ha="center",
                             fontsize=6.5, color=TEXT)
    axes[1].set_xticks(range(len(sel)), lab, color=MUTED, fontsize=7.5)
    axes[1].set_ylabel("J1 ÷ J0 (same round)", color=MUTED, fontsize=7.5)
    axes[1].set_title("Same-node throughput relative to the host baseline of the same round", loc="left",
                      color=TEXT, fontsize=8.5)
    handles = [plt.Rectangle((0, 0), 1, 1, color=COLOR[c]) for c in CNIS]
    fig.legend(handles, [NAME[c] for c in CNIS], loc="upper right", frameon=False, fontsize=8, ncol=2,
               labelcolor=TEXT, bbox_to_anchor=(0.995, 0.99))
    fig.text(0.01, 0.975, "S1 · Host check on the J0 control path", color=TEXT, fontsize=11, va="top", weight="bold")
    fig.tight_layout(rect=(0, 0, 1, 0.9))
    fig.savefig(os.path.join(a.src, "charts", "host-check.png"), facecolor=SURFACE)
    plt.close(fig)
    print(rr[["label", "jalur", "selisih_rasio_pct", "putusan_rasio", "putusan_mentah"]].round(1).to_string(index=False))


if __name__ == "__main__":
    main()
