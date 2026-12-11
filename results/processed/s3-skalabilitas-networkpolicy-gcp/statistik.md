# S3 Policy Scalability — Statistical, Scaling & Validity Checks

## 1. Scale `N = 5` — Mann-Whitney & per-installation medians

| Metric | Calico median | Cilium median | Cilium vs Calico | Overlap | MW p | Calico per install | Cilium per install |
|---|---|---|---|---|---|---|---|
| S3-M1 Propagation — deny (ms) | 8.0 | 17.5 | 118.8% | yes | 0.000 | 7.0 / 9.0 / 9.5 / 7.0 | 18.0 / 17.0 / 17.5 / 17.5 |
| S3-M1 Propagation — allow (ms) | 18.5 | 20.2 | 9.5% | yes | 0.002 | 18.5 / 18.5 / 17.5 / 19.5 | 20.5 / 21.0 / 20.0 / 20.5 |
| S3-M2 HTTP new-conn p50 (ms) | 0.47 | 0.45 | -5.3% | yes | 0.001 | 0.49 / 0.47 / 0.47 / 0.44 | 0.46 / 0.47 / 0.43 / 0.43 |
| S3-M2 HTTP new-conn p99 (ms) | 0.69 | 0.64 | -7.0% | yes | 0.004 | 0.70 / 0.69 / 0.69 / 0.61 | 0.68 / 0.69 / 0.60 / 0.60 |
| S3-M4 Idle agent RAM, per node (MiB) | 263.8 | 452.4 | 71.5% | no | 0.000 | 263.8 / 264.2 / 263.0 / 263.8 | 452.8 / 451.0 / 453.0 / 452.0 |
| S3-M4 Idle agent CPU, per node (m) | 10.0 | 13.0 | 30.0% | yes | 0.000 | 10.5 / 11.0 / 9.5 / 9.0 | 13.0 / 14.0 / 11.2 / 11.5 |
| S3-M4 Idle all CNI pods CPU, 2 workers (m) | 29.0 | 29.2 | 0.9% | yes | 1.000 | 29.0 / 30.5 / 27.5 / 28.3 | 29.5 / 31.0 / 25.5 / 26.0 |
| S3-M4 Idle all CNI pods RAM, 2 workers (MiB) | 1009.8 | 1033.2 | 2.3% | yes | 0.000 | 1000.0 / 1022.0 / 1005.5 / 1025.0 | 1034.5 / 1030.0 / 1035.0 / 1031.0 |
| S3-M4 Churn agent RAM, per node (MiB) | 262.5 | 452.4 | 72.3% | no | 0.000 | 262.2 / 264.1 / 262.4 / 262.7 | 453.5 / 450.5 / 452.3 / 452.5 |
| S3-M4 Churn agent CPU, per node (m) | 16.6 | 12.6 | -24.3% | no | 0.000 | 17.2 / 17.0 / 16.6 / 16.1 | 13.5 / 13.3 / 11.8 / 12.2 |
| S3-M4 Churn all CNI pods CPU, 2 workers (m) | 42.9 | 28.2 | -34.3% | no | 0.000 | 43.8 / 43.2 / 43.6 / 41.0 | 30.2 / 29.7 / 26.6 / 27.2 |
| S3-M4 Churn all CNI pods RAM, 2 workers (MiB) | 1009.7 | 1032.3 | 2.2% | yes | 0.000 | 999.3 / 1011.0 / 1006.3 / 1018.0 | 1035.6 / 1029.2 / 1033.5 / 1031.2 |
| S3-M5 Batch tenant readiness (s) | 4.26 | 3.90 | -8.4% | yes | 0.002 | 4.37 / 4.21 / 4.19 / 4.61 | 3.94 / 3.84 / 4.03 / 3.87 |

## 1. Scale `N = 10` — Mann-Whitney & per-installation medians

