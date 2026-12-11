import argparse
import glob
import json
import os
import re
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "common"))
from uji_statistik import mann_whitney

CNIS = ["calico", "cilium"]
JALUR = ["J0", "J1", "J2", "J3"]
NCPU = 16
NP_FIELDS = ["throughput", "throughput_unit", "bytes_sent", "trans_rate", "mean_us", "p50_us", "p90_us",
             "p99_us", "stddev_us", "elapsed_s"]
LEBIH_TINGGI = {"throughput_gbps", "pps", "trans_s", "conn_s", "qps"}


def runs(raw, uji=False):
    out = []
    for cni in CNIS:
        pola = "*-uji" if uji else "*-p*"
        for i, d in enumerate(sorted(glob.glob(f"{raw}/{cni}/{pola}")), 1):
            if not os.path.exists(f"{d}/DONE"):
                continue
            k = i if uji else int(re.search(r"-p(\d+)$", d).group(1))
            out.append((cni, k, d))
    return out


def load_cpu(d):
    files = sorted(glob.glob(f"{d}/cpu-*.csv"))
    if files:
        out = []
        for f in files:
            c = pd.read_csv(f)
            if len(c):
                out.append((c, int(c.ncpu.iloc[0])))
        return out
    return [(pd.read_csv(f"{d}/cpu.csv"), NCPU)]


def cpu_window(cpus, a, b):
    total_cores = 0.0
    for cpu, ncpu in cpus:
        w = cpu[(cpu.waktu_ms >= a + 1000) & (cpu.waktu_ms <= b - 1000)]
        if len(w) < 2:
            return np.nan
        d = w.iloc[-1] - w.iloc[0]
        total = d[["user", "nice", "system", "idle", "iowait", "irq", "softirq", "steal"]].sum()
        if not total:
            return np.nan
        total_cores += (total - d.idle - d.iowait) / total * ncpu
    return total_cores


def netperf_line(path):
    try:
        last = [ln for ln in open(path).read().splitlines() if ln.strip()][-1]
    except (OSError, IndexError):
        return None
    c = last.split(",")
    if len(c) != len(NP_FIELDS):
        return None
    r = dict(zip(NP_FIELDS, c))
    for f in NP_FIELDS:
        if f != "throughput_unit":
            try:
                r[f] = float(r[f])
            except ValueError:
                r[f] = np.nan
    return r


def load_json(path):
    try:
        return json.load(open(path))
    except (OSError, ValueError):
        return None


def per_tes(cni, k, d):
    cpu = load_cpu(d)
    tes = pd.read_csv(f"{d}/tes.csv")
    rows = []

    def add(r, metrik, nilai):
        if nilai is not None and not (isinstance(nilai, float) and np.isnan(nilai)):
            rows.append(dict(cni=cni, putaran=k, skenario=r.skenario, jalur=r.jalur, tes=r.tes,
                             metrik=metrik, nilai=float(nilai)))

    for _, r in tes.iterrows():
        core = cpu_window(cpu, r.mulai_ms, r.selesai_ms)
        d_out = r.get("out_sesudah", np.nan) - r.get("out_sebelum", np.nan)
        d_ret = r.get("retrans_sesudah", np.nan) - r.get("retrans_sebelum", np.nan)
        if d_out and not np.isnan(d_out):
            add(r, "retrans_pct", d_ret / d_out * 100)
        f = f"{d}/{r.file}"
        if r.file.endswith(".txt"):
            n = netperf_line(f)
            if n is None:
                continue
            if r.tes.startswith("T-S"):
                gbps = n["throughput"] / 1000
                add(r, "throughput_gbps", gbps)
                add(r, "core_per_gbps", core / gbps if gbps else np.nan)
                if d_out and not np.isnan(d_out):
                    add(r, "seg_bytes", n["bytes_sent"] / d_out)
            else:
                rate = n["trans_rate"]
                add(r, "conn_s" if r.tes == "T-CRR" else "trans_s", rate)
                for p in ["p50_us", "p99_us"]:
                    add(r, p, n[p])
                add(r, "core_per_10k", core / (rate / 10000) if rate else np.nan)
        elif r.skenario == "udp":
            j = load_json(f)
            if not j or "end" not in j:
                continue
            s = j["end"]["sum_received"]
            got = s["packets"] - s["lost_packets"]
            gbps = s["bits_per_second"] / 1e9
            if r.tes == "U-FIX":
                add(r, "loss_pct", s["lost_percent"])
                add(r, "jitter_us", s["jitter_ms"] * 1000)
            else:
                add(r, "throughput_gbps", gbps)
                add(r, "pps", got / s["seconds"] if s["seconds"] else np.nan)
                add(r, "loss_pct_maks", s["lost_percent"])
                add(r, "core_per_gbps", core / gbps if gbps else np.nan)
        else:
            j = load_json(f)
            if not j:
                continue
            rc = j.get("RetCodes", {})
            tot = sum(rc.values())
            add(r, "error_pct", (tot - rc.get("200", 0)) / tot * 100 if tot else np.nan)
            if "MAX" in r.tes:
                q = j["ActualQPS"]
                add(r, "conn_s" if r.tes == "H-MAX-NKA" else "qps", q)
                add(r, "core_per_1k", core / (q / 1000) if q else np.nan)
            else:
                p = {int(x["Percentile"]): x["Value"] * 1e6 for x in j["DurationHistogram"]["Percentiles"]}
                for pc in (50, 99):
                    add(r, f"p{pc}_us", p.get(pc))
    return rows, tes


