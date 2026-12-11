# S5 Inter-Tenant Bandwidth Fairness — Statistical & Consistency Checks

## 1. Condition `unlim` — Mann-Whitney & per-installation medians

| Metric | Calico median | Cilium median | Cilium vs Calico | Overlap | MW p | Calico per install | Cilium per install |
|---|---|---|---|---|---|---|---|
| Jain's Fairness Index (J) | 0.4366 | 0.4637 | 6.2% | yes | 0.265 | 0.4706 / 0.4210 / 0.4445 / 0.4206 | 0.4271 / 0.4602 / 0.5304 / 0.4823 |
| Mean TCP RTT, 4-tenant mean (ms) | 2.80 | 2.76 | -1.1% | yes | 0.529 | 2.86 / 2.77 / 2.78 / 2.75 | 2.81 / 2.62 / 2.75 / 2.89 |
| Total TCP retransmissions | 352 | 252 | -28.6% | yes | 0.850 | 202 / 475 / 412 / 369 | 793 / 249 / 139 / 240 |
| Sender W1 CPU per Gbit/s (cores) | 0.129 | 0.132 | 2.3% | yes | 0.019 | 0.128 / 0.132 / 0.129 / 0.127 | 0.129 / 0.133 / 0.132 / 0.132 |
| Receiver W2 CPU per Gbit/s (cores) | 0.191 | 0.194 | 1.2% | yes | 0.023 | 0.191 / 0.189 / 0.193 / 0.191 | 0.195 / 0.195 / 0.193 / 0.192 |
| Sender W1 softirq (%) | 23.66 | 24.30 | 2.7% | yes | 0.004 | 23.20 / 24.31 / 23.72 / 23.33 | 23.88 / 24.35 / 24.24 / 24.45 |
| Receiver W2 softirq (%) | 29.87 | 30.49 | 2.1% | yes | 0.000 | 29.90 / 29.61 / 29.97 / 29.87 | 30.84 / 30.91 / 30.39 / 30.36 |

## 1. Condition `egress` — Mann-Whitney & per-installation medians

| Metric | Calico median | Cilium median | Cilium vs Calico | Overlap | MW p | Calico per install | Cilium per install |
|---|---|---|---|---|---|---|---|
| Jain's Fairness Index (J) | 1.0000 | 1.0000 | 0.0% | yes | 1.000 | 1.0000 / 1.0000 / 1.0000 / 1.0000 | 1.0000 / 1.0000 / 1.0000 / 1.0000 |
| Mean abs. L2 rate error vs 1.50 Gbps (%) | 0.00 | 0.00 | 33.3% | yes | 0.386 | 0.00 / 0.00 / 0.00 / 0.00 | 0.00 / 0.00 / 0.00 / 0.00 |
| Mean TCP RTT, 4-tenant mean (ms) | 3.31 | 3.24 | -2.0% | yes | 0.213 | 3.39 / 3.30 / 3.29 / 3.32 | 3.25 / 3.29 / 3.24 / 3.22 |
| Total TCP retransmissions | 0 | 0 | 0.0% | yes | 0.459 | 0 / 0 / 457 / 0 | 0 / 0 / 0 / 46 |
| Sender W1 CPU per Gbit/s (cores) | 0.129 | 0.125 | -3.1% | yes | 0.000 | 0.133 / 0.131 / 0.126 / 0.129 | 0.124 / 0.126 / 0.125 / 0.127 |
| Receiver W2 CPU per Gbit/s (cores) | 0.146 | 0.147 | 0.7% | yes | 0.579 | 0.144 / 0.143 / 0.149 / 0.147 | 0.150 / 0.145 / 0.150 / 0.143 |
| Sender W1 softirq (%) | 14.60 | 14.29 | -2.1% | yes | 0.005 | 14.61 / 14.87 / 14.26 / 14.56 | 14.02 / 14.40 / 14.29 / 14.42 |
| Receiver W2 softirq (%) | 14.60 | 14.78 | 1.2% | yes | 0.165 | 14.40 / 14.15 / 14.89 / 14.82 | 15.05 / 14.76 / 15.33 / 14.59 |

## 1. Condition `ingress` — Mann-Whitney & per-installation medians

