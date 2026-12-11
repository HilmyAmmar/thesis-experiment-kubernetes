import argparse
import csv
import json
import math
import pathlib
import re
import statistics as st
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "analysis/common"))
from uji_statistik import mann_whitney

CNIS = ("calico", "cilium")
NAME = {"calico": "Calico eBPF", "cilium": "Cilium eBPF"}
COLOR = {"calico": "#2a78d6", "cilium": "#eb6834"}
TEXT, MUTED, GRID, SURFACE = "#0b0b0b", "#52514e", "#e4e3df", "#fcfcfb"
OLD_NEW = {"deny": ("ok", "fail"), "allow": ("fail", "ok")}

SUMMARY_METRICS = [
    ("prop_deny_med_ms", "S3-M1 Propagation — deny (ms)", "lower", 1),
    ("prop_allow_med_ms", "S3-M1 Propagation — allow (ms)", "lower", 1),
    ("m2_p50_ms", "S3-M2 HTTP new-conn p50 (ms)", "lower", 2),
    ("m2_p99_ms", "S3-M2 HTTP new-conn p99 (ms)", "lower", 2),
    ("idle_agent_ram_mi", "S3-M4 Idle agent RAM, per node (MiB)", "lower", 1),
    ("idle_agent_cpu_m", "S3-M4 Idle agent CPU, per node (m)", "lower", 1),
    ("idle_all_cpu_m", "S3-M4 Idle all CNI pods CPU, 2 workers (m)", "lower", 1),
    ("idle_all_ram_mi", "S3-M4 Idle all CNI pods RAM, 2 workers (MiB)", "lower", 1),
    ("churn_agent_ram_mi", "S3-M4 Churn agent RAM, per node (MiB)", "lower", 1),
    ("churn_agent_cpu_m", "S3-M4 Churn agent CPU, per node (m)", "lower", 1),
    ("churn_all_cpu_m", "S3-M4 Churn all CNI pods CPU, 2 workers (m)", "lower", 1),
    ("churn_all_ram_mi", "S3-M4 Churn all CNI pods RAM, 2 workers (MiB)", "lower", 1),
    ("m5_ready_s", "S3-M5 Batch tenant readiness (s)", "lower", 2),
]

SUPPORT_METRICS = [
    ("api_rtt_med_ms", "API server write RTT (ms, check)", 2),
    ("m2_qps", "S3-M2 HTTP new-conn achieved QPS (check)", 1),
    ("m2_err_pct", "S3-M2 HTTP new-conn error (%, check)", 2),
    ("prop_deny_before_med_ms", "Propagation from t0_before — deny (ms)", 1),
    ("prop_allow_before_med_ms", "Propagation from t0_before — allow (ms)", 1),
    ("churn_agent_cpu_max_m", "S3-M4 Churn peak agent CPU, per node (m)", 1),
]

SLOPE_METRICS = [
    ("delta_ram_mi", "Agent RAM growth per node Δ(N_max − N_min) (MiB)", 2),
    ("ram_per_tenant_mi", "Agent RAM growth per node per added tenant (MiB/tenant)", 3),
    ("delta_prop_deny_ms", "Propagation deny change Δ(N_max − N_min) (ms)", 1),
    ("delta_prop_allow_ms", "Propagation allow change Δ(N_max − N_min) (ms)", 1),
    ("delta_m2_p99_ms", "M2 new-conn p99 change Δ(N_max − N_min) (ms)", 2),
    ("delta_m5_ready_s", "M5 readiness growth Δ(N_max − N_min) (s)", 2),
]


def read_rows(path):
    return list(csv.DictReader(path.open())) if path.exists() else []


def round_no(label):
    s = label.lstrip("p")
    return int(s) if s.isdigit() else 0


def install_no(label):
    n = round_no(label)
    return (n - 1) // 5 + 1 if n >= 1 else 1


def parse_fortio(path):
    j = json.loads(path.read_text())
    dh = j.get("DurationHistogram", {})
    cnt = int(dh.get("Count", 0))
    ok200 = int((j.get("RetCodes") or {}).get("200", 0))
    err_pct = 100.0 * (cnt - ok200) / cnt if cnt > 0 else float("nan")
    pmap = {float(p["Percentile"]): float(p["Value"]) * 1000.0 for p in (dh.get("Percentiles") or [])}
    return {
        "qps": float(j.get("ActualQPS", float("nan"))),
        "count": cnt,
        "err_pct": err_pct,
        "p50_ms": pmap.get(50.0, float("nan")),
        "p99_ms": pmap.get(99.0, float("nan")),
    }