def retrans_blok(tes_all):
    rows = []
    t = tes_all.dropna(subset=["out_sebelum", "out_sesudah"])
    for (cni, k, sk, j), g in t.groupby(["cni", "putaran", "skenario", "jalur"]):
        out = (g.out_sesudah - g.out_sebelum).sum()
        ret = (g.retrans_sesudah - g.retrans_sebelum).sum()
        if out:
            rows.append(dict(cni=cni, putaran=k, skenario=sk, jalur=j, tes="blok", metrik="retrans_pct",
                             nilai=ret / out * 100))
    return rows


def agen_utama(cni, pod):
    return pod.startswith("calico-node-") if cni == "calico" else bool(re.fullmatch(r"cilium-[a-z0-9]{5}", pod))


def per_blok(cni, k, d):
    rows = []
    blok = pd.read_csv(f"{d}/blok.csv").set_index("blok")
    a = pd.read_csv(f"{d}/agents.csv")
    for b in blok.index:
        s, e = blok.loc[b].mulai_ms, blok.loc[b].selesai_ms
        w = a[(a.waktu_ms >= s) & (a.waktu_ms <= e)]
        sk = b if b != "idle" else "idle"
        utama = w[w.pod.map(lambda p: agen_utama(cni, p)).astype(bool)]
        utama = utama[~utama.node.str.endswith("control-plane")]
        if len(utama):
            rows += [dict(cni=cni, putaran=k, skenario=sk, jalur="blok", tes="agent", metrik="cpu_m",
                          nilai=utama.cpu_m.mean()),
                     dict(cni=cni, putaran=k, skenario=sk, jalur="blok", tes="agent", metrik="mem_mi",
                          nilai=utama.mem_mi.mean())]
        tot = w[~w.node.str.endswith("control-plane")].groupby("waktu_ms")[["cpu_m", "mem_mi"]].sum()
        if len(tot):
            rows += [dict(cni=cni, putaran=k, skenario=sk, jalur="blok", tes="semua-pod-cni", metrik="cpu_m",
                          nilai=tot.cpu_m.mean()),
                     dict(cni=cni, putaran=k, skenario=sk, jalur="blok", tes="semua-pod-cni", metrik="mem_mi",
                          nilai=tot.mem_mi.mean())]
    return rows


KEYS = ["skenario", "jalur", "tes", "metrik"]
PENDUKUNG = {"pps", "loss_pct_maks", "seg_bytes", "trans_s"}


def pendukung(df):
    return df.metrik.isin(PENDUKUNG) | ((df.metrik == "error_pct") & df.tes.str.startswith("H-MAX"))


def ringkas(df):
    return (df.groupby(["cni"] + KEYS).nilai
            .agg(median="median", min="min", max="max", n="count").reset_index())


def uji_mw(df, j):
    groups = {k: g.groupby("cni").nilai.apply(list).to_dict() for k, g in df.groupby(KEYS)}

    def p(r):
        g = groups.get(tuple(r[k] for k in KEYS), {})
        x, y = g.get("calico", []), g.get("cilium", [])
        return mann_whitney(x, y)[0] if len(x) >= 3 and len(y) >= 3 else np.nan
    j["mw_p"] = j.apply(p, axis=1) if len(j) else []
    return j


def bandingkan(rk):
    a = rk[rk.cni == "calico"].drop(columns="cni")
    b = rk[rk.cni == "cilium"].drop(columns="cni")
    j = a.merge(b, on=KEYS, suffixes=("_calico", "_cilium"))
    j["selisih_pct"] = np.where(j.median_calico != 0, (j.median_cilium - j.median_calico) / j.median_calico * 100,
                                np.nan)
    j["lebih_baik"] = np.where(j.metrik.isin(LEBIH_TINGGI), "tinggi", "rendah")
    pisah_cal = j.max_calico < j.min_cilium
    pisah_cil = j.max_cilium < j.min_calico
    tinggi = j.lebih_baik == "tinggi"
    j["putusan"] = np.select([pisah_cal & tinggi, pisah_cil & tinggi, pisah_cal & ~tinggi, pisah_cil & ~tinggi],
                             ["cilium", "calico", "calico", "cilium"], default="setara")
    j.loc[(j.n_calico < 3) | (j.n_cilium < 3), "putusan"] = "n<3"
    return j


