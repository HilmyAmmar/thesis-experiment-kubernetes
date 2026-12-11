import argparse
import csv
import json
import pathlib
import re
import statistics as st
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]


def pct(hist, n, q):
    if n == 0:
        return float("nan")
    target = int(n * q)
    done = 0
    for rt in sorted(hist, reverse=True):
        done += hist[rt]
        if n - done <= target:
            return rt
    return 0


def tenant_stats(d):
    entries = json.loads((d / "stats.json").read_text() or "[]")
    hist, n, fails = {}, 0, 0
    for e in entries:
        n += e["num_requests"]
        fails += e["num_failures"]
        for k, v in e["response_times"].items():
            hist[float(k)] = hist.get(float(k), 0) + v
    agg = next((r for r in csv.DictReader((d / "ob_stats.csv").open()) if r["Name"] == "Aggregated"), None)
    rps = float(agg["Requests/s"]) if agg else float("nan")
    return {"hist": hist, "requests": n, "failures": fails, "rps": rps}


def window(meta):
    m = dict(re.findall(r"^(mulai ukur|akhir ukur) *: (\d+)$", meta, re.M))
    return int(m.get("mulai ukur", 0)), int(m.get("akhir ukur", 10**15))


def rows(path):
    return list(csv.DictReader(path.open())) if path.exists() else []


def resources(d, cni, t0, t1):
    agent = re.compile(r"^calico-node-|^cilium-[a-z0-9]{5}$")
    agent_cpu, agent_mem, by_t_all_cpu, by_t_all_mem = [], [], {}, {}
    for r in rows(d / "agents.csv"):
        t = int(r["waktu_ms"])
        if not (t0 <= t <= t1) or "control-plane" in r["node"]:
            continue
        cpu, mem = float(r["cpu_m"]), float(r["mem_mi"])
        by_t_all_cpu[t] = by_t_all_cpu.get(t, 0) + cpu
        by_t_all_mem[t] = by_t_all_mem.get(t, 0) + mem
        if agent.search(r["pod"]):
            agent_cpu.append(cpu)
            agent_mem.append(mem)
    app = {}
    for r in rows(d / "pods.csv"):
        t = int(r["waktu_ms"])
        if t0 <= t <= t1 and not r["pod"].startswith("lg-"):
            app[t] = app.get(t, 0) + float(r["cpu_m"])
    mean = lambda x: st.mean(x.values() if isinstance(x, dict) else x) if x else float("nan")
    out = {"agent_cpu_m": mean(agent_cpu), "agent_mem_mi": mean(agent_mem),
           "cni_all_cpu_m": mean(by_t_all_cpu), "cni_all_mem_mi": mean(by_t_all_mem), "app_cpu_m": mean(app)}
    for f in sorted(d.glob("cpu-*.csv")):
        rs = [r for r in rows(f) if t0 <= int(r["waktu_ms"]) <= t1]
        if len(rs) < 2:
            continue
        tot = lambda r: sum(int(r[k]) for k in ("user", "nice", "system", "idle", "iowait", "irq", "softirq", "steal"))
        idle = lambda r: int(r["idle"]) + int(r["iowait"])
        dt, di = tot(rs[-1]) - tot(rs[0]), idle(rs[-1]) - idle(rs[0])
        node = f.stem[4:].replace("skripsi-", "")
        out[f"host_{node}_cores"] = (dt - di) / dt * int(rs[0]["ncpu"]) if dt else float("nan")
    return out


def delta_rate(rs, key):
    dt = (int(rs[-1]["waktu_ms"]) - int(rs[0]["waktu_ms"])) / 1000
    return (int(rs[-1][key]) - int(rs[0][key])) / dt if dt > 0 else float("nan")


def network(d, t0, t1):
    out, tenant = {}, {}
    uid_ns = {r["uid"]: r["namespace"] for r in rows(d / "pod-uid.csv")}
    for f in sorted(d.glob("podnet-*.csv")):
        by_uid = {}
        for r in rows(f):
            if t0 <= int(r["waktu_ms"]) <= t1 and uid_ns.get(r["pod_uid"], "").startswith("ob-"):
                by_uid.setdefault(r["pod_uid"], []).append(r)
        for uid, rs in by_uid.items():
            if len(rs) < 2:
                continue
            mbps = delta_rate(rs, "tx_bytes") * 8 / 1e6
            out["pod_mbps"] = out.get("pod_mbps", 0.0) + mbps
            tenant[uid_ns[uid]] = tenant.get(uid_ns[uid], 0.0) + mbps
    return out, tenant


