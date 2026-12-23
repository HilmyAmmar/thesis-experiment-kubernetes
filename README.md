# Evaluasi Performa Cilium dan Calico Berbasis eBPF pada Klaster Multi-Tenant Kubernetes

Kode, konfigurasi, data mentah, dan hasil olahan untuk membandingkan Calico eBPF dan Cilium eBPF pada klaster
Kubernetes *multi-tenant* berbasis `Namespace`. Kedua CNI memakai parameter pendukung yang sama: *data plane* eBPF
tanpa `kube-proxy`, enkapsulasi VXLAN, MTU pod 1450, rentang alamat pod, dan ukuran tabel *conntrack*.

## Lingkungan

| Komponen | Spesifikasi |
|---|---|
| Platform | Google Cloud Platform, Compute Engine, zona `asia-southeast2-a` |
| Klaster | `kubeadm`, 1 *control plane* `e2-standard-2` + 2 *worker* `n2-standard-4` (Intel Ice Lake, gVNIC) |
| *Runner* | 1 VM `e2-standard-2` di luar klaster |
| Jaringan dan disk | VPC kustom MTU 1.500 byte, subnet `10.0.1.0/24`, disk `pd-balanced` 30 GB |
| OS / *runtime* | Ubuntu 24.04, containerd 2.2.1, pembaruan otomatis dimatikan |
| Kubernetes / CNI | v1.35.8, Calico v3.32.2, Cilium 1.20.2 |
| Alat ukur | netperf, iperf3, fortio, Locust, metrics-server v0.9.0 |

Versi dipatok di [`00-config/versions.env`](00-config/versions.env) dan parameter klaster di
[`00-config/cluster.env`](00-config/cluster.env).

## Struktur folder

| Folder | Isi |
|---|---|
| `00-config/` | versi, parameter klaster, dan fungsi bersama |
| `01-host/` | pemasangan alat dan pemeriksaan *host* |
| `02-cluster/` | persiapan VM GCP dan pergantian CNI dengan instalasi baru |
| `03-cni/` | konfigurasi Calico dan Cilium, skrip instalasi, gerbang verifikasi `verify/status.sh` |
| `04-tenancy/` | templat *tenant* (`Namespace`, `ResourceQuota`, tiga `NetworkPolicy`) |
| `05-workload/` | pemantauan sumber daya, *image* alat ukur, Online Boutique, *probe* propagasi |
| `06-scenarios/` | skrip uji isolasi dan setiap skenario |
| `analysis/` | analisis, uji statistik, dan grafik |
| `results/raw/` | data mentah per CNI per putaran |
| `results/processed/` | tabel, ringkasan, statistik, dan grafik |

## Skenario

Setiap skenario berjalan 20 putaran per CNI dalam urutan ABBA ganda (8 blok, 5 putaran per blok). Setiap blok diawali
instalasi CNI baru, gerbang `03-cni/verify/status.sh`, dan uji isolasi `s0-isolasi`.

| Skenario | Yang diukur | Folder skrip dan data |
|---|---|---|
| S1 Kinerja Jaringan *Single-Tenant* | *throughput*, latensi, *loss*, *jitter*, retransmisi, CPU *host*, sumber daya CNI pada jalur J0 sampai J3 | `s1-jaringan-single-tenant`, data `-gcp` |
| S2 Kinerja Online Boutique | latensi, *error rate*, sumber daya CNI, *Jain's fairness index* pada 3 *tenant* | `s2-online-boutique`, data `-v2` |
| S3 Skalabilitas `NetworkPolicy` | waktu propagasi *policy*, latensi koneksi baru, sumber daya CNI, waktu penyiapan pada 5 sampai 50 *tenant* | `s3-skalabilitas-networkpolicy`, data `-gcp` |
| S4 Interferensi Antar-*Tenant* | latensi korban dan CPU/`softirq` *worker* pada beban L0 sampai Lmax, penempatan Local dan Cross | `s4-interferensi`, data `-gcp` |
| S5 *Bandwidth Fairness* Antar-*Tenant* | *Jain's fairness index*, ketepatan batas laju, RTT, retransmisi, CPU per Gbit/s | `s5-bandwidth-fairness`, data `-gcp` |