MATRIKS = [
    ("M1 connection setup", {"tcp": ("T-CRR", "conn_s"), "udp": "— tanpa koneksi",
                             "http": ("H-MAX-NKA", "conn_s")}),
    ("M3 throughput", {"tcp": ("T-S16K", "throughput_gbps"), "udp": ("U-S1400", "throughput_gbps"),
                       "http": ("H-MAX-KA", "qps")}),
    ("M3 throughput (pesan kecil)", {"tcp": ("T-S64", "throughput_gbps"), "udp": ("U-S64", "throughput_gbps"),
                                     "http": "— satu ukuran request"}),
    ("M4 latency p50", {"tcp": ("T-RR", "p50_us"), "udp": ("U-RR", "p50_us"), "http": ("H-FIX-KA", "p50_us")}),
    ("M4 latency p99", {"tcp": ("T-RR", "p99_us"), "udp": ("U-RR", "p99_us"), "http": ("H-FIX-KA", "p99_us")}),
    ("M5a loss/error", {"tcp": "— andal (lihat M6)", "udp": ("U-FIX", "loss_pct"),
                        "http": ("H-FIX-KA", "error_pct")}),
    ("M6 retransmission", {"tcp": ("blok", "retrans_pct"), "udp": "— tidak ada retransmisi",
                           "http": ("blok", "retrans_pct")}),
    ("M7 jitter", {"tcp": "— lihat M4", "udp": ("U-FIX", "jitter_us"), "http": "— lihat M4"}),
    ("M8 CPU host per unit", {"tcp": ("T-S16K", "core_per_gbps"), "udp": ("U-S1400", "core_per_gbps"),
                              "http": ("H-MAX-KA", "core_per_1k")}),
    ("M9 CPU agent", {s: ("agent", "cpu_m") for s in ("tcp", "udp", "http")}),
    ("M9 RAM agent", {s: ("agent", "mem_mi") for s in ("tcp", "udp", "http")}),
]
SKENARIO = [("tcp", "TCP"), ("udp", "UDP"), ("http", "HTTP")]
SIMBOL = {"calico": "Calico", "cilium": "Cilium", "setara": "=", "n<3": "n<3"}


def matriks(pb):
    rows = []
    for sk, nama in SKENARIO:
        row = {"skenario": nama}
        for kolom, spec in MATRIKS:
            s = spec[sk]
            if isinstance(s, str):
                row[kolom] = s
                continue
            tes, metrik = s
            sub = pb[(pb.skenario == sk) & (pb.tes == tes) & (pb.metrik == metrik)].set_index("jalur")
            if sub.empty:
                row[kolom] = "(tidak ada data)"
            elif "blok" in sub.index:
                row[kolom] = SIMBOL[sub.loc["blok", "putusan"]]
            else:
                row[kolom] = " · ".join(f"{j} {SIMBOL[sub.loc[j, 'putusan']]}" for j in JALUR if j in sub.index)
        rows.append(row)
    return pd.DataFrame(rows)


def angka(x):
    if pd.isna(x):
        return "–"
    a = abs(x)
    return f"{x:,.0f}" if a >= 1000 else f"{x:.0f}" if a >= 100 else f"{x:.1f}" if a >= 10 else \
        f"{x:.2f}" if a >= 0.1 else f"{x:.3g}"


def tabel_md(pb):
    out = []
    for sk, nama in SKENARIO + [("idle", "Idle (baseline resource)")]:
        sub = pb[pb.skenario == sk]
        if sub.empty:
            continue
        out += [f"## {nama}", "", "| Tes | Metrik | Jalur | Calico | Cilium | Selisih | Putusan | Mann-Whitney p |",
                "|---|---|---|---|---|---|---|---|"]
        for _, r in sub.sort_values(["tes", "metrik", "jalur"]).iterrows():
            out.append(f"| {r.tes} | {r.metrik} | {r.jalur} | {angka(r.median_calico)} "
                       f"[{angka(r.min_calico)}–{angka(r.max_calico)}] | {angka(r.median_cilium)} "
                       f"[{angka(r.min_cilium)}–{angka(r.max_cilium)}] | "
                       f"{'–' if pd.isna(r.selisih_pct) else f'{r.selisih_pct:+.1f}%'} | {SIMBOL[r.putusan]} | "
                       f"{'–' if pd.isna(r.get('mw_p', np.nan)) else f'{r.mw_p:.3f}'} |")
        out.append("")
    return "\n".join(out)


