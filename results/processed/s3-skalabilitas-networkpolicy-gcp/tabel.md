# S3 NetworkPolicy Scalability & Propagation — Summary Tables

## Scale Point N=5 Tenants

| Metric | Calico median [min–max] | Cilium median [min–max] | Cilium vs Calico | Overlap | MW p | Reading |
|---|---|---|---|---|---|---|
| S3-M1 Propagation — deny (ms) | 8.0 [4.0–17.0] | 17.5 [12.0–20.0] | 118.8% | yes | 0.000 | tendency: Calico |
| S3-M1 Propagation — allow (ms) | 18.5 [13.0–21.5] | 20.2 [17.5–22.5] | 9.5% | yes | 0.002 | tendency: Calico |
| S3-M2 HTTP new-conn p50 (ms) | 0.47 [0.44–0.53] | 0.45 [0.43–0.47] | -5.3% | yes | 0.000 | tendency: Cilium |
| S3-M2 HTTP new-conn p99 (ms) | 0.69 [0.60–0.74] | 0.64 [0.59–0.69] | -7.0% | yes | 0.004 | tendency: Cilium |
| S3-M4 Idle agent RAM, per node (MiB) | 263.8 [253.8–267.2] | 452.4 [440.0–458.0] | 71.5% | no | 0.000 | Calico |
| S3-M4 Idle agent CPU, per node (m) | 10.0 [8.5–13.5] | 13.0 [10.8–35.8] | 30.0% | yes | 0.000 | tendency: Calico |
| S3-M4 Idle all CNI pods CPU, 2 workers (m) | 29.0 [26.0–37.0] | 29.2 [25.0–74.5] | 0.9% | yes | 1.000 | equivalent |
| S3-M4 Idle all CNI pods RAM, 2 workers (MiB) | 1009.8 [983.5–1033.5] | 1033.2 [1013.0–1045.0] | 2.3% | yes | 0.000 | tendency: Calico |
| S3-M4 Churn agent RAM, per node (MiB) | 262.5 [254.3–266.6] | 452.4 [439.9–457.4] | 72.3% | no | 0.000 | Calico |
| S3-M4 Churn agent CPU, per node (m) | 16.6 [15.8–17.9] | 12.6 [11.0–14.0] | -24.3% | no | 0.000 | Cilium |
| S3-M4 Churn all CNI pods CPU, 2 workers (m) | 42.9 [40.8–47.3] | 28.2 [25.2–31.6] | -34.3% | no | 0.000 | Cilium |
| S3-M4 Churn all CNI pods RAM, 2 workers (MiB) | 1009.7 [981.3–1027.2] | 1032.3 [1008.3–1043.8] | 2.2% | yes | 0.000 | tendency: Calico |
| S3-M5 Batch tenant readiness (s) | 4.26 [3.99–6.35] | 3.90 [3.72–5.74] | -8.4% | yes | 0.002 | tendency: Cilium |

## Scale Point N=10 Tenants