| Metric | Calico median | Cilium median | Cilium vs Calico | Overlap | MW p | Calico per install | Cilium per install |
|---|---|---|---|---|---|---|---|
| S3-M1 Propagation — deny (ms) | 8.0 | 18.5 | 131.2% | yes | 0.000 | 6.0 / 6.0 / 8.0 / 14.0 | 19.5 / 18.5 / 17.5 / 18.5 |
| S3-M1 Propagation — allow (ms) | 20.5 | 20.0 | -2.4% | yes | 0.353 | 21.0 / 20.5 / 21.0 / 20.0 | 19.5 / 21.0 / 19.5 / 20.0 |
| S3-M2 HTTP new-conn p50 (ms) | 0.47 | 0.45 | -4.9% | yes | 0.001 | 0.49 / 0.47 / 0.47 / 0.44 | 0.46 / 0.46 / 0.43 / 0.43 |
| S3-M2 HTTP new-conn p99 (ms) | 0.69 | 0.65 | -6.1% | yes | 0.003 | 0.70 / 0.70 / 0.69 / 0.63 | 0.67 / 0.67 / 0.60 / 0.61 |
| S3-M4 Idle agent RAM, per node (MiB) | 264.0 | 460.9 | 74.6% | no | 0.000 | 264.2 / 265.0 / 264.8 / 263.5 | 460.2 / 463.5 / 459.8 / 466.2 |
| S3-M4 Idle agent CPU, per node (m) | 11.2 | 13.0 | 15.6% | yes | 0.066 | 10.8 / 14.8 / 11.5 / 10.0 | 13.5 / 14.2 / 11.5 / 12.0 |
| S3-M4 Idle all CNI pods CPU, 2 workers (m) | 32.2 | 29.0 | -10.1% | yes | 0.031 | 35.5 / 42.5 / 31.0 / 28.5 | 30.0 / 31.5 / 26.0 / 27.0 |
| S3-M4 Idle all CNI pods RAM, 2 workers (MiB) | 1013.8 | 1050.9 | 3.7% | yes | 0.000 | 1014.5 / 1011.0 / 1013.0 / 1019.5 | 1048.5 / 1056.5 / 1048.5 / 1060.5 |
| S3-M4 Churn agent RAM, per node (MiB) | 263.4 | 461.6 | 75.3% | no | 0.000 | 263.4 / 264.5 / 263.7 / 263.1 | 461.5 / 462.5 / 460.8 / 464.9 |
| S3-M4 Churn agent CPU, per node (m) | 17.1 | 13.3 | -22.3% | yes | 0.000 | 18.4 / 16.8 / 17.6 / 16.5 | 14.1 / 14.4 / 12.2 / 12.6 |
| S3-M4 Churn all CNI pods CPU, 2 workers (m) | 43.5 | 29.9 | -31.1% | no | 0.000 | 46.0 / 42.4 / 44.8 / 42.8 | 31.3 / 31.8 / 27.6 / 28.0 |
| S3-M4 Churn all CNI pods RAM, 2 workers (MiB) | 1017.3 | 1052.8 | 3.5% | yes | 0.000 | 1006.8 / 1022.6 / 1010.6 / 1019.4 | 1051.8 / 1054.4 / 1050.3 / 1057.8 |
| S3-M5 Batch tenant readiness (s) | 6.14 | 5.46 | -11.1% | yes | 0.108 | 6.15 / 6.59 / 6.13 / 6.12 | 5.27 / 6.15 / 5.20 / 6.38 |

## 1. Scale `N = 20` — Mann-Whitney & per-installation medians

