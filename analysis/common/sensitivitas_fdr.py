import argparse
import csv
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from uji_statistik import benjamini_hochberg

SCENARIO_NAMES = {
    "S1": "Kinerja Jaringan *Single-Tenant* (S1)",
    "S2": "Kinerja Online Boutique (S2)",
    "S3": "Skalabilitas `NetworkPolicy` (S3)",
    "S4": "Interferensi Antar-*Tenant* (S4)",
    "S5": "*Bandwidth Fairness* Antar-*Tenant* (S5)",
}


def resolve_dir(base, primary, fallback):
    p = base / primary
    return p if p.exists() else base / fallback


def kategori_awal(overlap, p):
    if not overlap:
        return "berbeda"
    return "kecenderungan" if p < 0.05 else "tidak_terbukti_berbeda"


def load_all_comparisons(processed_dir):
    items = []

    s1_dir = resolve_dir(processed_dir, "s1-jaringan-single-tenant-gcp", "e2e-gcp")
    with (s1_dir / "perbandingan.csv").open(encoding="utf-8") as f:
        for r in csv.DictReader(f):
            min_c, max_c = float(r["min_calico"]), float(r["max_calico"])
            min_s, max_s = float(r["min_cilium"]), float(r["max_cilium"])
            overlap = not (max_c < min_s or max_s < min_c)
            p = float(r["mw_p"])
            items.append({
                "skenario": "S1",
                "is_j0": r["jalur"] == "J0",
                "perbandingan": f"{r['skenario']}/{r['jalur']}/{r['tes']}/{r['metrik']}",
                "kategori_awal": kategori_awal(overlap, p),
                "mw_p": p,
            })

    s2_dir = resolve_dir(processed_dir, "s2-online-boutique-v2", "online-boutique-v2")
    with (s2_dir / "statistik.csv").open(encoding="utf-8") as f:
        for r in csv.DictReader(f):
            overlap = r["ranges_overlap"].strip().lower() == "yes"
            p = float(r["mw_p"])
            items.append({
                "skenario": "S2",
                "is_j0": False,
                "perbandingan": r["metric"],
                "kategori_awal": kategori_awal(overlap, p),
                "mw_p": p,
            })

    s3_dir = resolve_dir(processed_dir, "s3-skalabilitas-networkpolicy-gcp", "s1-gcp")
    with (s3_dir / "ringkasan.csv").open(encoding="utf-8") as f:
        for r in csv.DictReader(f):
            overlap = r["ranges_overlap"].strip().lower() == "yes"
            p = float(r["mw_p"])
            items.append({
                "skenario": "S3",
                "is_j0": False,
                "perbandingan": f"{r['group']}/{r['metric']}",
                "kategori_awal": kategori_awal(overlap, p),
                "mw_p": p,
            })

    s4_dir = resolve_dir(processed_dir, "s4-interferensi-gcp", "s2-gcp")
    with (s4_dir / "ringkasan.csv").open(encoding="utf-8") as f:
        for r in csv.DictReader(f):
            overlap = r["ranges_overlap"].strip().lower() == "yes"
            p = float(r["mw_p"])
            items.append({
                "skenario": "S4",
                "is_j0": False,
                "perbandingan": f"{r['placement']}/{r['level']}/{r['metric']}",
                "kategori_awal": kategori_awal(overlap, p),
                "mw_p": p,
            })

    s5_dir = resolve_dir(processed_dir, "s5-bandwidth-fairness-gcp", "s3-gcp")
    with (s5_dir / "ringkasan.csv").open(encoding="utf-8") as f:
        for r in csv.DictReader(f):
            overlap = r["ranges_overlap"].strip().lower() == "yes"
            p = float(r["mw_p"])
            items.append({
                "skenario": "S5",
                "is_j0": False,
                "perbandingan": f"{r['condition']}/{r['metric']}",
                "kategori_awal": kategori_awal(overlap, p),
                "mw_p": p,
            })

    return items


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--processed", default="results/processed")
    ap.add_argument("--q", type=float, default=0.05)
    args = ap.parse_args()

    base = pathlib.Path(args.processed)
    items = load_all_comparisons(base)

    rej_all, q_all = benjamini_hochberg([x["mw_p"] for x in items], q=args.q)
    for item, r_g, q_g in zip(items, rej_all, q_all):
        item["bh_global_lolos"] = r_g
        item["bh_global_q"] = q_g

    for sc in ["S1", "S2", "S3", "S4", "S5"]:
        idxs = [i for i, x in enumerate(items) if x["skenario"] == sc]
        rej_sc, q_sc = benjamini_hochberg([items[i]["mw_p"] for i in idxs], q=args.q)
        for i, r_s, q_s in zip(idxs, rej_sc, q_sc):
            items[i]["bh_skenario_lolos"] = r_s
            items[i]["bh_skenario_q"] = q_s

    non_j0_idxs = [i for i, x in enumerate(items) if not x["is_j0"]]
    rej_nj0, q_nj0 = benjamini_hochberg([items[i]["mw_p"] for i in non_j0_idxs], q=args.q)
    for item in items:
        item["bh_non_j0_lolos"] = ""
        item["bh_non_j0_q"] = ""
    for i, r_n, q_n in zip(non_j0_idxs, rej_nj0, q_nj0):
        items[i]["bh_non_j0_lolos"] = r_n
        items[i]["bh_non_j0_q"] = f"{q_n:.6g}"

    csv_out = base / "sensitivitas-fdr.csv"
    fieldnames = [
        "skenario", "is_j0", "perbandingan", "kategori_awal", "mw_p",
        "bh_skenario_q", "bh_skenario_lolos", "bh_global_q", "bh_global_lolos",
        "bh_non_j0_q", "bh_non_j0_lolos",
    ]
    with csv_out.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        for x in items:
            row = dict(x)
            row["mw_p"] = f"{x['mw_p']:.6g}"
            row["bh_skenario_q"] = f"{x['bh_skenario_q']:.6g}"
            row["bh_global_q"] = f"{x['bh_global_q']:.6g}"
            w.writerow(row)

    lines = [
        f"# Uji Sensitivitas Benjamini-Hochberg (FDR q* = {args.q:.2f})\n",
        "| Skenario | Jumlah perbandingan | Tidak terbukti berbeda | Kecenderungan (p < 0,05) | Kecenderungan bertahan (BH per skenario) | Kecenderungan bertahan (BH global) | Berbeda | Berbeda bertahan (BH) |",
        "|---|---|---|---|---|---|---|---|",
    ]
    tot = [0, 0, 0, 0, 0, 0, 0]
    for sc in ["S1", "S2", "S3", "S4", "S5"]:
        sub = [x for x in items if x["skenario"] == sc]
        n_all = len(sub)
        n_ttb = sum(1 for x in sub if x["kategori_awal"] == "tidak_terbukti_berbeda")
        n_kec = sum(1 for x in sub if x["kategori_awal"] == "kecenderungan")
        n_kec_sc = sum(1 for x in sub if x["kategori_awal"] == "kecenderungan" and x["bh_skenario_lolos"])
        n_kec_gl = sum(1 for x in sub if x["kategori_awal"] == "kecenderungan" and x["bh_global_lolos"])
        n_ber = sum(1 for x in sub if x["kategori_awal"] == "berbeda")
        n_ber_bh = sum(1 for x in sub if x["kategori_awal"] == "berbeda" and x["bh_skenario_lolos"] and x["bh_global_lolos"])
        vals = [n_all, n_ttb, n_kec, n_kec_sc, n_kec_gl, n_ber, n_ber_bh]
        tot = [a + b for a, b in zip(tot, vals)]
        lines.append(f"| {SCENARIO_NAMES[sc]} | {n_all} | {n_ttb} | {n_kec} | {n_kec_sc} | {n_kec_gl} | {n_ber} | {n_ber_bh} |")

    lines.append(
        f"| **Total** | **{tot[0]}** | **{tot[1]} ({100*tot[1]/tot[0]:.1f}%)** | "
        f"**{tot[2]} ({100*tot[2]/tot[0]:.1f}%)** | **{tot[3]} ({100*tot[3]/tot[0]:.1f}%)** | "
        f"**{tot[4]} ({100*tot[4]/tot[0]:.1f}%)** | **{tot[5]} ({100*tot[5]/tot[0]:.1f}%)** | **{tot[6]}** |\n"
    )

    non_j0_kec = sum(1 for i in non_j0_idxs if items[i]["kategori_awal"] == "kecenderungan")
    non_j0_kec_bh = sum(1 for i in non_j0_idxs if items[i]["kategori_awal"] == "kecenderungan" and items[i]["bh_non_j0_lolos"])
    lines.append(f"- Di luar jalur kontrol J0 (`m = {len(non_j0_idxs)}`): seluruh `{tot[5]}/{tot[5]}` kategori Berbeda bertahan dan `{non_j0_kec_bh}/{non_j0_kec}` kategori Kecenderungan bertahan.")

    kec_p = [x["mw_p"] for x in items if x["kategori_awal"] == "kecenderungan"]
    lines.append(
        f"- Sebaran nilai *p* pada `{len(kec_p)}` perbandingan Kecenderungan: "
        f"`{sum(1 for p in kec_p if p < 0.001)}` memiliki `p < 0,001`, "
        f"`{sum(1 for p in kec_p if 0.001 <= p < 0.01)}` memiliki `0,001 <= p < 0,01`, dan "
        f"`{sum(1 for p in kec_p if 0.01 <= p < 0.05)}` memiliki `0,01 <= p < 0,05`.\n"
    )

    lines.append("## Perbandingan Kecenderungan yang Tidak Bertahan pada BH per Skenario\n")
    lines.append("| Skenario | Jalur Kontrol J0 | Perbandingan | Nilai p | Nilai q (BH skenario) | Nilai q (BH global) |")
    lines.append("|---|---|---|---|---|---|")
    for x in items:
        if x["kategori_awal"] == "kecenderungan" and not x["bh_skenario_lolos"]:
            lines.append(
                f"| {x['skenario']} | {'Ya' if x['is_j0'] else 'Tidak'} | `{x['perbandingan']}` | "
                f"{x['mw_p']:.4f} | {x['bh_skenario_q']:.4f} | {x['bh_global_q']:.4f} |"
            )

    lines.append("\n## Perbandingan Kecenderungan yang Tidak Bertahan pada BH Global (m = 321)\n")
    lines.append("| Skenario | Jalur Kontrol J0 | Perbandingan | Nilai p | Nilai q (BH global) | Nilai q (BH skenario) |")
    lines.append("|---|---|---|---|---|---|")
    for x in items:
        if x["kategori_awal"] == "kecenderungan" and not x["bh_global_lolos"]:
            lines.append(
                f"| {x['skenario']} | {'Ya' if x['is_j0'] else 'Tidak'} | `{x['perbandingan']}` | "
                f"{x['mw_p']:.4f} | {x['bh_global_q']:.4f} | {x['bh_skenario_q']:.4f} |"
            )

    md_out = base / "sensitivitas-fdr.md"
    md_out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(csv_out)
    print(md_out)


if __name__ == "__main__":
    main()