def jain(xs):
    xs = [x for x in xs if x == x]
    if not xs or sum(x * x for x in xs) == 0:
        return float("nan")
    return sum(xs) ** 2 / (len(xs) * sum(x * x for x in xs))


def round_result(d):
    meta = (d / "meta.txt").read_text()
    cni = re.search(r"^cni *: (\S+)", meta, re.M).group(1)
    label = re.search(r"^label *: (\S+)", meta, re.M).group(1)
    users = int(re.search(r"(\d+) user per tenant", meta).group(1))
    t0, t1 = window(meta)
    tenants, pooled, n, fails, rps = [], {}, 0, 0, 0.0
    for td in sorted(d.glob("t[0-9][0-9]")):
        s = tenant_stats(td)
        tenants.append({"cni": cni, "label": label, "tenant": td.name, "users": users,
                        "requests": s["requests"], "rps": s["rps"], "failures": s["failures"],
                        "error_pct": 100 * s["failures"] / s["requests"] if s["requests"] else float("nan"),
                        "p50_ms": pct(s["hist"], s["requests"], .50), "p99_ms": pct(s["hist"], s["requests"], .99)})
        for k, v in s["hist"].items():
            pooled[k] = pooled.get(k, 0) + v
        n, fails, rps = n + s["requests"], fails + s["failures"], rps + s["rps"]
    rr = {"cni": cni, "label": label, "users": users, "tenants": len(tenants), "run": d.name,
          "requests": n, "rps_total": rps, "error_pct": 100 * fails / n if n else float("nan"),
          "p50_ms": pct(pooled, n, .50), "p99_ms": pct(pooled, n, .99),
          "restart": "peringatan" in meta}
    rr.update(resources(d, cni, t0, t1))
    host = [v for k, v in rr.items() if k.startswith("host_")]
    rr["host_cores_per_1k_rps"] = sum(host) / rps * 1000 if host and rps else float("nan")
    dur = re.search(r"ukur (\d+) s", meta)
    net, ten_net = network(d, t0, min(t1, t0 + int(dur.group(1)) * 1000) if dur else t1)
    rr.update(net)
    if ten_net:
        for t in tenants:
            t["net_mbps"] = ten_net.get("ob-" + t["tenant"][1:], float("nan"))
    rr["jain_rps"] = jain([t["rps"] for t in tenants])
    if ten_net:
        rr["jain_net"] = jain([t["net_mbps"] for t in tenants])
    return rr, tenants


def fmt(x, digits=3):
    return f"{x:.{digits}f}" if isinstance(x, float) else str(x)


def write_csv(path, data):
    if not data:
        return
    keys = list(dict.fromkeys(k for r in data for k in r))
    with path.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=keys, restval="")
        w.writeheader()
        w.writerows({k: fmt(v, 6 if "jain" in k else 3) for k, v in r.items()} for r in data)


METRICS = [("p50_ms", "Latency p50 (ms)", "metrik"), ("p99_ms", "Latency p99 (ms)", "metrik"),
           ("error_pct", "Error rate (%)", "metrik"),
           ("agent_cpu_m", "CNI agent CPU, per node (millicores)", "metrik"),
           ("agent_mem_mi", "CNI agent RAM, per node (MiB)", "metrik"),
           ("cni_all_cpu_m", "All CNI pods CPU, 2 workers (millicores)", "metrik"),
           ("cni_all_mem_mi", "All CNI pods RAM, 2 workers (MiB)", "metrik"),
           ("host_cores_per_1k_rps", "Host CPU, 2 workers, per 1,000 req/s (cores)", "metrik"),
           ("jain_rps", "Jain's index, request rate per tenant", "metrik"),
           ("jain_net", "Jain's index, bandwidth per tenant", "metrik"),
           ("rps_total", "Request rate, all tenants (req/s, load check)", "syarat"),
           ("app_cpu_m", "Application pods CPU (millicores)", "pendukung"),
           ("host_worker_cores", "Host CPU busy, worker (cores)", "pendukung"),
           ("host_worker2_cores", "Host CPU busy, worker2 (cores)", "pendukung"),
           ("pod_mbps", "Pod traffic, all tenants (Mbit/s)", "pendukung")]
