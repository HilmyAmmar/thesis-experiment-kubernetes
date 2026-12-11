# S4 Inter-Tenant Interference — Summary Tables

## Local (same worker: W1 → W1)

| Level | Metric | Calico median [min–max] | Cilium median [min–max] | Cilium vs Calico | Overlap | MW p | Reading |
|---|---|---|---|---|---|---|---|
| L0 | Victim p50 (ms) | 0.13 [0.12–0.13] | 0.13 [0.13–0.13] | 3.4% | yes | 0.000 | tendency: Calico |
| L0 | Victim p99 (ms) | 0.20 [0.20–0.20] | 0.20 [0.20–0.20] | -0.1% | yes | 0.011 | tendency: Cilium |
| L0 | Worker 1 busy CPU (cores) | 0.17 [0.16–0.19] | 0.17 [0.16–0.18] | 0.8% | yes | 0.989 | equivalent |
| L0 | Worker 2 busy CPU (cores) | 0.03 [0.03–0.05] | 0.03 [0.03–0.04] | -1.5% | yes | 0.525 | equivalent |
| L0 | Worker 1 softirq (%) | 0.84 [0.77–0.92] | 0.99 [0.87–1.11] | 18.7% | yes | 0.000 | tendency: Calico |
| L0 | Worker 2 softirq (%) | 0.16 [0.13–0.22] | 0.18 [0.15–0.22] | 15.9% | yes | 0.000 | tendency: Calico |
| L1 | Victim p50 (ms) | 0.16 [0.16–0.16] | 0.16 [0.16–0.17] | 3.8% | no | 0.000 | Calico |
| L1 | Victim p99 (ms) | 0.51 [0.49–0.53] | 0.52 [0.50–0.55] | 2.6% | yes | 0.000 | tendency: Calico |
| L1 | Worker 1 busy CPU (cores) | 1.78 [1.76–1.79] | 1.85 [1.81–1.87] | 3.7% | no | 0.000 | Calico |
| L1 | Worker 2 busy CPU (cores) | 0.03 [0.03–0.04] | 0.03 [0.03–0.03] | -0.5% | yes | 0.365 | equivalent |
| L1 | Worker 1 softirq (%) | 15.53 [15.29–15.87] | 17.48 [17.02–17.96] | 12.5% | no | 0.000 | Calico |
| L1 | Worker 2 softirq (%) | 0.15 [0.12–0.19] | 0.17 [0.16–0.22] | 13.5% | yes | 0.000 | tendency: Calico |
| L2 | Victim p50 (ms) | 0.23 [0.22–0.24] | 0.24 [0.24–0.25] | 5.5% | yes | 0.000 | tendency: Calico |
| L2 | Victim p99 (ms) | 1.06 [0.91–1.26] | 1.04 [0.92–1.38] | -1.5% | yes | 0.547 | equivalent |
| L2 | Worker 1 busy CPU (cores) | 3.17 [3.12–3.22] | 3.24 [3.17–3.30] | 2.1% | yes | 0.000 | tendency: Calico |
| L2 | Worker 2 busy CPU (cores) | 0.03 [0.03–0.04] | 0.03 [0.03–0.04] | -0.0% | yes | 0.818 | equivalent |
| L2 | Worker 1 softirq (%) | 25.96 [25.61–26.42] | 28.80 [27.90–29.85] | 10.9% | no | 0.000 | Calico |
| L2 | Worker 2 softirq (%) | 0.15 [0.12–0.19] | 0.18 [0.15–0.22] | 16.8% | yes | 0.000 | tendency: Calico |
| L3 | Victim p50 (ms) | 0.33 [0.32–0.34] | 0.38 [0.37–0.40] | 15.1% | no | 0.000 | Calico |
| L3 | Victim p99 (ms) | 1.32 [1.27–1.36] | 1.34 [1.29–1.38] | 0.8% | yes | 0.231 | equivalent |
| L3 | Worker 1 busy CPU (cores) | 3.72 [3.68–3.74] | 3.79 [3.77–3.83] | 2.1% | no | 0.000 | Calico |
| L3 | Worker 2 busy CPU (cores) | 0.03 [0.03–0.04] | 0.03 [0.03–0.04] | -0.5% | yes | 0.818 | equivalent |
| L3 | Worker 1 softirq (%) | 27.53 [26.91–27.86] | 30.63 [30.21–32.50] | 11.3% | no | 0.000 | Calico |
| L3 | Worker 2 softirq (%) | 0.15 [0.12–0.19] | 0.19 [0.15–0.24] | 21.7% | yes | 0.000 | tendency: Calico |
| Lmax | Victim p50 (ms) | 0.23 [0.22–0.24] | 0.24 [0.23–0.24] | 2.8% | yes | 0.000 | tendency: Calico |
| Lmax | Victim p99 (ms) | 0.68 [0.60–0.75] | 0.68 [0.59–0.77] | 0.9% | yes | 0.398 | equivalent |
| Lmax | Worker 1 busy CPU (cores) | 3.99 [3.97–3.99] | 3.99 [3.98–3.99] | -0.0% | yes | 0.607 | equivalent |
| Lmax | Worker 2 busy CPU (cores) | 0.03 [0.03–0.04] | 0.03 [0.03–0.04] | -3.0% | yes | 0.640 | equivalent |
| Lmax | Worker 1 softirq (%) | 25.39 [24.61–26.02] | 29.49 [28.80–29.68] | 16.1% | no | 0.000 | Calico |
| Lmax | Worker 2 softirq (%) | 0.16 [0.12–0.17] | 0.18 [0.16–0.22] | 13.7% | yes | 0.000 | tendency: Calico |