Skrip ada di `06-scenarios/<folder>/full-test.sh`, data di `results/raw/<folder><akhiran>/`. Nama teknis lama masih
tercatat pada `meta.txt`, nama berkas grafik, dan beberapa manifest: `e2e` = S1, `online-boutique` = S2, `s1` = S3,
`s2` = S4, `s3` = S5. Contohnya, `skenario : s1-gcp` dan `s1-overview-id.png` di folder S3 adalah milik S3. Opsi `--s3`
pada skrip CNI mengaktifkan pembatasan bandwidth untuk S5. Kalibrasi beban tersimpan di `kalibrasi.env` pada data S1 dan
S4, serta di `results/raw/s2-online-boutique-kalibrasi/`.

## Menjalankan pengujian

### Prasyarat

- Empat VM Ubuntu 24.04 dalam satu subnet. Node klaster harus bernama `skripsi-control-plane`, `skripsi-worker`, dan
  `skripsi-worker2` (awalan `GCP_NODE_PREFIX`), sedangkan nama *runner* bebas.
- VPC kustom ber-MTU 1.500 byte. VPC default GCP ber-MTU 1.460 byte, terlalu kecil untuk MTU pod 1450 ditambah header
  VXLAN 50 byte.
- Firewall mengizinkan trafik internal subnet dan rentang pod `10.244.0.0/16`.
- *User* di *runner* dapat SSH ke ketiga node memakai nama VM, menjalankan `sudo` tanpa *password*, dan termasuk grup
  `docker`.

```bash
ZONE=asia-southeast2-a; REGION=asia-southeast2
gcloud compute networks create skripsi-net --subnet-mode=custom --mtu=1500
gcloud compute networks subnets create skripsi-subnet --network=skripsi-net --region=$REGION --range=10.0.1.0/24
gcloud compute firewall-rules create skripsi-internal --network=skripsi-net --allow=tcp,udp,icmp \
  --source-ranges=10.0.1.0/24,10.244.0.0/16
gcloud compute firewall-rules create skripsi-ssh --network=skripsi-net --allow=tcp:22

IMG="--image-family=ubuntu-2404-lts-amd64 --image-project=ubuntu-os-cloud"
NIC="--network-interface=subnet=skripsi-subnet,nic-type=GVNIC"
DISK="--boot-disk-size=30GB --boot-disk-type=pd-balanced"
gcloud compute instances create skripsi-control-plane --zone=$ZONE --machine-type=e2-standard-2 $IMG $NIC $DISK \
  --can-ip-forward --metadata-from-file=startup-script=02-cluster/cloud/gcp/node-prep.sh
gcloud compute instances create skripsi-worker skripsi-worker2 --zone=$ZONE --machine-type=n2-standard-4 \
  --min-cpu-platform="Intel Ice Lake" $IMG $NIC $DISK --can-ip-forward \
  --metadata-from-file=startup-script=02-cluster/cloud/gcp/node-prep.sh
gcloud compute instances create skripsi-runner --zone=$ZONE --machine-type=e2-standard-2 $IMG $NIC $DISK \
  --metadata-from-file=startup-script=02-cluster/cloud/gcp/runner-prep.sh

# matikan pembaruan otomatis agar kernel tidak berubah di tengah pengujian
for n in skripsi-control-plane skripsi-worker skripsi-worker2; do
  gcloud compute ssh $n --zone=$ZONE \
    --command="sudo systemctl disable --now unattended-upgrades apt-daily.timer apt-daily-upgrade.timer"
done
```

### Langkah

Jalankan dari akar repositori di *runner*, sebaiknya di dalam `tmux`.

1. Siapkan Python (dipakai analisis dan skrip S2) lalu bangun *image* alat ukur.

   ```bash
   python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
   05-workload/nettools/build.sh
   ```

2. Inisialisasi klaster sekali tanpa CNI.

   ```bash
   02-cluster/gcp/switch-cni.sh none --ya
   ```

3. Pindahkan data penelitian ini, karena putaran yang sudah memiliki berkas `DONE` dilewati. `kalibrasi.env` disalin
   kembali agar beban sama dengan penelitian ini.

   ```bash
   for d in s1-jaringan-single-tenant-gcp s2-online-boutique-v2 s2-online-boutique-kalibrasi \
            s3-skalabilitas-networkpolicy-gcp s4-interferensi-gcp s5-bandwidth-fairness-gcp; do
     mv results/raw/$d results/raw/$d-asli
   done
   mkdir -p results/raw/s1-jaringan-single-tenant-gcp results/raw/s4-interferensi-gcp
   cp results/raw/s1-jaringan-single-tenant-gcp-asli/kalibrasi.env results/raw/s1-jaringan-single-tenant-gcp/
   cp results/raw/s4-interferensi-gcp-asli/kalibrasi.env results/raw/s4-interferensi-gcp/
   ```