| Metric | Calico median [min–max] | Cilium median [min–max] | Cilium vs Calico | Overlap | MW p | Reading |
|---|---|---|---|---|---|---|
| S3-M1 Propagation — deny (ms) | 8.0 [3.5–18.5] | 18.5 [10.5–21.0] | 131.2% | yes | 0.000 | tendency: Calico |
| S3-M1 Propagation — allow (ms) | 20.5 [13.0–22.5] | 20.0 [14.0–23.5] | -2.4% | yes | 0.353 | equivalent |
| S3-M2 HTTP new-conn p50 (ms) | 0.47 [0.44–0.50] | 0.45 [0.43–0.50] | -4.9% | yes | 0.001 | tendency: Cilium |
| S3-M2 HTTP new-conn p99 (ms) | 0.69 [0.60–0.74] | 0.65 [0.59–0.70] | -6.1% | yes | 0.003 | tendency: Cilium |
| S3-M4 Idle agent RAM, per node (MiB) | 264.0 [256.0–267.7] | 460.9 [442.8–472.2] | 74.6% | no | 0.000 | Calico |
| S3-M4 Idle agent CPU, per node (m) | 11.2 [8.8–47.2] | 13.0 [11.2–37.2] | 15.6% | yes | 0.066 | equivalent |
| S3-M4 Idle all CNI pods CPU, 2 workers (m) | 32.2 [27.0–103.5] | 29.0 [25.5–77.5] | -10.1% | yes | 0.031 | tendency: Cilium |
| S3-M4 Idle all CNI pods RAM, 2 workers (MiB) | 1013.8 [983.5–1040.0] | 1050.9 [1011.5–1074.7] | 3.7% | yes | 0.000 | tendency: Calico |
| S3-M4 Churn agent RAM, per node (MiB) | 263.4 [256.1–267.2] | 461.6 [445.0–469.4] | 75.3% | no | 0.000 | Calico |
| S3-M4 Churn agent CPU, per node (m) | 17.1 [15.9–20.4] | 13.3 [11.8–16.2] | -22.3% | yes | 0.000 | tendency: Cilium |
| S3-M4 Churn all CNI pods CPU, 2 workers (m) | 43.5 [40.6–50.2] | 29.9 [26.8–35.6] | -31.1% | no | 0.000 | Cilium |
| S3-M4 Churn all CNI pods RAM, 2 workers (MiB) | 1017.3 [983.8–1040.2] | 1052.8 [1016.0–1068.8] | 3.5% | yes | 0.000 | tendency: Calico |
| S3-M5 Batch tenant readiness (s) | 6.14 [5.73–7.47] | 5.46 [5.08–6.87] | -11.1% | yes | 0.108 | equivalent |

## Scale Point N=20 Tenants

| Metric | Calico median [min–max] | Cilium median [min–max] | Cilium vs Calico | Overlap | MW p | Reading |
|---|---|---|---|---|---|---|
| S3-M1 Propagation — deny (ms) | 6.5 [3.0–17.5] | 18.5 [13.5–21.5] | 184.6% | yes | 0.000 | tendency: Calico |
| S3-M1 Propagation — allow (ms) | 19.5 [12.0–22.0] | 20.8 [17.0–24.0] | 6.4% | yes | 0.014 | tendency: Calico |
| S3-M2 HTTP new-conn p50 (ms) | 0.47 [0.44–0.50] | 0.45 [0.43–0.52] | -6.0% | yes | 0.001 | tendency: Cilium |
| S3-M2 HTTP new-conn p99 (ms) | 0.69 [0.61–0.76] | 0.65 [0.60–0.70] | -5.4% | yes | 0.000 | tendency: Cilium |
| S3-M4 Idle agent RAM, per node (MiB) | 266.0 [257.8–271.5] | 470.4 [455.5–481.8] | 76.8% | no | 0.000 | Calico |
| S3-M4 Idle agent CPU, per node (m) | 10.9 [8.2–13.2] | 13.8 [12.0–53.8] | 26.4% | yes | 0.000 | tendency: Calico |
| S3-M4 Idle all CNI pods CPU, 2 workers (m) | 30.8 [27.0–36.0] | 30.5 [26.5–110.5] | -0.8% | yes | 0.924 | equivalent |
| S3-M4 Idle all CNI pods RAM, 2 workers (MiB) | 1031.8 [1004.5–1046.5] | 1070.0 [1038.5–1098.5] | 3.7% | yes | 0.000 | tendency: Calico |
| S3-M4 Churn agent RAM, per node (MiB) | 265.2 [258.5–268.3] | 468.6 [455.7–480.4] | 76.7% | no | 0.000 | Calico |
| S3-M4 Churn agent CPU, per node (m) | 18.5 [16.2–20.6] | 14.1 [12.1–16.8] | -23.7% | yes | 0.000 | tendency: Cilium |
| S3-M4 Churn all CNI pods CPU, 2 workers (m) | 46.6 [43.2–51.2] | 31.2 [27.3–36.8] | -33.1% | no | 0.000 | Cilium |
| S3-M4 Churn all CNI pods RAM, 2 workers (MiB) | 1024.8 [997.2–1037.5] | 1067.2 [1038.8–1094.0] | 4.1% | no | 0.000 | Calico |
| S3-M5 Batch tenant readiness (s) | 11.16 [10.19–11.79] | 8.99 [8.29–9.68] | -19.5% | no | 0.000 | Cilium |