## Cross-node (VXLAN: W1 → W2)

| Level | Metric | Calico median [min–max] | Cilium median [min–max] | Cilium vs Calico | Overlap | MW p | Reading |
|---|---|---|---|---|---|---|---|
| L0 | Victim p50 (ms) | 0.17 [0.16–0.19] | 0.17 [0.16–0.18] | 2.0% | yes | 0.904 | equivalent |
| L0 | Victim p99 (ms) | 0.30 [0.30–0.33] | 0.30 [0.30–0.30] | 0.0% | yes | 0.495 | equivalent |
| L0 | Worker 1 busy CPU (cores) | 0.13 [0.12–0.15] | 0.12 [0.11–0.14] | -4.8% | yes | 0.005 | tendency: Cilium |
| L0 | Worker 2 busy CPU (cores) | 0.11 [0.10–0.13] | 0.12 [0.11–0.13] | 4.1% | yes | 0.060 | equivalent |
| L0 | Worker 1 softirq (%) | 1.10 [1.00–1.17] | 1.19 [1.11–1.39] | 8.4% | yes | 0.000 | tendency: Calico |
| L0 | Worker 2 softirq (%) | 0.91 [0.83–1.05] | 1.00 [0.91–1.09] | 10.9% | yes | 0.004 | tendency: Calico |
| L1 | Victim p50 (ms) | 0.17 [0.17–0.19] | 0.18 [0.17–0.19] | 2.0% | yes | 0.134 | equivalent |
| L1 | Victim p99 (ms) | 0.32 [0.30–0.38] | 0.34 [0.30–0.40] | 5.8% | yes | 0.659 | equivalent |
| L1 | Worker 1 busy CPU (cores) | 0.43 [0.41–0.45] | 0.44 [0.40–0.46] | 2.1% | yes | 0.007 | tendency: Calico |
| L1 | Worker 2 busy CPU (cores) | 0.46 [0.42–0.49] | 0.47 [0.44–0.49] | 1.7% | yes | 0.265 | equivalent |
| L1 | Worker 1 softirq (%) | 7.38 [6.73–7.67] | 7.72 [7.23–8.37] | 4.6% | yes | 0.000 | tendency: Calico |
| L1 | Worker 2 softirq (%) | 7.28 [6.47–7.78] | 7.35 [6.76–8.14] | 0.9% | yes | 0.383 | equivalent |
| L2 | Victim p50 (ms) | 0.19 [0.18–0.21] | 0.20 [0.18–0.21] | 1.3% | yes | 0.221 | equivalent |
| L2 | Victim p99 (ms) | 0.38 [0.36–0.39] | 0.38 [0.37–0.39] | -0.2% | yes | 0.698 | equivalent |
| L2 | Worker 1 busy CPU (cores) | 0.70 [0.66–0.71] | 0.71 [0.67–0.79] | 0.9% | yes | 0.043 | tendency: Calico |
| L2 | Worker 2 busy CPU (cores) | 0.77 [0.69–0.79] | 0.76 [0.71–0.86] | -1.1% | yes | 0.602 | equivalent |
| L2 | Worker 1 softirq (%) | 13.01 [12.53–13.54] | 13.43 [12.75–15.16] | 3.2% | yes | 0.001 | tendency: Calico |
| L2 | Worker 2 softirq (%) | 12.59 [11.07–13.33] | 12.50 [11.63–14.51] | -0.7% | yes | 0.968 | equivalent |
| L3 | Victim p50 (ms) | 0.23 [0.22–0.24] | 0.23 [0.22–0.23] | -0.6% | yes | 0.461 | equivalent |
| L3 | Victim p99 (ms) | 0.46 [0.43–0.58] | 0.44 [0.41–0.55] | -2.5% | yes | 0.108 | equivalent |
| L3 | Worker 1 busy CPU (cores) | 1.04 [1.01–1.06] | 1.04 [0.96–1.08] | 0.6% | yes | 0.091 | equivalent |
| L3 | Worker 2 busy CPU (cores) | 1.04 [0.91–1.08] | 1.03 [0.95–1.06] | -0.6% | yes | 0.383 | equivalent |
| L3 | Worker 1 softirq (%) | 20.10 [19.32–20.82] | 20.73 [18.01–21.87] | 3.1% | yes | 0.000 | tendency: Calico |
| L3 | Worker 2 softirq (%) | 17.27 [14.73–17.94] | 17.29 [15.82–17.82] | 0.1% | yes | 0.883 | equivalent |
| Lmax | Victim p50 (ms) | 0.37 [0.26–0.44] | 0.37 [0.31–0.45] | -0.6% | yes | 0.799 | equivalent |
| Lmax | Victim p99 (ms) | 0.78 [0.69–1.19] | 0.78 [0.70–2.88] | -0.1% | yes | 0.758 | equivalent |
| Lmax | Worker 1 busy CPU (cores) | 1.29 [1.16–1.34] | 1.31 [1.26–1.35] | 0.9% | yes | 0.056 | equivalent |
| Lmax | Worker 2 busy CPU (cores) | 1.66 [1.53–1.81] | 1.71 [1.51–1.82] | 3.3% | yes | 0.327 | equivalent |
| Lmax | Worker 1 softirq (%) | 25.46 [22.81–26.34] | 26.16 [25.43–26.97] | 2.7% | yes | 0.000 | tendency: Calico |
| Lmax | Worker 2 softirq (%) | 28.45 [25.71–30.12] | 28.81 [25.22–31.50] | 1.3% | yes | 0.369 | equivalent |