| Metric | Calico median | Cilium median | Cilium vs Calico | Overlap | MW p | Calico per install | Cilium per install |
|---|---|---|---|---|---|---|---|
| S3-M1 Propagation — deny (ms) | 6.5 | 18.5 | 184.6% | yes | 0.000 | 6.0 / 5.5 / 10.0 / 7.5 | 19.5 / 18.5 / 18.0 / 18.5 |
| S3-M1 Propagation — allow (ms) | 19.5 | 20.8 | 6.4% | yes | 0.014 | 20.5 / 20.0 / 14.0 / 19.5 | 21.5 / 21.0 / 19.5 / 20.0 |
| S3-M2 HTTP new-conn p50 (ms) | 0.47 | 0.45 | -6.0% | yes | 0.001 | 0.48 / 0.48 / 0.47 / 0.44 | 0.46 / 0.46 / 0.44 / 0.44 |
| S3-M2 HTTP new-conn p99 (ms) | 0.69 | 0.65 | -5.4% | yes | 0.001 | 0.71 / 0.70 / 0.69 / 0.64 | 0.68 / 0.68 / 0.60 / 0.60 |
| S3-M4 Idle agent RAM, per node (MiB) | 266.0 | 470.4 | 76.8% | no | 0.000 | 265.8 / 268.0 / 265.0 / 266.2 | 470.2 / 470.5 / 467.8 / 471.5 |
| S3-M4 Idle agent CPU, per node (m) | 10.9 | 13.8 | 26.4% | yes | 0.000 | 11.0 / 11.5 / 10.8 / 10.8 | 14.0 / 14.2 / 12.5 / 13.5 |
| S3-M4 Idle all CNI pods CPU, 2 workers (m) | 30.8 | 30.5 | -0.8% | yes | 0.924 | 31.0 / 32.0 / 30.0 / 31.5 | 31.0 / 31.5 / 28.0 / 30.0 |
| S3-M4 Idle all CNI pods RAM, 2 workers (MiB) | 1031.8 | 1070.0 | 3.7% | yes | 0.000 | 1035.5 / 1024.0 / 1039.5 / 1027.5 | 1070.0 / 1070.5 / 1064.5 / 1070.0 |
| S3-M4 Churn agent RAM, per node (MiB) | 265.2 | 468.6 | 76.7% | no | 0.000 | 264.6 / 266.2 / 264.8 / 265.5 | 468.6 / 468.3 / 468.7 / 471.9 |
| S3-M4 Churn agent CPU, per node (m) | 18.5 | 14.1 | -23.7% | yes | 0.000 | 18.6 / 19.2 / 18.4 / 17.9 | 14.7 / 15.0 / 12.9 / 13.2 |
| S3-M4 Churn all CNI pods CPU, 2 workers (m) | 46.6 | 31.2 | -33.1% | no | 0.000 | 46.7 / 47.7 / 45.8 / 46.5 | 32.6 / 33.0 / 28.8 / 29.3 |
| S3-M4 Churn all CNI pods RAM, 2 workers (MiB) | 1024.8 | 1067.2 | 4.1% | no | 0.000 | 1019.8 / 1028.5 / 1025.3 / 1019.5 | 1066.7 / 1067.6 / 1066.8 / 1071.0 |
| S3-M5 Batch tenant readiness (s) | 11.16 | 8.99 | -19.5% | no | 0.000 | 11.58 / 10.90 / 11.01 / 10.96 | 9.04 / 9.23 / 9.15 / 8.66 |

## 1. Scale `N = 50` — Mann-Whitney & per-installation medians

| Metric | Calico median | Cilium median | Cilium vs Calico | Overlap | MW p | Calico per install | Cilium per install |
|---|---|---|---|---|---|---|---|
| S3-M1 Propagation — deny (ms) | 6.5 | 20.5 | 215.4% | yes | 0.000 | 6.5 / 7.5 / 5.5 / 6.5 | 21.0 / 19.5 / 21.5 / 21.0 |
| S3-M1 Propagation — allow (ms) | 20.2 | 22.0 | 8.6% | yes | 0.034 | 17.5 / 22.0 / 15.5 / 21.5 | 21.0 / 22.5 / 21.5 / 22.0 |
| S3-M2 HTTP new-conn p50 (ms) | 0.48 | 0.45 | -6.1% | yes | 0.000 | 0.49 / 0.48 / 0.47 / 0.45 | 0.46 / 0.47 / 0.44 / 0.44 |
| S3-M2 HTTP new-conn p99 (ms) | 0.70 | 0.69 | -1.9% | yes | 0.011 | 0.70 / 0.70 / 0.70 / 0.68 | 0.70 / 0.70 / 0.67 / 0.63 |
| S3-M4 Idle agent RAM, per node (MiB) | 270.3 | 487.6 | 80.4% | no | 0.000 | 269.2 / 270.5 / 270.5 / 270.2 | 487.5 / 486.8 / 487.8 / 488.0 |
| S3-M4 Idle agent CPU, per node (m) | 11.5 | 16.9 | 47.3% | yes | 0.000 | 12.2 / 13.0 / 11.7 / 10.0 | 19.2 / 17.5 / 16.5 / 15.5 |
| S3-M4 Idle all CNI pods CPU, 2 workers (m) | 31.8 | 36.8 | 15.7% | yes | 0.006 | 34.0 / 34.5 / 32.0 / 29.0 | 42.0 / 38.0 / 36.0 / 34.0 |
| S3-M4 Idle all CNI pods RAM, 2 workers (MiB) | 1042.2 | 1108.0 | 6.3% | no | 0.000 | 1042.0 / 1037.5 / 1052.0 / 1041.0 | 1108.0 / 1104.5 / 1109.5 / 1108.0 |
| S3-M4 Churn agent RAM, per node (MiB) | 270.0 | 488.3 | 80.9% | no | 0.000 | 269.4 / 270.7 / 270.8 / 269.0 | 488.2 / 487.2 / 488.4 / 488.6 |
| S3-M4 Churn agent CPU, per node (m) | 22.2 | 17.1 | -22.9% | no | 0.000 | 22.5 / 22.7 / 22.1 / 20.9 | 17.7 / 18.3 / 15.8 / 16.8 |
| S3-M4 Churn all CNI pods CPU, 2 workers (m) | 53.7 | 37.1 | -30.9% | no | 0.000 | 54.0 / 56.0 / 53.8 / 50.8 | 38.3 / 39.8 / 34.7 / 36.3 |
| S3-M4 Churn all CNI pods RAM, 2 workers (MiB) | 1038.7 | 1108.7 | 6.7% | no | 0.000 | 1039.4 / 1038.2 / 1044.5 / 1037.8 | 1109.8 / 1105.7 / 1109.3 / 1108.0 |
| S3-M5 Batch tenant readiness (s) | 26.31 | 20.36 | -22.6% | yes | 0.000 | 27.38 / 26.77 / 26.05 / 25.90 | 20.04 / 20.56 / 20.33 / 19.97 |