def parse_propagation_n(ndir, cni, label, inst, run_name, n_tenants, sweep_order):
    trial_rows = []
    for tr in read_rows(ndir / "trials.csv"):
        t0b, t0a = int(tr["t0_before_ms"]), int(tr["t0_after_ms"])
        arah = tr["arah"]
        old_st, new_st = OLD_NEW[arah]
        prows = read_rows(ndir / f"probe-{tr['trial']}-{arah}.csv")
        starts = [int(r["start_ms"]) for r in prows]
        results = [r["result"] for r in prows]
        spacings = [starts[i + 1] - starts[i] for i in range(len(starts) - 1)]
        step_med = st.median(spacings) if spacings else float("nan")

        before = [r for s, r in zip(starts, results) if s < t0b]
        old_ratio = (sum(r == old_st for r in before) / len(before)) if before else 0.0
        base_ok = len(before) >= 5 and old_ratio >= 0.9

        t1 = None
        tail_len = 0
        for i in range(len(results)):
            if all(r == new_st for r in results[i:]):
                t1 = starts[i]
                tail_len = len(results) - i
                break

        reasons = []
        if tr["http"] not in ("200", "201"):
            reasons.append(f"http={tr['http']}")
        if not base_ok:
            reasons.append(f"baseline({len(before)},{old_ratio:.2f})")
        if t1 is None:
            reasons.append("no_transition")
        elif tail_len < 3:
            reasons.append(f"short_tail({tail_len})")
        elif t1 < t0b:
            reasons.append("transition_before_t0")

        valid = len(reasons) == 0
        prop_after = float(t1 - t0a) if (t1 is not None and valid) else float("nan")
        prop_before = float(t1 - t0b) if (t1 is not None and valid) else float("nan")

        trial_rows.append({
            "cni": cni,
            "label": label,
            "install": inst,
            "run": run_name,
            "n_tenants": n_tenants,
            "sweep_order": sweep_order,
            "trial": tr["trial"],
            "arah": arah,
            "http": tr["http"],
            "t0_before_ms": t0b,
            "t0_after_ms": t0a,
            "api_rtt_ms": t0a - t0b,
            "t1_ms": t1 if t1 is not None else "",
            "propagasi_ms": prop_after,
            "propagasi_before_ms": prop_before,
            "n_before": len(before),
            "old_ratio": old_ratio,
            "tail_len": tail_len,
            "probe_step_ms": step_med,
            "valid": 1 if valid else 0,
            "invalid_reason": ";".join(reasons),
        })

    write_csv(ndir / "propagasi.csv", trial_rows, list(trial_rows[0].keys()) if trial_rows else [])
    return trial_rows


def agent_window(agent_rows, s_ms, e_ms):
    agent_re = re.compile(r"^calico-node-|^cilium-[a-z0-9]{5}$")
    by_t = {}
    for r in agent_rows:
        node = r.get("node", "")
        if "control-plane" in node:
            continue
        t = int(r["waktu_ms"])
        ent = by_t.setdefault(t, {"nodes": set(), "ag_cpu": 0.0, "ag_ram": 0.0, "all_cpu": 0.0, "all_ram": 0.0})
        cpu, mem = float(r["cpu_m"]), float(r["mem_mi"])
        ent["all_cpu"] += cpu
        ent["all_ram"] += mem
        if agent_re.search(r["pod"]):
            ent["nodes"].add(node)
            ent["ag_cpu"] += cpu
            ent["ag_ram"] += mem
    for ent in by_t.values():
        if ent["nodes"]:
            ent["ag_cpu"] /= len(ent["nodes"])
            ent["ag_ram"] /= len(ent["nodes"])

    complete_ts = sorted(t for t, v in by_t.items() if len(v["nodes"]) >= 2)
    sel = [t for t in complete_ts if s_ms <= t <= e_ms]
    if not sel:
        sel = [t for t in complete_ts if (s_ms - 6000) <= t <= (e_ms + 6000)]
    if not sel and complete_ts:
        mid = 0.5 * (s_ms + e_ms)
        nearest = min(complete_ts, key=lambda t: abs(t - mid))
        if abs(nearest - mid) <= 20000:
            sel = [nearest]
    if not sel:
        return {"ram_mi": float("nan"), "cpu_m": float("nan"), "cpu_max_m": float("nan"),
                "all_cpu_m": float("nan"), "all_ram_mi": float("nan"), "samples": 0}
    return {
        "ram_mi": st.mean(by_t[t]["ag_ram"] for t in sel),
        "cpu_m": st.mean(by_t[t]["ag_cpu"] for t in sel),
        "cpu_max_m": max(by_t[t]["ag_cpu"] for t in sel),
        "all_cpu_m": st.mean(by_t[t]["all_cpu"] for t in sel),
        "all_ram_mi": st.mean(by_t[t]["all_ram"] for t in sel),
        "samples": len(sel),
    }