def pendukung_md(pd_):
    out = ["## Data pendukung (tidak dibandingkan)", "",
           "Nilai di bawah ini dipakai untuk menjelaskan hasil, bukan metrik yang dibandingkan, sehingga tidak diberi "
           "putusan dan tidak diuji Mann-Whitney.", "",
           "| Blok | Tes | Metrik | Jalur | Calico | Cilium | Selisih |", "|---|---|---|---|---|---|---|"]
    for _, r in pd_.sort_values(["skenario", "tes", "metrik", "jalur"]).iterrows():
        out.append(f"| {r.skenario} | {r.tes} | {r.metrik} | {r.jalur} | {angka(r.median_calico)} "
                   f"[{angka(r.min_calico)}–{angka(r.max_calico)}] | {angka(r.median_cilium)} "
                   f"[{angka(r.min_cilium)}–{angka(r.max_cilium)}] | "
                   f"{'–' if pd.isna(r.selisih_pct) else f'{r.selisih_pct:+.1f}%'} |")
    return "\n".join(out) + "\n"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", action="append")
    ap.add_argument("--out", default="results/processed/s1-jaringan-single-tenant-gcp")
    ap.add_argument("--uji", action="store_true")
    a = ap.parse_args()
    if a.uji and a.out == "results/processed/s1-jaringan-single-tenant-gcp":
        a.out = "results/uji/s1-jaringan-single-tenant-gcp-analisis"
    os.makedirs(a.out, exist_ok=True)
    sources = []
    for spec in a.raw or ["results/raw/s1-jaringan-single-tenant-gcp"]:
        path, _, blocks = spec.partition(":")
        sources.append((path, set(blocks.split(",")) if blocks else {"idle", "tcp", "udp", "http"}))
    rs, rows, tes_all = [], [], []
    for path, blocks in sources:
        for cni, k, d in runs(path, a.uji):
            rs.append((cni, k, d))
            r, t = per_tes(cni, k, d)
            rows += [x for x in r if x["skenario"] in blocks]
            tes_all.append(t[t.skenario.isin(blocks)].assign(cni=cni, putaran=k))
            rows += [x for x in per_blok(cni, k, d) if x["skenario"] in blocks]
    if not rs:
        raise SystemExit(f"tidak ada run selesai di {[p for p, _ in sources]}")
    df = pd.DataFrame(rows)
    df = pd.concat([df, pd.DataFrame(retrans_blok(pd.concat(tes_all)))], ignore_index=True)
    df.to_csv(f"{a.out}/hasil.csv", index=False)
    rk = ringkas(df)
    rk.to_csv(f"{a.out}/ringkasan.csv", index=False)
    semua = bandingkan(rk)
    dukung = semua[pendukung(semua)].drop(columns=["lebih_baik", "putusan"])
    dukung.to_csv(f"{a.out}/pendukung.csv", index=False)
    pb = uji_mw(df, semua[~pendukung(semua)].reset_index(drop=True))
    pb.to_csv(f"{a.out}/perbandingan.csv", index=False)
    mx = matriks(pb)
    mx.to_csv(f"{a.out}/matriks.csv", index=False)
    n = {c: sorted({k for cc, k, _ in rs if cc == c}) for c in CNIS}
    with open(f"{a.out}/matriks.md", "w") as f:
        src = "; ".join(f"{p} ({','.join(sorted(b))})" for p, b in sources)
        f.write(f"# S1 Kinerja Jaringan Single-Tenant · Matriks ringkasan\n\nSumber data: {src}.\n\nPutaran: Calico {n['calico']}, Cilium {n['cilium']}. "
                "Isi sel: CNI yang lebih baik per jalur (rentang min–maks tidak tumpang tindih), "
                "\"=\" kalau setara. J0 adalah kontrol. Sel sumber daya berlaku per blok TCP, UDP, atau HTTP.\n\n")
        t = mx.set_index("skenario").T
        f.write("| Metrik | " + " | ".join(t.columns) + " |\n|---|" + "---|" * len(t.columns) + "\n")
        for m, r in t.iterrows():
            f.write(f"| {m} | " + " | ".join(r.values) + " |\n")
    with open(f"{a.out}/tabel.md", "w") as f:
        f.write("# S1 Kinerja Jaringan Single-Tenant · Tabel rinci (median [min–maks]; Mann-Whitney p sebagai pelengkap)\n\n" + tabel_md(pb)
                + "\n" + pendukung_md(dukung))
    print(f"{len(rs)} run → {a.out}")
    print(t.to_string())


if __name__ == "__main__":
    main()