COLORS = {"calico": "#2a6fdb", "cilium": "#e8743b"}
PANEL_GROUPS = [
    ("1-application", "Application (all tenants pooled)", ["p50_ms", "p99_ms", "error_pct"]),
    ("2-cni-resources", "CNI resources", ["agent_cpu_m", "agent_mem_mi", "cni_all_cpu_m", "cni_all_mem_mi"]),
    ("3-host-and-fairness", "Host CPU, fairness between tenants and load check",
     ["host_cores_per_1k_rps", "jain_rps", "jain_net", "rps_total"]),
]


def draw_panel(ax, rr, cnis, key, title, fontsize=10):
    for i, c in enumerate(cnis):
        v = [r[key] for r in rr if r["cni"] == c and key in r]
        if not v:
            continue
        med = st.median(v)
        ax.bar(i, med, color=COLORS[c], width=0.6, label=c)
        ax.errorbar(i, med, yerr=[[med - min(v)], [max(v) - med]], color="black", capsize=6)
        ax.scatter([i] * len(v), v, color="black", s=10, zorder=3)
        label = f"{med:.3f}" if med < 1 else f"{med:.2f}" if med < 10 else f"{med:.1f}"
        ax.annotate(label, (i + 0.31, med), textcoords="offset points", xytext=(2, 0), ha="left", va="center",
                    fontsize=fontsize - 2)
    ax.set_xticks(range(len(cnis)), cnis)
    ax.set_xlim(-0.5, len(cnis) - 0.5 + 0.3)
    ax.set_title(title, fontsize=fontsize)
    ax.set_ylim(bottom=0)