def parse_round(d):
    meta = (d / "meta.txt").read_text()
    cni = re.search(r"^cni *: (\S+)", meta, re.M).group(1)
    label = re.search(r"^label *: (\S+)", meta, re.M).group(1)
    inst = install_no(label)

    agent_rows = read_rows(d / "agents.csv")

    scale_rows, all_trials = [], []
    for r in read_rows(d / "skala.csv"):
        n_ten = int(r["n_tenants"])
        sweep = r["sweep_order"]
        ndir = d / f"n{n_ten:02d}"

        trows = parse_propagation_n(ndir, cni, label, inst, d.name, n_ten, sweep)
        all_trials.extend(trows)

        v_deny = [x["propagasi_ms"] for x in trows if x["arah"] == "deny" and x["valid"] == 1]
        v_allow = [x["propagasi_ms"] for x in trows if x["arah"] == "allow" and x["valid"] == 1]
        vb_deny = [x["propagasi_before_ms"] for x in trows if x["arah"] == "deny" and x["valid"] == 1]
        vb_allow = [x["propagasi_before_ms"] for x in trows if x["arah"] == "allow" and x["valid"] == 1]
        api_rtts = [float(x["api_rtt_ms"]) for x in trows if x["http"] in ("200", "201")]

        idle_ag = agent_window(agent_rows, int(r["idle_start_ms"]), int(r["idle_end_ms"]))
        churn_ag = agent_window(agent_rows, int(r["churn_start_ms"]), int(r["churn_end_ms"]))

        m2 = parse_fortio(ndir / "m2-newconn.json")

        scale_rows.append({
            "cni": cni,
            "label": label,
            "install": inst,
            "run": d.name,
            "step_idx": int(r["step_idx"]),
            "n_tenants": n_ten,
            "sweep_order": sweep,
            "prev_n": int(r["prev_n"]),
            "m5_ready_s": float(r["m5_ready_s"]),
            "pods_ready": int(r["pods_ready"]),
            "policies_count": int(r["policies_count"]),
            "prop_deny_med_ms": st.median(v_deny) if v_deny else float("nan"),
            "prop_allow_med_ms": st.median(v_allow) if v_allow else float("nan"),
            "prop_deny_before_med_ms": st.median(vb_deny) if vb_deny else float("nan"),
            "prop_allow_before_med_ms": st.median(vb_allow) if vb_allow else float("nan"),
            "api_rtt_med_ms": st.median(api_rtts) if api_rtts else float("nan"),
            "valid_deny": len(v_deny),
            "valid_allow": len(v_allow),
            "total_trials_dir": sum(1 for x in trows if x["arah"] == "deny"),
            "idle_agent_ram_mi": idle_ag["ram_mi"],
            "idle_agent_cpu_m": idle_ag["cpu_m"],
            "idle_all_cpu_m": idle_ag["all_cpu_m"],
            "idle_all_ram_mi": idle_ag["all_ram_mi"],
            "idle_samples": idle_ag["samples"],
            "churn_agent_ram_mi": churn_ag["ram_mi"],
            "churn_agent_cpu_m": churn_ag["cpu_m"],
            "churn_agent_cpu_max_m": churn_ag["cpu_max_m"],
            "churn_all_cpu_m": churn_ag["all_cpu_m"],
            "churn_all_ram_mi": churn_ag["all_ram_mi"],
            "churn_samples": churn_ag["samples"],
            "m2_qps": m2["qps"],
            "m2_err_pct": m2["err_pct"],
            "m2_p50_ms": m2["p50_ms"],
            "m2_p99_ms": m2["p99_ms"],
        })

    by_n = {r["n_tenants"]: r for r in scale_rows}
    ns_present = sorted(by_n)
    slope_row = None
    if len(ns_present) >= 2:
        n_lo, n_hi = ns_present[0], ns_present[-1]
        r_lo, r_hi = by_n[n_lo], by_n[n_hi]
        dn = float(n_hi - n_lo)
        d_ram = r_hi["idle_agent_ram_mi"] - r_lo["idle_agent_ram_mi"]
        slope_row = {
            "cni": cni,
            "label": label,
            "install": inst,
            "run": d.name,
            "sweep_order": scale_rows[0]["sweep_order"],
            "n_min": n_lo,
            "n_max": n_hi,
            "delta_ram_mi": d_ram,
            "ram_per_tenant_mi": d_ram / dn if dn > 0 else float("nan"),
            "delta_prop_deny_ms": r_hi["prop_deny_med_ms"] - r_lo["prop_deny_med_ms"],
            "delta_prop_allow_ms": r_hi["prop_allow_med_ms"] - r_lo["prop_allow_med_ms"],
            "delta_m2_p99_ms": r_hi["m2_p99_ms"] - r_lo["m2_p99_ms"],
            "delta_m5_ready_s": r_hi["m5_ready_s"] - r_lo["m5_ready_s"],
        }

    return scale_rows, all_trials, slope_row


