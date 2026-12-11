# S5 Inter-Tenant Bandwidth Fairness — Summary Tables

## Condition 1: Unlimited (TCP CUBIC without bandwidth annotations)

| Metric | Calico median [min–max] | Cilium median [min–max] | Cilium vs Calico | Overlap | MW p | Reading |
|---|---|---|---|---|---|---|
| Jain's Fairness Index (J) | 0.4367 [0.3930–0.6580] | 0.4637 [0.3059–0.5986] | 6.2% | yes | 0.265 | equivalent |
| Mean TCP RTT, 4-tenant mean (ms) | 2.80 [2.58–3.27] | 2.76 [2.54–4.09] | -1.1% | yes | 0.529 | equivalent |
| Total TCP retransmissions | 352.00 [0.00–1931.00] | 251.50 [0.00–2074.00] | -28.6% | yes | 0.850 | equivalent |
| Sender W1 CPU per Gbit/s (cores) | 0.129 [0.126–0.137] | 0.132 [0.128–0.134] | 2.2% | yes | 0.018 | tendency: Calico |
| Receiver W2 CPU per Gbit/s (cores) | 0.191 [0.177–0.196] | 0.194 [0.186–0.197] | 1.2% | yes | 0.021 | tendency: Calico |
| Sender W1 softirq (%) | 23.66 [23.00–25.04] | 24.30 [23.47–24.87] | 2.7% | yes | 0.004 | tendency: Calico |
| Receiver W2 softirq (%) | 29.87 [27.45–30.50] | 30.49 [29.40–31.07] | 2.1% | yes | 0.000 | tendency: Calico |

## Condition 2: Egress Limit (kubernetes.io/egress-bandwidth: 1500M on W1 clients)

| Metric | Calico median [min–max] | Cilium median [min–max] | Cilium vs Calico | Overlap | MW p | Reading |
|---|---|---|---|---|---|---|
| Jain's Fairness Index (J) | 1.0000 [1.0000–1.0000] | 1.0000 [1.0000–1.0000] | -0.0% | yes | 0.231 | equivalent |
| Mean abs. L2 rate error vs 1.50 Gbps (%) | 0.00 [0.00–0.01] | 0.00 [0.00–0.01] | 31.6% | yes | 0.398 | equivalent |
| Mean TCP RTT, 4-tenant mean (ms) | 3.31 [3.05–3.49] | 3.24 [3.17–3.44] | -2.0% | yes | 0.211 | equivalent |
| Total TCP retransmissions | 0.00 [0.00–1598.00] | 0.00 [0.00–494.00] | 0.0% | yes | 0.459 | equivalent |
| Sender W1 CPU per Gbit/s (cores) | 0.129 [0.124–0.134] | 0.125 [0.121–0.131] | -3.1% | yes | 0.000 | tendency: Cilium |
| Receiver W2 CPU per Gbit/s (cores) | 0.146 [0.138–0.157] | 0.147 [0.135–0.153] | 0.7% | yes | 0.602 | equivalent |
| Sender W1 softirq (%) | 14.60 [14.01–15.30] | 14.29 [13.66–14.79] | -2.1% | yes | 0.005 | tendency: Cilium |
| Receiver W2 softirq (%) | 14.60 [13.85–15.95] | 14.78 [13.50–15.55] | 1.2% | yes | 0.165 | equivalent |

## Condition 3: Ingress Limit (kubernetes.io/ingress-bandwidth: 1500M on W2 servers)

| Metric | Calico median [min–max] | Cilium median [min–max] | Cilium vs Calico | Overlap | MW p | Reading |
|---|---|---|---|---|---|---|
| Jain's Fairness Index (J) | 1.0000 [1.0000–1.0000] | 0.9264 [0.8597–0.9606] | -7.4% | no | 0.000 | Calico |
| Mean abs. L2 rate error vs 1.50 Gbps (%) | 0.00 [0.00–0.00] | 20.65 [14.51–31.69] | 1255747.2% | no | 0.000 | Calico |
| Mean TCP RTT, 4-tenant mean (ms) | 34.61 [22.18–38.65] | 0.91 [0.70–1.14] | -97.4% | no | 0.000 | Cilium |
| Total TCP retransmissions | 804.00 [165.00–3316.00] | 607772.00 [494975.00–692880.00] | 75493.5% | no | 0.000 | Calico |
| Sender W1 CPU per Gbit/s (cores) | 0.125 [0.115–0.132] | 0.161 [0.153–0.170] | 28.0% | no | 0.000 | Calico |
| Receiver W2 CPU per Gbit/s (cores) | 0.208 [0.199–0.218] | 0.237 [0.225–0.245] | 14.1% | no | 0.000 | Calico |
| Sender W1 softirq (%) | 13.30 [12.53–14.39] | 23.14 [22.52–24.32] | 74.0% | no | 0.000 | Calico |
| Receiver W2 softirq (%) | 21.70 [20.89–22.54] | 28.90 [28.43–30.09] | 33.2% | no | 0.000 | Calico |