def charts_rounds(rr, out):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    cnis = [c for c in ("calico", "cilium") if any(r["cni"] == c for r in rr)]
    metrics = [(k, t) for k, t, role in METRICS if role != "pendukung" and any(k in r for r in rr)]
    nrow = -(-len(metrics) // 4)
    fig, axes = plt.subplots(nrow, 4, figsize=(16, 3.5 * nrow))
    for ax, (key, title) in zip(axes.flat, metrics):
        draw_panel(ax, rr, cnis, key, title)
    for ax in list(axes.flat)[len(metrics):]:
        ax.axis("off")
    fig.suptitle("S2 Online Boutique Performance · bar = median over rounds, whisker = min-max, dots = rounds", fontsize=11)
    fig.tight_layout()
    fig.savefig(out / "online-boutique.png", dpi=130)
    plt.close(fig)
    panel = out / "panel"
    panel.mkdir(exist_ok=True)
    for f in panel.glob("*.png"):
        f.unlink()
    titles = {k: t for k, t, _ in METRICS}
    for name, heading, keys in PANEL_GROUPS:
        keys = [k for k in keys if any(k in r for r in rr)]
        if not keys:
            continue
        fig, axes = plt.subplots(2, 2, figsize=(10, 8))
        for ax, key in zip(axes.flat, keys):
            draw_panel(ax, rr, cnis, key, titles[key], fontsize=11)
        for ax in list(axes.flat)[len(keys):]:
            ax.axis("off")
        n = max(sum(r["cni"] == c for r in rr) for c in cnis)
        fig.suptitle(f"S2 Online Boutique · {heading}\nbar = median of {n} rounds, whisker = min-max, dots = rounds", fontsize=11)
        fig.tight_layout()
        fig.savefig(panel / f"{name}.png", dpi=140)
        plt.close(fig)


def charts_calibration(rr, out):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    keys = [("rps_total", "Request rate (req/s)"), ("p50_ms", "p50 (ms)"), ("p99_ms", "p99 (ms)"),
            ("error_pct", "Error rate (%)"), ("app_cpu_m", "App pods CPU (m)"), ("host_worker_cores", "Host CPU worker (cores)")]
    fig, axes = plt.subplots(2, 3, figsize=(14, 7.5))
    for ax, (key, title) in zip(axes.flat, keys):
        for c in ("calico", "cilium"):
            pts = sorted((r["users"], r.get(key, float("nan"))) for r in rr if r["cni"] == c)
            if pts:
                ax.plot(*zip(*pts), marker="o", color=COLORS[c], label=c)
        ax.set_title(title, fontsize=10)
        ax.set_xlabel("Locust users per tenant")
        ax.set_ylim(bottom=0)
        ax.legend(fontsize=8)
    fig.suptitle("S2 Online Boutique · Load calibration", fontsize=12)
    fig.tight_layout()
    fig.savefig(out / "kalibrasi.png", dpi=130)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ringkas")
    ap.add_argument("--cek", help="validate a round: every tenant has stats.json with requests (exit 1 if not)")
    ap.add_argument("--data", default="s2-online-boutique-v2")
    ap.add_argument("--out")
    ap.add_argument("--kalibrasi", action="store_true")
    a = ap.parse_args()
    if a.cek:
        bad = []
        tds = sorted(pathlib.Path(a.cek).glob("t[0-9][0-9]"))
        for td in tds:
            try:
                if tenant_stats(td)["requests"] <= 0:
                    bad.append(f"{td.name}: 0 request")
            except Exception as e:
                bad.append(f"{td.name}: {type(e).__name__}")
        if not tds or bad:
            print("tidak valid:", ", ".join(bad) or "tidak ada folder tenant")
            sys.exit(1)
        return
    if a.ringkas:
        rr, ten = round_result(pathlib.Path(a.ringkas))
        for t in ten:
            print(f'  {t["tenant"]}: {t["requests"]} req, {t["rps"]:.1f} req/s, error {t["error_pct"]:.2f}%, '
                  f'p50 {t["p50_ms"]:.0f} ms, p99 {t["p99_ms"]:.0f} ms')
        print(f'  semua: {rr["rps_total"]:.1f} req/s, p50 {rr["p50_ms"]:.0f} p99 {rr["p99_ms"]:.0f} ms, error {rr["error_pct"]:.2f}% | '
              f'agent CPU {rr["agent_cpu_m"]:.0f}m RAM {rr["agent_mem_mi"]:.0f}Mi | app CPU {rr["app_cpu_m"]:.0f}m | '
              + " ".join(f'{k[5:-6]} {v:.2f} core' for k, v in rr.items() if k.startswith("host_") and k.endswith("_cores")))
        if "pod_mbps" in rr:
            print(f'  jaringan: pod {rr["pod_mbps"]:.2f} Mbit/s (' + ", ".join(f'{t["tenant"]} {t.get("net_mbps", float("nan")):.2f}' for t in ten)
                  + f') | Jain laju {rr["jain_rps"]:.3f}, bandwidth {rr.get("jain_net", float("nan")):.3f}')
        return
    raw = ROOT / "results/raw" / a.data
    out = pathlib.Path(a.out) if a.out else ROOT / "results/processed" / a.data
    out.mkdir(parents=True, exist_ok=True)
    rr, ten = [], []
    for d in sorted(raw.glob("*/*/DONE")):
        r, t = round_result(d.parent)
        rr.append(r)
        ten.extend(t)
    if not rr:
        sys.exit(f"tidak ada putaran selesai di {raw}")
    write_csv(out / "putaran.csv", rr)
    write_csv(out / "tenant.csv", ten)
    summ = []
    for c in ("calico", "cilium"):
        rs = [r for r in rr if r["cni"] == c]
        if not rs:
            continue
        row = {"cni": c, "putaran": len(rs)}
        for key, _, _ in METRICS:
            v = [r[key] for r in rs if key in r]
            if v:
                row[f"{key}_median"], row[f"{key}_min"], row[f"{key}_max"] = st.median(v), min(v), max(v)
        summ.append(row)
    write_csv(out / "ringkasan.csv", summ)
    (charts_calibration if a.kalibrasi else charts_rounds)(rr, out)
    for r in summ:
        print(r["cni"], {k: fmt(v) for k, v in r.items() if k.endswith("_median")})
    print(f"hasil: {out}")


if __name__ == "__main__":
    main()
