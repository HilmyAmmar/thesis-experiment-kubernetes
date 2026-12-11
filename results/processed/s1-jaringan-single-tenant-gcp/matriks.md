# S1 Kinerja Jaringan Single-Tenant · Matriks ringkasan

Sumber data: results/raw/s1-jaringan-single-tenant-gcp (http,idle,tcp,udp).

Putaran: Calico [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20], Cilium [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20]. Isi sel: CNI yang lebih baik per jalur (rentang min–maks tidak tumpang tindih), "=" kalau setara. J0 adalah kontrol. Sel sumber daya berlaku per blok TCP, UDP, atau HTTP.

| Metrik | TCP | UDP | HTTP |
|---|---|---|---|
| M1 connection setup | J0 = · J1 Calico · J2 = · J3 = | — tanpa koneksi | J0 = · J1 = · J2 = · J3 = |
| M3 throughput | J0 = · J1 Calico · J2 = · J3 = | J0 = · J1 Calico · J2 = · J3 = | J0 = · J1 = · J2 = · J3 = |
| M3 throughput (pesan kecil) | J0 = · J1 Calico · J2 = · J3 = | J0 = · J1 Calico · J2 = · J3 = | — satu ukuran request |
| M4 latency p50 | J0 = · J1 = · J2 = · J3 = | J0 = · J1 = · J2 = · J3 = | J0 = · J1 = · J2 = · J3 = |
| M4 latency p99 | J0 = · J1 = · J2 = · J3 = | J0 = · J1 = · J2 = · J3 = | J0 = · J1 = · J2 = · J3 = |
| M5a loss/error | — andal (lihat M6) | J0 = · J1 = · J2 = · J3 = | J0 = · J1 = · J2 = · J3 = |
| M6 retransmission | J0 = · J1 = · J2 = · J3 = | — tidak ada retransmisi | J0 = · J1 = · J2 = · J3 = |
| M7 jitter | — lihat M4 | J0 = · J1 = · J2 = · J3 = | — lihat M4 |
| M8 CPU host per unit | J0 = · J1 Calico · J2 = · J3 = | J0 = · J1 Calico · J2 = · J3 = | J0 = · J1 = · J2 = · J3 = |
| M9 CPU agent | = | = | = |
| M9 RAM agent | Calico | Calico | Calico |