| Metric | Calico median | Cilium median | Cilium vs Calico | Overlap | MW p | Calico per install | Cilium per install |
|---|---|---|---|---|---|---|---|
| Jain's Fairness Index (J) | 1.0000 | 0.9264 | -7.4% | no | 0.000 | 1.0000 / 1.0000 / 1.0000 / 1.0000 | 0.9257 / 0.9201 / 0.9433 / 0.9231 |
| Mean abs. L2 rate error vs 1.50 Gbps (%) | 0.00 | 20.65 | 1251672.7% | no | 0.000 | 0.00 / 0.00 / 0.00 / 0.00 | 20.64 / 21.67 / 17.73 / 21.07 |
| Mean TCP RTT, 4-tenant mean (ms) | 34.61 | 0.91 | -97.4% | no | 0.000 | 36.53 / 33.99 / 34.58 / 36.27 | 0.89 / 1.01 / 0.90 / 0.90 |
| Total TCP retransmissions | 804 | 607772 | 75493.5% | no | 0.000 | 816 / 721 / 470 / 965 | 590878 / 605759 / 645671 / 609785 |
| Sender W1 CPU per Gbit/s (cores) | 0.125 | 0.161 | 28.1% | no | 0.000 | 0.124 / 0.130 / 0.126 / 0.124 | 0.160 / 0.160 / 0.161 / 0.161 |
| Receiver W2 CPU per Gbit/s (cores) | 0.208 | 0.237 | 14.1% | no | 0.000 | 0.208 / 0.207 / 0.211 / 0.209 | 0.237 / 0.231 / 0.239 / 0.239 |
| Sender W1 softirq (%) | 13.30 | 23.14 | 74.0% | no | 0.000 | 13.17 / 13.76 / 13.51 / 13.16 | 23.11 / 23.16 / 23.17 / 23.29 |
| Receiver W2 softirq (%) | 21.70 | 28.90 | 33.2% | no | 0.000 | 21.61 / 21.69 / 22.13 / 21.84 | 29.16 / 28.94 / 28.84 / 28.56 |

## 2. Per-tenant conformance to the 1.50 Gbit/s L2 limit (1.432 Gbit/s TCP goodput)

| Condition | CNI | Tenant | Streams | Median Gbps [min–max] | Median error % | Median RTT (ms) | Median retrans | Congestion |
|---|---|---|---|---|---|---|---|---|
| egress | calico | t01 | 8 | 1.432 [1.432–1.433] | -0.00% | 5.88 | 0 | cubic |
| egress | calico | t02 | 1 | 1.432 [1.432–1.432] | 0.00% | 2.29 | 0 | cubic |
| egress | calico | t03 | 1 | 1.432 [1.432–1.432] | 0.00% | 2.48 | 0 | cubic |
| egress | calico | t04 | 1 | 1.432 [1.432–1.432] | 0.00% | 2.45 | 0 | cubic |
| egress | cilium | t01 | 8 | 1.432 [1.432–1.432] | -0.00% | 5.81 | 0 | cubic |
| egress | cilium | t02 | 1 | 1.432 [1.432–1.432] | -0.00% | 2.39 | 0 | cubic |
| egress | cilium | t03 | 1 | 1.432 [1.432–1.432] | -0.00% | 2.42 | 0 | cubic |
| egress | cilium | t04 | 1 | 1.432 [1.432–1.432] | -0.00% | 2.43 | 0 | cubic |
| ingress | calico | t01 | 8 | 1.432 [1.432–1.432] | -0.00% | 98.82 | 316 | cubic |
| ingress | calico | t02 | 1 | 1.432 [1.432–1.432] | -0.00% | 13.85 | 100 | cubic |
| ingress | calico | t03 | 1 | 1.432 [1.432–1.432] | -0.00% | 14.25 | 137 | cubic |
| ingress | calico | t04 | 1 | 1.432 [1.432–1.432] | 0.00% | 13.51 | 113 | cubic |
| ingress | cilium | t01 | 8 | 2.572 [2.216–3.206] | 79.54% | 0.71 | 195376 | cubic |
| ingress | cilium | t02 | 1 | 1.447 [1.429–1.463] | 1.04% | 0.95 | 137957 | cubic |
| ingress | cilium | t03 | 1 | 1.449 [1.437–1.459] | 1.14% | 1.03 | 141759 | cubic |
| ingress | cilium | t04 | 1 | 1.446 [1.436–1.461] | 0.94% | 1.01 | 138396 | cubic |