4. Opsional: kalibrasi ulang. S1 dan S4 menulis `kalibrasi.env` baru. Kalibrasi S2 hanya merekam pemakaian pada 10
   sampai 400 *user* dan membutuhkan CNI terpasang, sedangkan beban S2 tetap diatur di
   `06-scenarios/s2-online-boutique/config.env`.

   ```bash
   06-scenarios/s1-jaringan-single-tenant/full-test.sh --kalibrasi --ya
   06-scenarios/s4-interferensi/full-test.sh --kalibrasi --ya
   03-cni/install.sh calico && 06-scenarios/s2-online-boutique/kalibrasi.sh calico "10 25 50 100 200 400"
   02-cluster/gcp/switch-cni.sh cilium --ya && 06-scenarios/s2-online-boutique/kalibrasi.sh cilium "10 25 50 100 200 400"
   ```

5. Jalankan setiap skenario (8 blok ABBA, 20 putaran per CNI).

   ```bash
   06-scenarios/s1-jaringan-single-tenant/full-test.sh --ya
   06-scenarios/s2-online-boutique/full-test.sh --sesi abba20 --ya
   06-scenarios/s3-skalabilitas-networkpolicy/full-test.sh --ya
   06-scenarios/s4-interferensi/full-test.sh --ya
   06-scenarios/s5-bandwidth-fairness/full-test.sh --ya
   ```

   Tanpa `--ya` skrip hanya menampilkan rencana blok, dan `--uji` menjalankan *dry run* singkat ke folder data
   terpisah. Skrip yang terputus dapat dijalankan ulang dengan perintah yang sama. Setelah selesai, klaster dibangun
   ulang tanpa CNI.

## Mereproduksi analisis

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt

python analysis/s1-jaringan-single-tenant/summarize.py
python analysis/s1-jaringan-single-tenant/host_check.py
python analysis/s1-jaringan-single-tenant/per_instalasi.py
python analysis/s2-online-boutique/analyze.py --data s2-online-boutique-v2
python analysis/s2-online-boutique/stats.py --data s2-online-boutique-v2
python analysis/s2-online-boutique/analyze.py --data s2-online-boutique-kalibrasi --kalibrasi
python analysis/s3-skalabilitas-networkpolicy/analyze_gcp.py
python analysis/s3-skalabilitas-networkpolicy/stats_gcp.py
python analysis/s4-interferensi/analyze.py --data s4-interferensi-gcp
python analysis/s4-interferensi/stats.py --data s4-interferensi-gcp
python analysis/s5-bandwidth-fairness/analyze.py --data s5-bandwidth-fairness-gcp
python analysis/s5-bandwidth-fairness/stats.py --data s5-bandwidth-fairness-gcp
python analysis/common/sensitivitas_fdr.py
```

Tabel ringkasan dan hasil uji statistik ditulis ke `results/processed/<data>/`. Di Windows, jalankan dengan `PYTHONUTF8=1`.

## Aturan pembacaan hasil

Setiap metrik diringkas dengan median dan rentang min-maks dari 20 putaran per CNI.

- **Berbeda**: rentang kedua CNI tidak beririsan.
- **Kecenderungan**: rentang beririsan, tetapi uji Mann-Whitney U dua sisi memberi p < 0,05.
- **Tidak terbukti berbeda**: rentang beririsan dan p ≥ 0,05 (tidak cukup bukti untuk menolak H0).

Konsistensi arah diperiksa pada median setiap instalasi (#1 sampai #4), dan ketahanan kategori kecenderungan terhadap perbandingan berganda diperiksa melalui uji sensitivitas prosedur Benjamini-Hochberg (FDR q* = 0,05).

Berkas keluaran masih memakai label lama. Pada S1, kolom `putusan` hanya mencerminkan rentang: `calico` atau `cilium` berarti berbeda, sedangkan `setara` berarti rentang beririsan, yang dipisah menjadi kecenderungan atau tidak terbukti berbeda berdasarkan kolom `mw_p`. Pada S3 sampai S5, kolom `verdict` memakai `Calico` atau `Cilium` untuk berbeda, `tendency: <CNI>` untuk kecenderungan, dan `equivalent` untuk tidak terbukti berbeda.