## Scale Point N=50 Tenants

| Metric | Calico median [min–max] | Cilium median [min–max] | Cilium vs Calico | Overlap | MW p | Reading |
|---|---|---|---|---|---|---|
| S3-M1 Propagation — deny (ms) | 6.5 [2.5–10.5] | 20.5 [10.5–23.0] | 215.4% | yes | 0.000 | tendency: Calico |
| S3-M1 Propagation — allow (ms) | 20.2 [11.0–24.0] | 22.0 [18.0–24.5] | 8.6% | yes | 0.034 | tendency: Calico |
| S3-M2 HTTP new-conn p50 (ms) | 0.48 [0.45–0.49] | 0.45 [0.43–0.49] | -6.1% | yes | 0.000 | tendency: Cilium |
| S3-M2 HTTP new-conn p99 (ms) | 0.70 [0.64–0.75] | 0.69 [0.60–0.73] | -1.9% | yes | 0.009 | tendency: Cilium |
| S3-M4 Idle agent RAM, per node (MiB) | 270.3 [264.2–273.3] | 487.6 [474.0–493.8] | 80.4% | no | 0.000 | Calico |
| S3-M4 Idle agent CPU, per node (m) | 11.5 [9.5–39.8] | 16.9 [13.5–73.2] | 47.3% | yes | 0.000 | tendency: Calico |
| S3-M4 Idle all CNI pods CPU, 2 workers (m) | 31.8 [27.5–94.7] | 36.8 [30.0–149.5] | 15.7% | yes | 0.006 | tendency: Calico |
| S3-M4 Idle all CNI pods RAM, 2 workers (MiB) | 1042.2 [1020.0–1062.0] | 1108.0 [1077.0–1122.5] | 6.3% | no | 0.000 | Calico |
| S3-M4 Churn agent RAM, per node (MiB) | 270.0 [264.3–273.1] | 488.3 [476.8–493.6] | 80.9% | no | 0.000 | Calico |
| S3-M4 Churn agent CPU, per node (m) | 22.2 [20.4–24.3] | 17.1 [15.2–18.8] | -22.9% | no | 0.000 | Cilium |
| S3-M4 Churn all CNI pods CPU, 2 workers (m) | 53.7 [49.6–58.0] | 37.1 [33.5–41.0] | -30.9% | no | 0.000 | Cilium |
| S3-M4 Churn all CNI pods RAM, 2 workers (MiB) | 1038.7 [1014.2–1057.7] | 1108.7 [1081.4–1122.3] | 6.7% | no | 0.000 | Calico |
| S3-M5 Batch tenant readiness (s) | 26.31 [24.52–28.58] | 20.36 [19.23–35.15] | -22.6% | yes | 0.000 | tendency: Cilium |

## Checks and supporting values (not compared)

No verdict and no Mann-Whitney test: these values explain or validate the results.