## 2. Within-round scaling growth (`N = 5 -> 50`), supporting (not compared)

| Value | Calico median [min–max] | Cilium median [min–max] | Calico per install | Cilium per install |
|---|---|---|---|---|
| Agent RAM growth per node Δ(N_max − N_min) (MiB) | 6.50 [3.50–10.50] | 34.62 [23.25–38.75] | 6.00 / 6.08 / 6.92 / 7.00 | 34.75 / 35.75 / 34.50 / 33.50 |
| Agent RAM slope per node (MiB / tenant) | 0.144 [0.078–0.233] | 0.769 [0.517–0.861] | 0.133 / 0.135 / 0.154 / 0.156 | 0.772 / 0.794 / 0.767 / 0.744 |
| Deny propagation Δ(N_max − N_min) (ms) | -2.2 [-7.0–2.5] | 3.5 [-8.0–8.0] | -1.5 / -1.5 / -3.5 / -1.5 | 4.5 / 3.0 / 4.5 / 3.5 |
| Allow propagation Δ(N_max − N_min) (ms) | 1.0 [-6.5–8.5] | 1.2 [-4.5–5.5] | -1.0 / 4.0 / -0.5 / 3.0 | 1.0 / 1.5 / 2.0 / 1.0 |
| M2 new-conn p99 Δ(N_max − N_min) (ms) | 0.02 [-0.01–0.12] | 0.03 [-0.00–0.09] | 0.01 / 0.01 / 0.02 / 0.04 | 0.02 / 0.03 / 0.07 / 0.04 |
| M5 readiness Δ(N_max − N_min) (s) | 21.89 [19.49–24.45] | 16.27 [13.70–31.38] | 22.19 / 22.66 / 21.93 / 21.66 | 16.10 / 16.72 / 16.28 / 16.20 |

## 3. Sweep-order hysteresis check at `N = 5` (`asc` fresh vs `desc` after larger N)

| CNI | Metric | `asc` median (`N` first) | `desc` median (`N` after `50`) | `desc − asc` | MW p |
|---|---|---|---|---|---|
| calico | Idle agent RAM (MiB) | 263.4 | 264.0 | 0.6 | 0.289 |
| calico | Allow propagation (ms) | 18.5 | 18.8 | 0.2 | 0.648 |
| cilium | Idle agent RAM (MiB) | 451.1 | 456.1 | 5.0 | 0.004 |
| cilium | Allow propagation (ms) | 20.0 | 20.8 | 0.8 | 0.319 |

## 4. Propagation trial validity & HTTP audit

| CNI | `N` | Valid `deny` | Valid `allow` | `t1 < t0_after` count | Median probe step (ms) | M2 QPS [min–max] | M2 err % |
|---|---|---|---|---|---|---|---|
| calico | 5 | 200/200 | 200/200 | 0 | 20.00 | 200.0 [200.0–200.0] | 0.00% |
| calico | 10 | 200/200 | 200/200 | 0 | 20.00 | 200.0 [200.0–200.0] | 0.00% |
| calico | 20 | 200/200 | 200/200 | 0 | 20.00 | 200.0 [200.0–200.0] | 0.00% |
| calico | 50 | 200/200 | 200/200 | 0 | 20.00 | 200.0 [200.0–200.0] | 0.00% |
| cilium | 5 | 200/200 | 200/200 | 0 | 20.00 | 200.0 [200.0–200.0] | 0.00% |
| cilium | 10 | 200/200 | 200/200 | 0 | 20.00 | 200.0 [200.0–200.0] | 0.00% |
| cilium | 20 | 200/200 | 200/200 | 0 | 20.00 | 200.0 [200.0–200.0] | 0.00% |
| cilium | 50 | 200/200 | 200/200 | 0 | 20.00 | 200.0 [200.0–200.0] | 0.00% |