## Validity checks (not compared, no verdict or p-value)

| Placement | Level | Check | Calico median [min–max] | Cilium median [min–max] |
|---|---|---|---|---|
| local | L0 | Victim achieved QPS | 999.98 [999.96–999.99] | 999.97 [999.96–999.99] |
| local | L0 | Victim HTTP error (%) | 0.00 [0.00–0.00] | 0.00 [0.00–0.00] |
| local | L0 | Victim TCP retrans (%) | 0.00 [0.00–0.00] | 0.00 [0.00–0.00] |
| local | L0 | Interface packet drops | 0.00 [0.00–0.00] | 0.00 [0.00–0.00] |
| local | L1 | Neighbour throughput delivered (Gbit/s) | 22.30 [22.29–22.30] | 22.29 [22.29–22.30] |
| local | L1 | Victim achieved QPS | 999.97 [999.95–999.99] | 999.97 [999.96–999.99] |
| local | L1 | Victim HTTP error (%) | 0.00 [0.00–0.00] | 0.00 [0.00–0.00] |
| local | L1 | Victim TCP retrans (%) | 0.00 [0.00–0.00] | 0.00 [0.00–0.00] |
| local | L1 | Interface packet drops | 0.00 [0.00–0.00] | 0.00 [0.00–0.00] |
| local | L2 | Neighbour throughput delivered (Gbit/s) | 44.29 [44.13–44.41] | 44.34 [44.10–44.43] |
| local | L2 | Victim achieved QPS | 999.97 [999.90–999.99] | 999.95 [999.89–999.98] |
| local | L2 | Victim HTTP error (%) | 0.00 [0.00–0.00] | 0.00 [0.00–0.00] |
| local | L2 | Victim TCP retrans (%) | 0.00 [0.00–0.00] | 0.00 [0.00–0.00] |
| local | L2 | Interface packet drops | 0.00 [0.00–0.00] | 0.00 [0.00–0.00] |
| local | L3 | Neighbour throughput delivered (Gbit/s) | 63.90 [63.34–64.44] | 63.92 [63.33–64.56] |
| local | L3 | Victim achieved QPS | 999.96 [999.94–999.98] | 999.96 [999.92–999.98] |
| local | L3 | Victim HTTP error (%) | 0.00 [0.00–0.00] | 0.00 [0.00–0.00] |
| local | L3 | Victim TCP retrans (%) | 0.00 [0.00–0.00] | 0.00 [0.00–0.00] |
| local | L3 | Interface packet drops | 0.00 [0.00–0.00] | 0.00 [0.00–0.00] |
| local | Lmax | Neighbour throughput delivered (Gbit/s) | 89.66 [87.26–91.03] | 83.00 [81.60–84.34] |
| local | Lmax | Victim achieved QPS | 999.97 [999.95–999.99] | 999.97 [999.91–999.99] |
| local | Lmax | Victim HTTP error (%) | 0.00 [0.00–0.00] | 0.00 [0.00–0.00] |
| local | Lmax | Victim TCP retrans (%) | 0.00 [0.00–0.00] | 0.00 [0.00–0.00] |
| local | Lmax | Interface packet drops | 0.00 [0.00–0.00] | 0.00 [0.00–0.00] |
| cross | L0 | Victim achieved QPS | 999.97 [999.96–999.99] | 999.98 [999.96–999.99] |
| cross | L0 | Victim HTTP error (%) | 0.00 [0.00–0.00] | 0.00 [0.00–0.00] |
| cross | L0 | Victim TCP retrans (%) | 0.00 [0.00–0.00] | 0.00 [0.00–0.00] |
| cross | L0 | Interface packet drops | 0.00 [0.00–0.00] | 0.00 [0.00–0.00] |
| cross | L1 | Neighbour throughput delivered (Gbit/s) | 2.28 [2.28–2.28] | 2.28 [2.28–2.28] |
| cross | L1 | Victim achieved QPS | 999.97 [999.96–999.99] | 999.97 [999.96–999.99] |
| cross | L1 | Victim HTTP error (%) | 0.00 [0.00–0.00] | 0.00 [0.00–0.00] |
| cross | L1 | Victim TCP retrans (%) | 0.00 [0.00–0.00] | 0.00 [0.00–0.00] |
| cross | L1 | Interface packet drops | 0.00 [0.00–0.00] | 0.00 [0.00–0.00] |
| cross | L2 | Neighbour throughput delivered (Gbit/s) | 4.56 [4.56–4.56] | 4.56 [4.56–4.56] |
| cross | L2 | Victim achieved QPS | 999.97 [999.95–999.98] | 999.97 [999.96–999.99] |
| cross | L2 | Victim HTTP error (%) | 0.00 [0.00–0.00] | 0.00 [0.00–0.00] |
| cross | L2 | Victim TCP retrans (%) | 0.00 [0.00–0.00] | 0.00 [0.00–0.00] |
| cross | L2 | Interface packet drops | 0.00 [0.00–0.00] | 0.00 [0.00–0.00] |
| cross | L3 | Neighbour throughput delivered (Gbit/s) | 6.83 [6.82–6.84] | 6.83 [6.82–6.84] |
| cross | L3 | Victim achieved QPS | 999.97 [999.95–999.99] | 999.97 [999.95–999.99] |
| cross | L3 | Victim HTTP error (%) | 0.00 [0.00–0.00] | 0.00 [0.00–0.00] |
| cross | L3 | Victim TCP retrans (%) | 0.00 [0.00–0.00] | 0.00 [0.00–0.00] |
| cross | L3 | Interface packet drops | 0.00 [0.00–0.00] | 0.00 [0.00–0.00] |
| cross | Lmax | Neighbour throughput delivered (Gbit/s) | 9.14 [9.11–9.14] | 9.14 [9.12–9.14] |
| cross | Lmax | Victim achieved QPS | 999.97 [999.94–999.99] | 999.96 [999.92–999.98] |
| cross | Lmax | Victim HTTP error (%) | 0.00 [0.00–0.00] | 0.00 [0.00–0.00] |
| cross | Lmax | Victim TCP retrans (%) | 0.00 [0.00–0.01] | 0.00 [0.00–0.01] |
| cross | Lmax | Interface packet drops | 0.00 [0.00–0.00] | 0.00 [0.00–0.00] |