def fmt_num(x, d=4):
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return ""
    if isinstance(x, int):
        return str(x)
    return f"{x:.{d}f}"


def fmt_disp(x, d=2):
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return "—"
    return f"{x:.{d}f}"


def write_csv(path, rows_list, fieldnames):
    if not fieldnames:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        for r in rows_list:
            w.writerow({k: (fmt_num(r.get(k), 4) if isinstance(r.get(k), float) else r.get(k, "")) for k in fieldnames})


def compare_pair(vc, vs, direction, is_uji):
    mc, lo_c, hi_c = st.median(vc), min(vc), max(vc)
    ms, lo_s, hi_s = st.median(vs), min(vs), max(vs)
    overlap = not (hi_c < lo_s or hi_s < lo_c)
    diff_pct = (ms - mc) / abs(mc) * 100.0 if abs(mc) >= 1e-3 else (0.0 if abs(ms) < 1e-3 else float("nan"))
    p_val, _ = mann_whitney(vc, vs)

    if is_uji or len(vc) < 3 or len(vs) < 3:
        verdict = "n<3"
    elif direction == "check":
        verdict = "control"
    elif not overlap:
        if direction == "lower":
            verdict = "Calico" if hi_c < lo_s else "Cilium"
        else:
            verdict = "Calico" if lo_c > hi_s else "Cilium"
    elif p_val < 0.05 and mc != ms:
        better = ("Calico" if mc < ms else "Cilium") if direction == "lower" else ("Calico" if mc > ms else "Cilium")
        verdict = f"tendency: {better}"
    else:
        verdict = "equivalent"
    return mc, lo_c, hi_c, ms, lo_s, hi_s, diff_pct, overlap, p_val, verdict


def summarize(scales, slopes, is_uji=False):
    out = []
    n_values = sorted({r["n_tenants"] for r in scales})
    for n_ten in n_values:
        for key, title, direction, dec in SUMMARY_METRICS:
            vc = [r[key] for r in scales if r["cni"] == "calico" and r["n_tenants"] == n_ten
                  and isinstance(r.get(key), (int, float)) and not math.isnan(r[key])]
            vs = [r[key] for r in scales if r["cni"] == "cilium" and r["n_tenants"] == n_ten
                  and isinstance(r.get(key), (int, float)) and not math.isnan(r[key])]
            if not vc or not vs:
                continue
            mc, lo_c, hi_c, ms, lo_s, hi_s, diff_pct, overlap, p_val, verdict = compare_pair(vc, vs, direction, is_uji)
            out.append({
                "group": f"N={n_ten}",
                "n_tenants": n_ten,
                "metric": key,
                "title": title,
                "decimals": dec,
                "n_calico": len(vc),
                "calico_median": mc,
                "calico_min": lo_c,
                "calico_max": hi_c,
                "n_cilium": len(vs),
                "cilium_median": ms,
                "cilium_min": lo_s,
                "cilium_max": hi_s,
                "diff_pct": diff_pct,
                "ranges_overlap": "yes" if overlap else "no",
                "mw_p": p_val,
                "verdict": verdict,
            })

    return out