| Group | Value | Calico median [min–max] | Cilium median [min–max] | Cilium vs Calico |
|---|---|---|---|---|
| N=5 | API server write RTT (ms, check) | 5.00 [5.00–6.00] | 5.00 [5.00–5.50] | 0.0% |
| N=5 | S3-M2 HTTP new-conn achieved QPS (check) | 200.0 [200.0–200.0] | 200.0 [200.0–200.0] | -0.0% |
| N=5 | S3-M2 HTTP new-conn error (%, check) | 0.00 [0.00–0.00] | 0.00 [0.00–0.00] | 0.0% |
| N=5 | Propagation from t0_before — deny (ms) | 14.2 [9.5–23.0] | 23.0 [16.5–25.5] | 61.4% |
| N=5 | Propagation from t0_before — allow (ms) | 24.2 [18.5–27.0] | 25.5 [22.5–27.5] | 5.2% |
| N=5 | S3-M4 Churn peak agent CPU, per node (m) | 21.0 [18.0–23.5] | 14.0 [11.5–15.5] | -33.3% |
| N=10 | API server write RTT (ms, check) | 5.00 [5.00–6.00] | 5.00 [4.50–6.00] | 0.0% |
| N=10 | S3-M2 HTTP new-conn achieved QPS (check) | 200.0 [200.0–200.0] | 200.0 [200.0–200.0] | 0.0% |
| N=10 | S3-M2 HTTP new-conn error (%, check) | 0.00 [0.00–0.00] | 0.00 [0.00–0.00] | 0.0% |
| N=10 | Propagation from t0_before — deny (ms) | 13.5 [9.0–23.5] | 23.8 [16.0–27.0] | 75.9% |
| N=10 | Propagation from t0_before — allow (ms) | 25.8 [18.5–27.5] | 25.0 [19.0–28.5] | -2.9% |
| N=10 | S3-M4 Churn peak agent CPU, per node (m) | 22.5 [19.5–24.5] | 15.0 [13.0–28.0] | -33.3% |
| N=20 | API server write RTT (ms, check) | 5.00 [5.00–6.00] | 5.00 [5.00–6.00] | 0.0% |
| N=20 | S3-M2 HTTP new-conn achieved QPS (check) | 200.0 [200.0–200.0] | 200.0 [200.0–200.0] | -0.0% |
| N=20 | S3-M2 HTTP new-conn error (%, check) | 0.00 [0.00–0.00] | 0.00 [0.00–0.00] | 0.0% |
| N=20 | Propagation from t0_before — deny (ms) | 12.2 [8.5–24.0] | 24.0 [19.5–27.0] | 95.9% |
| N=20 | Propagation from t0_before — allow (ms) | 25.0 [16.5–27.0] | 25.5 [23.0–29.0] | 2.0% |
| N=20 | S3-M4 Churn peak agent CPU, per node (m) | 23.5 [20.5–26.5] | 15.5 [12.5–28.0] | -34.0% |
| N=50 | API server write RTT (ms, check) | 5.00 [5.00–6.00] | 5.00 [5.00–6.00] | 0.0% |
| N=50 | S3-M2 HTTP new-conn achieved QPS (check) | 200.0 [200.0–200.0] | 200.0 [200.0–200.0] | 0.0% |
| N=50 | S3-M2 HTTP new-conn error (%, check) | 0.00 [0.00–0.00] | 0.00 [0.00–0.00] | 0.0% |
| N=50 | Propagation from t0_before — deny (ms) | 12.2 [8.0–16.5] | 25.8 [14.5–28.0] | 110.2% |
| N=50 | Propagation from t0_before — allow (ms) | 25.5 [16.5–29.0] | 26.8 [24.5–29.5] | 4.9% |
| N=50 | S3-M4 Churn peak agent CPU, per node (m) | 27.0 [24.0–31.5] | 20.5 [17.0–28.0] | -24.1% |
| N_min -> N_max | Agent RAM growth per node Δ(N_max − N_min) (MiB) | 6.50 [3.50–10.50] | 34.62 [23.25–38.75] | 432.7% |
| N_min -> N_max | Agent RAM growth per node per added tenant (MiB/tenant) | 0.144 [0.078–0.233] | 0.769 [0.517–0.861] | 432.7% |
| N_min -> N_max | Propagation deny change Δ(N_max − N_min) (ms) | -2.2 [-7.0–2.5] | 3.5 [-8.0–8.0] | 255.6% |
| N_min -> N_max | Propagation allow change Δ(N_max − N_min) (ms) | 1.0 [-6.5–8.5] | 1.2 [-4.5–5.5] | 25.0% |
| N_min -> N_max | M2 new-conn p99 change Δ(N_max − N_min) (ms) | 0.02 [-0.01–0.12] | 0.03 [-0.00–0.09] | 87.6% |
| N_min -> N_max | M5 readiness growth Δ(N_max − N_min) (s) | 21.89 [19.49–24.45] | 16.27 [13.70–31.38] | -25.7% |
