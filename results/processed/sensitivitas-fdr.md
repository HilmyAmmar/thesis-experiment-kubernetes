# Uji Sensitivitas Benjamini-Hochberg (FDR q* = 0.05)

| Skenario | Jumlah perbandingan | Tidak terbukti berbeda | Kecenderungan (p < 0,05) | Kecenderungan bertahan (BH per skenario) | Kecenderungan bertahan (BH global) | Berbeda | Berbeda bertahan (BH) |
|---|---|---|---|---|---|---|---|
| Kinerja Jaringan *Single-Tenant* (S1) | 176 | 102 | 58 | 45 | 50 | 16 | 16 |
| Kinerja Online Boutique (S2) | 10 | 4 | 2 | 1 | 1 | 4 | 4 |
| Skalabilitas `NetworkPolicy` (S3) | 52 | 5 | 29 | 29 | 27 | 18 | 18 |
| Interferensi Antar-*Tenant* (S4) | 60 | 31 | 21 | 20 | 20 | 8 | 8 |
| *Bandwidth Fairness* Antar-*Tenant* (S5) | 23 | 9 | 6 | 6 | 6 | 8 | 8 |
| **Total** | **321** | **151 (47.0%)** | **116 (36.1%)** | **101 (31.5%)** | **104 (32.4%)** | **54 (16.8%)** | **54** |

- Di luar jalur kontrol J0 (`m = 281`): seluruh `54/54` kategori Berbeda bertahan dan `89/97` kategori Kecenderungan bertahan.
- Sebaran nilai *p* pada `116` perbandingan Kecenderungan: `60` memiliki `p < 0,001`, `26` memiliki `0,001 <= p < 0,01`, dan `30` memiliki `0,01 <= p < 0,05`.

## Perbandingan Kecenderungan yang Tidak Bertahan pada BH per Skenario

| Skenario | Jalur Kontrol J0 | Perbandingan | Nilai p | Nilai q (BH skenario) | Nilai q (BH global) |
|---|---|---|---|---|---|
| S1 | Ya | `http/J0/H-FIX-KA/p50_us` | 0.0491 | 0.1168 | 0.0927 |
| S1 | Ya | `http/J0/H-FIX-KA/p99_us` | 0.0375 | 0.0917 | 0.0726 |
| S1 | Ya | `http/J0/H-MAX-KA/qps` | 0.0195 | 0.0537 | 0.0405 |
| S1 | Tidak | `http/J2/H-MAX-NKA/core_per_1k` | 0.0211 | 0.0571 | 0.0431 |
| S1 | Ya | `tcp/J0/T-RR/core_per_10k` | 0.0227 | 0.0606 | 0.0462 |
| S1 | Ya | `tcp/J0/T-S16K/retrans_pct` | 0.0269 | 0.0696 | 0.0539 |
| S1 | Ya | `tcp/J0/blok/retrans_pct` | 0.0253 | 0.0663 | 0.0510 |
| S1 | Tidak | `tcp/J2/T-CRR/p50_us` | 0.0399 | 0.0962 | 0.0767 |
| S1 | Tidak | `tcp/J2/T-CRR/p99_us` | 0.0273 | 0.0698 | 0.0545 |
| S1 | Tidak | `tcp/J3/T-CRR/conn_s` | 0.0195 | 0.0537 | 0.0405 |
| S1 | Tidak | `tcp/J3/T-CRR/p50_us` | 0.0365 | 0.0904 | 0.0709 |
| S1 | Tidak | `udp/J2/U-FIX/loss_pct` | 0.0304 | 0.0765 | 0.0603 |
| S1 | Tidak | `udp/J2/U-S64/throughput_gbps` | 0.0195 | 0.0537 | 0.0405 |
| S2 | Tidak | `p99_ms` | 0.0409 | 0.0682 | 0.0781 |
| S4 | Tidak | `cross/L2/w1_cores` | 0.0430 | 0.0890 | 0.0817 |

## Perbandingan Kecenderungan yang Tidak Bertahan pada BH Global (m = 321)

| Skenario | Jalur Kontrol J0 | Perbandingan | Nilai p | Nilai q (BH global) | Nilai q (BH skenario) |
|---|---|---|---|---|---|
| S1 | Ya | `http/J0/H-FIX-KA/p50_us` | 0.0491 | 0.0927 | 0.1168 |
| S1 | Ya | `http/J0/H-FIX-KA/p99_us` | 0.0375 | 0.0726 | 0.0917 |
| S1 | Ya | `tcp/J0/T-S16K/retrans_pct` | 0.0269 | 0.0539 | 0.0696 |
| S1 | Ya | `tcp/J0/blok/retrans_pct` | 0.0253 | 0.0510 | 0.0663 |
| S1 | Tidak | `tcp/J2/T-CRR/p50_us` | 0.0399 | 0.0767 | 0.0962 |
| S1 | Tidak | `tcp/J2/T-CRR/p99_us` | 0.0273 | 0.0545 | 0.0698 |
| S1 | Tidak | `tcp/J3/T-CRR/p50_us` | 0.0365 | 0.0709 | 0.0904 |
| S1 | Tidak | `udp/J2/U-FIX/loss_pct` | 0.0304 | 0.0603 | 0.0765 |
| S2 | Tidak | `p99_ms` | 0.0409 | 0.0781 | 0.0682 |
| S3 | Tidak | `N=10/idle_all_cpu_m` | 0.0313 | 0.0616 | 0.0354 |
| S3 | Tidak | `N=50/prop_allow_med_ms` | 0.0339 | 0.0664 | 0.0375 |
| S4 | Tidak | `cross/L2/w1_cores` | 0.0430 | 0.0817 | 0.0890 |