def summarize_support(scales, slopes):
    def row(group, n_ten, key, title, dec, vc, vs):
        mc, ms = st.median(vc), st.median(vs)
        diff = (ms - mc) / abs(mc) * 100.0 if abs(mc) >= 1e-3 else (0.0 if abs(ms) < 1e-3 else float("nan"))
        return {"group": group, "n_tenants": n_ten, "metric": key, "title": title, "decimals": dec,
                "n_calico": len(vc), "calico_median": mc, "calico_min": min(vc), "calico_max": max(vc),
                "n_cilium": len(vs), "cilium_median": ms, "cilium_min": min(vs), "cilium_max": max(vs),
                "diff_pct": diff}

    def values(rows, cni, key):
        return [r[key] for r in rows if r["cni"] == cni
                and isinstance(r.get(key), (int, float)) and not math.isnan(r[key])]

    out = []
    for n_ten in sorted({r["n_tenants"] for r in scales}):
        at_n = [r for r in scales if r["n_tenants"] == n_ten]
        for key, title, dec in SUPPORT_METRICS:
            vc, vs = values(at_n, "calico", key), values(at_n, "cilium", key)
            if vc and vs:
                out.append(row(f"N={n_ten}", n_ten, key, title, dec, vc, vs))
    for key, title, dec in SLOPE_METRICS:
        vc, vs = values(slopes, "calico", key), values(slopes, "cilium", key)
        if vc and vs:
            out.append(row("slope", 0, key, title, dec, vc, vs))
    return out


def write_markdown(path, summary_rows, support_rows):
    lines = ["# S3 NetworkPolicy Scalability & Propagation — Summary Tables", ""]

    def cells(r):
        d = r["decimals"]
        c_str = f"{fmt_disp(r['calico_median'], d)} [{fmt_disp(r['calico_min'], d)}–{fmt_disp(r['calico_max'], d)}]"
        s_str = f"{fmt_disp(r['cilium_median'], d)} [{fmt_disp(r['cilium_min'], d)}–{fmt_disp(r['cilium_max'], d)}]"
        d_str = f"{fmt_disp(r['diff_pct'], 1)}%" if not math.isnan(r["diff_pct"]) else "—"
        return c_str, s_str, d_str

    groups = list(dict.fromkeys(r["group"] for r in summary_rows))
    for g in groups:
        lines += [f"## Scale Point {g} Tenants", "",
                  "| Metric | Calico median [min–max] | Cilium median [min–max] | Cilium vs Calico | Overlap | MW p | Reading |",
                  "|---|---|---|---|---|---|---|"]
        for r in [x for x in summary_rows if x["group"] == g]:
            c_str, s_str, d_str = cells(r)
            lines.append(f"| {r['title']} | {c_str} | {s_str} | {d_str} | "
                         f"{r['ranges_overlap']} | {fmt_disp(r['mw_p'], 3)} | {r['verdict']} |")
        lines.append("")
    lines += ["## Checks and supporting values (not compared)", "",
              "No verdict and no Mann-Whitney test: these values explain or validate the results.", "",
              "| Group | Value | Calico median [min–max] | Cilium median [min–max] | Cilium vs Calico |",
              "|---|---|---|---|---|"]
    for r in support_rows:
        c_str, s_str, d_str = cells(r)
        grp = r["group"] if r["group"] != "slope" else "N_min -> N_max"
        lines.append(f"| {grp} | {r['title']} | {c_str} | {s_str} | {d_str} |")
    path.write_text("\n".join(lines) + "\n")



