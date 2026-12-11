# S2 Online Boutique Performance · Statistical checks

| Metric | Calico median | Cilium median | Cilium vs Calico | Ranges overlap | Mann-Whitney p | Calico per installation | Cilium per installation |
|---|---|---|---|---|---|---|---|
| Latency p50 (ms) | 8.00 | 8.00 | 0.0% | yes | 1.000 | 8.00 / 8.00 / 8.00 / 8.00 | 8.00 / 8.00 / 8.00 / 8.00 |
| Latency p99 (ms) | 55.50 | 63.50 | 14.4% | yes | 0.041 | 55.00 / 52.00 / 57.00 / 60.00 | 57.00 / 58.00 / 72.00 / 65.00 |
| Error rate (%) | 0.02 | 0.02 | 12.5% | yes | 0.557 | 0.03 / 0.02 / 0.02 / 0.01 | 0.03 / 0.02 / 0.03 / 0.02 |
| Agent CPU, per node (m) | 12.51 | 16.47 | 31.6% | no | 0.000 | 12.32 / 12.74 / 12.34 / 12.42 | 16.32 / 16.47 / 16.55 / 16.63 |
| Agent RAM, per node (MiB) | 259.04 | 451.36 | 74.2% | no | 0.000 | 259.79 / 258.82 / 258.63 / 258.89 | 450.18 / 451.21 / 449.00 / 452.08 |
| All CNI pods CPU, 2 workers (m) | 34.55 | 36.50 | 5.6% | no | 0.000 | 34.05 / 34.90 / 34.10 / 34.63 | 36.68 / 36.37 / 36.42 / 36.63 |
| All CNI pods RAM, 2 workers (MiB) | 986.82 | 1028.71 | 4.2% | no | 0.000 | 992.16 / 986.42 / 984.53 / 986.26 | 1026.63 / 1028.42 / 1024.00 / 1030.16 |
| Host CPU per 1,000 req/s (cores) | 15.53 | 15.84 | 2.0% | yes | 0.002 | 15.49 / 15.70 / 15.62 / 15.47 | 15.82 / 15.80 / 16.00 / 15.71 |
| Jain's index, request rate | 1.00 | 1.00 | 0.0% | yes | 0.579 | 1.00 / 1.00 / 1.00 / 1.00 | 1.00 / 1.00 / 1.00 / 1.00 |
| Jain's index, bandwidth | 1.00 | 1.00 | -0.0% | yes | 0.808 | 1.00 / 1.00 / 1.00 / 1.00 | 1.00 / 1.00 / 1.00 / 1.00 |

Load check and supporting data (not compared, no verdict or p-value):

| Value | Calico median [min–max] | Cilium median [min–max] | Cilium vs Calico | Calico per installation | Cilium per installation |
|---|---|---|---|---|---|
| Request rate, all tenants (req/s, load check) | 65.95 [65.44–66.75] | 65.97 [65.38–66.44] | 0.0% | 65.78 / 65.86 / 66.09 / 66.00 | 66.06 / 66.00 / 65.57 / 65.92 |
| App pods CPU (m) | 743.80 [723.60–838.10] | 752.05 [730.15–838.15] | 1.1% | 741.20 / 749.60 / 744.45 / 741.75 | 745.70 / 754.95 / 752.95 / 751.15 |
| Host CPU worker (cores) | 0.57 [0.56–0.64] | 0.58 [0.57–0.64] | 0.5% | 0.57 / 0.58 / 0.57 / 0.56 | 0.58 / 0.58 / 0.57 / 0.58 |
| Host CPU worker2 (cores) | 0.46 [0.44–0.49] | 0.47 [0.45–0.50] | 2.2% | 0.45 / 0.45 / 0.45 / 0.46 | 0.47 / 0.46 / 0.48 / 0.46 |
| Pod traffic, all tenants (Mbit/s) | 11.40 [11.29–11.57] | 11.38 [11.32–11.54] | -0.2% | 11.37 / 11.36 / 11.40 / 11.43 | 11.43 / 11.39 / 11.35 / 11.35 |