## Supporting values (not compared, no verdict or p-value)

| Condition | Value | Calico median [min–max] | Cilium median [min–max] |
|---|---|---|---|
| unlim | Total throughput, 4 tenants (Gbit/s) | 9.11 [9.09–9.14] | 9.12 [9.09–9.13] |
| unlim | Aggressive tenant-01 (-P 8) (Gbit/s) | 6.71 [4.74–7.17] | 6.51 [5.47–8.22] |
| unlim | Normal tenants 02..04 (-P 1) mean (Gbit/s) | 0.80 [0.65–1.46] | 0.87 [0.30–1.22] |
| unlim | Tenant-01 share of total (%) | 73.59 [51.98–78.68] | 71.49 [59.99–90.22] |
| unlim | Mean TCP RTT, tenant-01 (ms) | 2.76 [2.60–2.91] | 2.81 [2.65–3.24] |
| unlim | Tenant-01 TCP retransmissions | 234.50 [0.00–1043.00] | 232.00 [0.00–2074.00] |
| unlim | Sender W1 busy CPU (cores) | 1.18 [1.15–1.25] | 1.20 [1.17–1.22] |
| unlim | Receiver W2 busy CPU (cores) | 1.75 [1.61–1.78] | 1.77 [1.69–1.79] |
| unlim | Interface packet drops | 0.00 [0.00–0.00] | 0.00 [0.00–0.00] |
| egress | Total throughput, 4 tenants (Gbit/s) | 5.73 [5.73–5.73] | 5.73 [5.73–5.73] |
| egress | Aggressive tenant-01 (-P 8) (Gbit/s) | 1.43 [1.43–1.43] | 1.43 [1.43–1.43] |
| egress | Normal tenants 02..04 (-P 1) mean (Gbit/s) | 1.43 [1.43–1.43] | 1.43 [1.43–1.43] |
| egress | Tenant-01 share of total (%) | 25.00 [25.00–25.00] | 25.00 [25.00–25.00] |
| egress | Mean TCP RTT, tenant-01 (ms) | 5.88 [5.79–6.38] | 5.81 [5.79–6.16] |
| egress | Tenant-01 TCP retransmissions | 0.00 [0.00–552.00] | 0.00 [0.00–46.00] |
| egress | Sender W1 busy CPU (cores) | 0.74 [0.71–0.77] | 0.72 [0.69–0.75] |
| egress | Receiver W2 busy CPU (cores) | 0.84 [0.79–0.90] | 0.84 [0.78–0.87] |
| egress | Interface packet drops | 0.00 [0.00–0.00] | 0.00 [0.00–0.00] |
| ingress | Total throughput, 4 tenants (Gbit/s) | 5.73 [5.73–5.73] | 6.91 [6.56–7.55] |
| ingress | Aggressive tenant-01 (-P 8) (Gbit/s) | 1.43 [1.43–1.43] | 2.57 [2.22–3.21] |
| ingress | Normal tenants 02..04 (-P 1) mean (Gbit/s) | 1.43 [1.43–1.43] | 1.45 [1.44–1.46] |
| ingress | Tenant-01 share of total (%) | 25.00 [25.00–25.00] | 37.20 [33.77–42.49] |
| ingress | Mean TCP RTT, tenant-01 (ms) | 98.82 [46.17–115.35] | 0.71 [0.52–0.84] |
| ingress | Tenant-01 TCP retransmissions | 316.00 [73.00–1277.00] | 195376.50 [181617.00–204442.00] |
| ingress | Sender W1 busy CPU (cores) | 0.72 [0.66–0.76] | 1.11 [1.08–1.17] |
| ingress | Receiver W2 busy CPU (cores) | 1.19 [1.14–1.25] | 1.63 [1.60–1.71] |
| ingress | Interface packet drops | 0.00 [0.00–0.00] | 0.00 [0.00–7.00] |