def style_ax(ax):
    ax.set_facecolor(SURFACE)
    ax.tick_params(colors=MUTED, labelsize=8, length=0)
    ax.grid(axis="y", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    for s in ("top", "right", "left"):
        ax.spines[s].set_visible(False)
    ax.spines["bottom"].set_color(GRID)


def fmt_val(v):
    a = abs(v)
    if a >= 100:
        return f"{v:.0f}"
    if a >= 10:
        return f"{v:.1f}"
    return f"{v:.2f}"


def add_legend(fig, extra_handles=None, extra_labels=None, y=0.995):
    handles = [plt.Rectangle((0, 0), 1, 1, color=COLOR[c]) for c in CNIS]
    labels = [NAME[c] for c in CNIS]
    if extra_handles:
        handles.extend(extra_handles)
        labels.extend(extra_labels)
    fig.legend(handles, labels, loc="upper right", frameon=False,
               fontsize=8.5, ncol=len(handles), labelcolor=TEXT, bbox_to_anchor=(0.99, y))


def draw_scale_lines(ax, scales, n_vals, key, ylabel, title, ref_y=None):
    style_ax(ax)
    xs = list(range(len(n_vals)))
    all_v = []
    med_by = {}
    for cni in CNIS:
        for n_ten in n_vals:
            ys = [r[key] for r in scales if r["cni"] == cni and r["n_tenants"] == n_ten
                  and isinstance(r.get(key), (int, float)) and not math.isnan(r[key])]
            if ys:
                med_by[(cni, n_ten)] = float(np.median(np.asarray(ys, float)))
    for cni, off in (("calico", -0.05), ("cilium", 0.05)):
        meds, los, his, x_pts, ns_used = [], [], [], [], []
        for idx, n_ten in enumerate(n_vals):
            ys = [r[key] for r in scales if r["cni"] == cni and r["n_tenants"] == n_ten
                  and isinstance(r.get(key), (int, float)) and not math.isnan(r[key])]
            if not ys:
                continue
            arr = np.asarray(ys, float)
            all_v.extend(ys)
            x_pts.append(idx + off)
            ns_used.append(n_ten)
            meds.append(float(np.median(arr)))
            los.append(float(arr.min()))
            his.append(float(arr.max()))
        if x_pts:
            m_arr = np.asarray(meds)
            lo_arr = np.asarray(los)
            hi_arr = np.asarray(his)
            ax.plot(x_pts, m_arr, marker="o", markersize=5, linewidth=1.8, color=COLOR[cni], zorder=3)
            ax.errorbar(x_pts, m_arr, yerr=[np.maximum(0.0, m_arr - lo_arr), np.maximum(0.0, hi_arr - m_arr)],
                        fmt="none", ecolor=COLOR[cni], elinewidth=1.0, capsize=2.5, alpha=0.65, zorder=2)
            other = "cilium" if cni == "calico" else "calico"
            for xp, mv, nt in zip(x_pts, meds, ns_used):
                other_mv = med_by.get((other, nt), mv)
                above = (mv > other_mv) or (mv == other_mv and cni == "calico")
                va_off = 7 if above else -10
                ax.annotate(fmt_val(mv), (xp, mv), xytext=(0, va_off), textcoords="offset points",
                            ha="center", va="bottom" if above else "top", fontsize=6.8, color=COLOR[cni],
                            fontweight="bold")
    if ref_y is not None:
        ax.axhline(ref_y, color=MUTED, linewidth=0.8, linestyle="--", alpha=0.7, zorder=1)
        all_v.append(ref_y)
    lo_min = min(all_v, default=0.0)
    hi_max = max(all_v, default=1.0)
    ymin = min(0.0, lo_min * 1.15) if lo_min < 0 else 0.0
    ax.set_ylim(ymin, hi_max * 1.25 if hi_max > 0 else 1.0)
    ax.set_xticks(xs, [f"N={n}\n({3*n} pol)" for n in n_vals], color=MUTED, fontsize=8)
    ax.set_ylabel(ylabel, color=MUTED, fontsize=8)
    ax.set_title(title, fontsize=9, fontweight="bold", color=TEXT, loc="left", pad=6)


def draw_scale_bars(ax, scales, n_vals, key, ylabel, title, ref_y=None):
    style_ax(ax)
    w = 0.36
    rng = np.random.default_rng(42)
    all_v = []
    for i, n_ten in enumerate(n_vals):
        for cni, off in (("calico", -w / 2), ("cilium", w / 2)):
            ys = [r[key] for r in scales if r["cni"] == cni and r["n_tenants"] == n_ten
                  and isinstance(r.get(key), (int, float)) and not math.isnan(r[key])]
            if not ys:
                continue
            arr = np.asarray(ys, float)
            all_v.extend(ys)
            med, lo, hi = float(np.median(arr)), float(arr.min()), float(arr.max())
            ax.bar(i + off, med, w * 0.9, color=COLOR[cni], alpha=0.88, zorder=2)
            ax.errorbar(i + off, med, yerr=[[max(0.0, med - lo)], [max(0.0, hi - med)]],
                        fmt="none", ecolor=TEXT, elinewidth=0.9, capsize=2.4, alpha=0.7, zorder=4)
            if len(arr) > 1:
                jit = rng.uniform(-w * 0.18, w * 0.18, size=len(arr))
                ax.scatter(np.full(len(arr), i + off) + jit, arr, s=10, color=TEXT, alpha=0.35, linewidths=0, zorder=3)
            ax.annotate(fmt_val(med), (i + off, max(med, hi)), xytext=(0, 3), textcoords="offset points",
                        ha="center", va="bottom", fontsize=6.6, color=TEXT)
    if ref_y is not None:
        ax.axhline(ref_y, color=TEXT, linewidth=0.85, linestyle="--", alpha=0.65, zorder=1)
        all_v.append(ref_y)
    lo_min = min(all_v, default=0.0)
    hi_max = max(all_v, default=1.0)
    ymin = min(0.0, lo_min * 1.15) if lo_min < 0 else 0.0
    ax.set_ylim(ymin, hi_max * 1.24 if hi_max > 0 else 1.0)
    ax.set_xticks(range(len(n_vals)), [f"N={n}" for n in n_vals], color=MUTED, fontsize=8)
    ax.set_ylabel(ylabel, color=MUTED, fontsize=8)
    ax.set_title(title, fontsize=9, fontweight="bold", color=TEXT, loc="left", pad=6)


def make_charts(scales, slopes, chart_dir):
    chart_dir.mkdir(parents=True, exist_ok=True)
    n_vals = sorted({r["n_tenants"] for r in scales})

    fig, axes = plt.subplots(2, 3, figsize=(12.8, 7.0), facecolor=SURFACE)
    draw_scale_lines(axes[0, 0], scales, n_vals, "prop_deny_med_ms", "ms (t1 - t0_after)",
                     "1. S3-M1 Policy Propagation — Deny", ref_y=20.0)
    draw_scale_lines(axes[0, 1], scales, n_vals, "prop_allow_med_ms", "ms (t1 - t0_after)",
                     "2. S3-M1 Policy Propagation — Allow", ref_y=20.0)
    draw_scale_lines(axes[0, 2], scales, n_vals, "idle_agent_ram_mi", "MiB (per node)",
                     "3. S3-M4 Worker Agent RAM (Idle)")
    draw_scale_lines(axes[1, 0], scales, n_vals, "churn_agent_cpu_m", "millicores (per node)",
                     "4. S3-M4 Worker Agent CPU (Policy Churn)")
    draw_scale_lines(axes[1, 1], scales, n_vals, "m2_p99_ms", "ms",
                     "5. S3-M2 HTTP New-Connection p99")
    draw_scale_lines(axes[1, 2], scales, n_vals, "m5_ready_s", "seconds",
                     "6. S3-M5 Batch Provisioning Time")
    fig.suptitle("S3 NetworkPolicy Scalability (5 -> 50 Tenants) — Overview",
                 fontsize=11, fontweight="bold", color=TEXT, x=0.01, y=0.99, ha="left")
    probe_line = [plt.Line2D([0], [0], color=MUTED, linewidth=0.85, linestyle="--")]
    add_legend(fig, probe_line, ["20 ms probe interval"])
    fig.tight_layout(rect=(0, 0, 1, 0.95))
    fig.savefig(chart_dir / "s1-overview.png", dpi=180)
    plt.close(fig)

    fig, axes = plt.subplots(1, 2, figsize=(10.0, 4.3), facecolor=SURFACE)
    draw_scale_bars(axes[0], scales, n_vals, "prop_deny_med_ms", "ms (t1 - t0_after)",
                    "1. Deny Propagation (Delete allow-intra)", ref_y=20.0)
    draw_scale_bars(axes[1], scales, n_vals, "prop_allow_med_ms", "ms (t1 - t0_after)",
                    "2. Allow Propagation (Create allow-intra)", ref_y=20.0)
    fig.suptitle("S3 Policy Propagation Detail — Deny vs Allow Across Tenant Scale",
                 fontsize=10.8, fontweight="bold", color=TEXT, x=0.01, y=0.99, ha="left")
    probe_line2 = [plt.Line2D([0], [0], color=TEXT, linewidth=0.85, linestyle="--", alpha=0.65)]
    add_legend(fig, probe_line2, ["20 ms probe interval"])
    fig.tight_layout(rect=(0, 0, 1, 0.93))
    fig.savefig(chart_dir / "s1-propagation.png", dpi=180)
    plt.close(fig)

    fig, axes = plt.subplots(2, 2, figsize=(11.6, 6.8), facecolor=SURFACE)
    draw_scale_bars(axes[0, 0], scales, n_vals, "idle_agent_ram_mi", "MiB (per node)",
                    "1. S3-M4 Worker Agent RAM (Idle)")
    draw_scale_bars(axes[0, 1], scales, n_vals, "churn_agent_cpu_m", "millicores (per node)",
                    "2. S3-M4 Worker Agent CPU (Policy Churn)")
    draw_scale_bars(axes[1, 0], scales, n_vals, "idle_all_ram_mi", "MiB (2 workers)",
                    "3. S3-M4 All CNI Pods RAM (Idle)")
    draw_scale_bars(axes[1, 1], scales, n_vals, "churn_all_cpu_m", "millicores (2 workers)",
                    "4. S3-M4 All CNI Pods CPU (Policy Churn)")
    fig.suptitle("S3 CNI Resource Scaling",
                 fontsize=10.8, fontweight="bold", color=TEXT, x=0.01, y=0.99, ha="left")
    add_legend(fig)
    fig.tight_layout(rect=(0, 0, 1, 0.95))
    fig.savefig(chart_dir / "s1-resources.png", dpi=180)
    plt.close(fig)


def print_ringkas(round_dir):
    scales, _, slope = parse_round(pathlib.Path(round_dir))
    c0 = scales[0]
    print(f"Ringkasan S3 {c0['cni']} {c0['label']} (sweep={c0['sweep_order']}):")
    for r in sorted(scales, key=lambda x: x["n_tenants"]):
        print(f"  N={r['n_tenants']:2d} | ready={r['m5_ready_s']:5.1f}s | "
              f"deny={fmt_disp(r['prop_deny_med_ms'],1)}ms ({r['valid_deny']}/{r['total_trials_dir']}) "
              f"allow={fmt_disp(r['prop_allow_med_ms'],1)}ms ({r['valid_allow']}/{r['total_trials_dir']}) | "
              f"RAM/node={fmt_disp(r['idle_agent_ram_mi'],1)}MiB CPU_churn/node={fmt_disp(r['churn_agent_cpu_m'],1)}m | "
              f"M2_p99={fmt_disp(r['m2_p99_ms'],2)}ms")
    if slope:
        print(f"  Δ(N={slope['n_min']}->{slope['n_max']}): ΔRAM={fmt_disp(slope['delta_ram_mi'],1)}MiB "
              f"({fmt_disp(slope['ram_per_tenant_mi'],3)}MiB/tenant), Δready={fmt_disp(slope['delta_m5_ready_s'],1)}s")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ringkas", help="Print concise summary for a single round directory")
    ap.add_argument("--data", default="s3-skalabilitas-networkpolicy-gcp", help="Dataset directory name under results/raw/")
    ap.add_argument("--out", default="", help="Output directory (default: results/processed/<data>)")
    ap.add_argument("--uji", action="store_true", help="Include dry-run (*-uji) directories and suppress verdicts")
    a = ap.parse_args()

    if a.ringkas:
        print_ringkas(a.ringkas)
        return

    raw_root = ROOT / "results/raw" / a.data
    out_dir = pathlib.Path(a.out) if a.out else (ROOT / "results/processed" / a.data)
    pattern = "*-uji" if a.uji else "*-p[0-9]*"

    all_scales, all_trials, all_slopes = [], [], []
    for cni in CNIS:
        cdir = raw_root / cni
        if not cdir.exists():
            continue
        dirs = sorted([p for p in cdir.glob(pattern) if (p / "DONE").exists()],
                      key=lambda p: (round_no(p.name.split("-")[-1]), p.name))
        for d in dirs:
            scs, trs, slp = parse_round(d)
            all_scales.extend(scs)
            all_trials.extend(trs)
            if slp:
                all_slopes.append(slp)

    if not all_scales:
        raise SystemExit(f"Tidak ada putaran selesai di {raw_root} (pola {pattern})")

    scale_fields = list(all_scales[0].keys())
    trial_fields = list(all_trials[0].keys()) if all_trials else []
    slope_fields = list(all_slopes[0].keys()) if all_slopes else []
    sum_fields = [
        "group", "n_tenants", "metric", "title", "decimals",
        "n_calico", "calico_median", "calico_min", "calico_max",
        "n_cilium", "cilium_median", "cilium_min", "cilium_max",
        "diff_pct", "ranges_overlap", "mw_p", "verdict",
    ]

    summary_rows = summarize(all_scales, all_slopes, is_uji=a.uji)
    support_rows = summarize_support(all_scales, all_slopes)
    support_fields = [f for f in sum_fields if f not in ("ranges_overlap", "mw_p", "verdict")]
    write_csv(out_dir / "skala.csv", all_scales, scale_fields)
    write_csv(out_dir / "trials-all.csv", all_trials, trial_fields)
    if all_slopes:
        write_csv(out_dir / "putaran-slope.csv", all_slopes, slope_fields)
    write_csv(out_dir / "ringkasan.csv", summary_rows, sum_fields)
    write_csv(out_dir / "pendukung.csv", support_rows, support_fields)
    write_markdown(out_dir / "tabel.md", summary_rows, support_rows)
    make_charts(all_scales, all_slopes, out_dir / "charts")
    n_rounds = len({(r["cni"], r["run"]) for r in all_scales})
    print(f"Analisis S3 selesai -> {out_dir} ({n_rounds} putaran total, {len(all_trials)} transisi policy)")


if __name__ == "__main__":
    main()
