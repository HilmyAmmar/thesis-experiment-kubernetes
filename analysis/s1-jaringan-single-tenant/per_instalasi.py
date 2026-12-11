import argparse
import os

import numpy as np
import pandas as pd

KEYS = ["skenario", "jalur", "tes", "metrik"]
CNIS = ["calico", "cilium"]
PER_INSTALASI = 5


def kategori(pb):
    pisah = (pb.max_calico < pb.min_cilium) | (pb.max_cilium < pb.min_calico)
    return np.where(pisah, "berbeda", np.where(pb.mw_p.fillna(1) < 0.05, "kecenderungan", "setara"))


def median_instalasi(hasil):
    h = hasil.assign(instalasi=(hasil.putaran - 1) // PER_INSTALASI + 1)
    w = h.groupby(KEYS + ["cni", "instalasi"]).nilai.median().unstack(["cni", "instalasi"])
    w.columns = [f"{c}_inst{i}" for c, i in w.columns]
    return w.reset_index()


def arah_sama(t, n_inst):
    arah = np.sign(t.median_cilium - t.median_calico).to_numpy()
    per = np.column_stack([np.sign(t[f"cilium_inst{i}"] - t[f"calico_inst{i}"]) for i in range(1, n_inst + 1)])
    return (per == arah[:, None]).sum(axis=1)


def angka(x):
    return "–" if pd.isna(x) else f"{x:.4g}"


def tulis_md(t, n_inst, path):
    with open(path, "w", encoding="utf-8") as f:
        f.write("# S1 Kinerja Jaringan Single-Tenant · Median per instalasi\n\n"
                f"Instalasi #i = putaran {PER_INSTALASI}(i-1)+1 sampai {PER_INSTALASI}i. Arah sama = jumlah pasangan "
                "instalasi (Calico #i vs Cilium #i) yang arah selisihnya sama dengan arah median 20 putaran.\n\n"
                "| Skenario | Jalur | Uji | Metrik | Calico (#1 / #2 / #3 / #4) | Cilium (#1 / #2 / #3 / #4) | "
                "Kategori | p | Arah sama |\n|---|---|---|---|---|---|---|---|---|\n")
        for _, r in t.iterrows():
            cal = " / ".join(angka(r[f"calico_inst{i}"]) for i in range(1, n_inst + 1))
            cil = " / ".join(angka(r[f"cilium_inst{i}"]) for i in range(1, n_inst + 1))
            f.write(f"| {r.skenario} | {r.jalur} | {r.tes} | {r.metrik} | {cal} | {cil} | {r.kategori} | "
                    f"{angka(r.mw_p)} | {r.arah_sama}/{n_inst} |\n")
        f.write("\n## Konsistensi per kategori\n\n| Kategori | Jumlah | Arah sama di semua instalasi |\n|---|---|---|\n")
        for k in ["berbeda", "kecenderungan", "setara"]:
            s = t[t.kategori == k]
            f.write(f"| {k} | {len(s)} | {(s.arah_sama == n_inst).sum()} |\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", default="results/processed/s1-jaringan-single-tenant-gcp")
    a = ap.parse_args()
    hasil = pd.read_csv(os.path.join(a.src, "hasil.csv"))
    pb = pd.read_csv(os.path.join(a.src, "perbandingan.csv"))
    n_inst = int(np.ceil(hasil.putaran.max() / PER_INSTALASI))

    t = pb.merge(median_instalasi(hasil), on=KEYS, how="left")
    t["kategori"] = kategori(t)
    t["arah_sama"] = arah_sama(t, n_inst)
    kolom = (KEYS + [f"{c}_inst{i}" for c in CNIS for i in range(1, n_inst + 1)]
             + ["median_calico", "median_cilium", "selisih_pct", "mw_p", "kategori", "arah_sama"])
    t = t[kolom]
    t.to_csv(os.path.join(a.src, "per-instalasi.csv"), index=False)
    tulis_md(t, n_inst, os.path.join(a.src, "per-instalasi.md"))

    for k in ["berbeda", "kecenderungan"]:
        s = t[t.kategori == k]
        print(f"{k}: {len(s)} perbandingan, arah sama di {n_inst} instalasi: {(s.arah_sama == n_inst).sum()}")
    print(f"hasil: {a.src}/per-instalasi.csv, per-instalasi.md")


if __name__ == "__main__":
    main()
