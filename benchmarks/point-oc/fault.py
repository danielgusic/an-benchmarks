import json
import matplotlib.pyplot as plt
import subprocess
import sys

class ErrorType:
    def __init__(self, name, id, readable):
        self.name = name
        self.id = id
        self.readable = readable

    def __str__(self):
        return self.name

    def __repr__(self):
        return self.name

# NO_ERROR = 0
# ORACLE_ERROR = 1
# WASM_ERROR = 2
# AN_ERROR = 3
NO_ERROR = ErrorType("NO_ERROR", 0, "No error")
ORACLE_ERROR = ErrorType("ORACLE_ERROR", 1, "Oracle Error")
WASM_ERROR = ErrorType("WASM_ERROR", 2, "Wasm Trap")
AN_ERROR = ErrorType("AN_ERROR", 3, "AN-Encoding Error")
CRASH = ErrorType("CRASH", 128, "Crash")
TIMEOUT = ErrorType("TIMEOUT", 1024, "Timeout")
INDICES = ["NO_ERROR", "ORACLE_ERROR", "AN_ERROR", "WASM_ERROR", "CRASH", "TIMEOUT"]
pointoc  = "target/release/point-oc-host"

def err_to_str(err):
    match err:
        case "NO_ERROR":
            return "Correct"
        case "ORACLE_ERROR":
            return "Oracle Error"
        case "WASM_ERROR":
            return "WASM Trap"
        case "AN_ERROR":
            return "AN-Detected"
        case "CRASH":
            return "Crash"
        case "TIMEOUT":
            return "Timeout"

# fp = 416860469
fp = 1000000
def run_experiment(pointoc, enable_an, n_telegrams, net_latency=0, fault_period=fp, reps=1000):
    results = []
    fault_count = 1
    n = str(n_telegrams)
    an = ["--an"] if enable_an else []
    net_delay = ["--network-latency-us", str(net_latency)] if net_latency != 0 else []
    fault_p = str(fault_period)
    timeout = 60
    for i in range(reps):
        # start = time.perf_counter_ns()
        cmd = [pointoc, *an, "--bench", n, *net_delay, "--fault", "all", "--fault-seed", str(i), "--fault-count", str(fault_count),  "--fault-period-fuel", fault_p, "--randomize-fuel"]
        print("---\n{0}\n---".format(" ".join(cmd)))
        try:
            cp = subprocess.run(cmd, timeout=timeout)
            results.append(cp.returncode)
        except subprocess.TimeoutExpired:
            results.append(TIMEOUT.id)
        # after = time.perf_counter_ns()
        # results.append(after - start)
    return results

def measure(out):
    res_an_off = run_experiment(pointoc, False, 100000)
    res_an_on = run_experiment(pointoc, True, 100000)
    results = {"off":
        {"NO_ERROR": 0, "ORACLE_ERROR": 0, "WASM_ERROR": 0, "AN_ERROR": 0, "CRASH": 0, "TIMEOUT": 0},
        "an":
        {"NO_ERROR": 0, "ORACLE_ERROR": 0, "WASM_ERROR": 0, "AN_ERROR": 0, "CRASH": 0, "TIMEOUT": 0}
    }
    for res in res_an_off:
        if res == NO_ERROR.id:
            results["off"][str(NO_ERROR)] += 1
        elif res == ORACLE_ERROR.id:
            results["off"][str(ORACLE_ERROR)] += 1
        elif res == WASM_ERROR.id:
            results["off"][str(WASM_ERROR)] += 1
        elif res == AN_ERROR.id:
            results["off"][str(AN_ERROR)] += 1
        elif res == TIMEOUT.id:
            results["off"][str(TIMEOUT)] += 1
        else:
            results["off"][str(CRASH)] += 1
    for res in res_an_on:
        if res == NO_ERROR.id:
            results["an"][str(NO_ERROR)] += 1
        elif res == ORACLE_ERROR.id:
            results["an"][str(ORACLE_ERROR)] += 1
        elif res == WASM_ERROR.id:
            results["an"][str(WASM_ERROR)] += 1
        elif res == AN_ERROR.id:
            results["an"][str(AN_ERROR)] += 1
        elif res == TIMEOUT.id:
            results["an"][str(TIMEOUT)] += 1
        else:
            results["an"][str(CRASH)] += 1
    with open(out, "w+") as fp:
        json.dump(results, fp)

COLORS = {
    "NO_ERROR": "#CCDCF0",
    "ORACLE_ERROR": "#CC4430",
    "AN_ERROR": "#46A274",
    "WASM_ERROR": "#ECA838",
    "CRASH": "#56428F",
    "TIMEOUT": "#1E2833",
}
INK = "#2B2F36"
MUTED = "#7A828E"
STYLE = {
    "font.size": 8,
    "pdf.fonttype": 42,
    "axes.edgecolor": MUTED,
    "axes.labelcolor": INK,
    "axes.linewidth": 0.6,
    "xtick.color": MUTED,
    "ytick.color": MUTED,
    "xtick.labelcolor": INK,
    "ytick.labelcolor": MUTED,
}
BAR_WIDTH = 0.18
X_MAIN = -0.27
X_ZOOM = 0.0
ZOOM_SPAN = (0.4, 0.9)
LABEL_SIZE = 6.5
GROUPS = [("off", "Unencoded"), ("an", "AN-Encoded")]

def plot(inf, out):
    with open(inf) as fp:
        results = json.load(fp)
    with plt.rc_context(STYLE):
        _plot(results, out)

def _plot(results, out):
    groups = [(results[key], name) for (key, name) in GROUPS]
    fig, ax = plt.subplots(figsize=(0.92 * (len(groups) + 0.2) + 0.75, 3.3))
    totals = [sum(counts[idx] for idx in INDICES) for (counts, _) in groups]
    top = max(totals) or 1
    (z_lo, z_hi) = (ZOOM_SPAN[0] * top, ZOOM_SPAN[1] * top)
    half = BAR_WIDTH / 2

    ax.set_xlim(-0.6, len(groups) - 0.4)
    ax.set_ylim(0, top * 1.02)
    axes_height_in = fig.get_size_inches()[1] * ax.get_position().height
    label_gap = LABEL_SIZE * 1.3 / 72 / axes_height_in * top * 1.02

    for (i, (results_group, _)) in enumerate(groups):
        counts = {idx: results_group[idx] for idx in INDICES}
        total = totals[i]
        if total == 0:
            continue
        faults = total - counts["NO_ERROR"]
        (x_main, x_zoom) = (i + X_MAIN, i + X_ZOOM)

        draw_stack(ax, x_main, counts, lambda v: v, 0, label=(i == 0))

        ax.text(x_zoom - half, z_lo - 0.03 * top, fmt_pct(faults, total),
                ha="left", va="top", fontsize=8, fontweight="bold", color=INK)
        if faults == 0:
            continue

        fault_counts = {idx: v for (idx, v) in counts.items() if idx != "NO_ERROR"}
        scale = (z_hi - z_lo) / faults
        draw_stack(ax, x_zoom, fault_counts, lambda v: v * scale, z_lo)

        ax.fill([x_main + half, x_main + half, x_zoom - half, x_zoom - half],
                [counts["NO_ERROR"], total, z_hi, z_lo],
                color=MUTED, alpha=0.16, linewidth=0, zorder=1)

        segments = []
        bottom = z_lo
        for (idx, v) in fault_counts.items():
            if v:
                segments.append((bottom + v * scale / 2, fmt_pct(v, total)))
            bottom += v * scale
        label_x = x_zoom + half + 0.09
        for ((y_seg, text), y_lab) in zip(segments, spread([y for (y, _) in segments], label_gap, z_lo, z_hi)):
            ax.plot([x_zoom + half + 0.015, x_zoom + half + 0.05, label_x - 0.015],
                    [y_seg, y_lab, y_lab], color=MUTED, linewidth=0.5, solid_capstyle="round")
            ax.text(label_x, y_lab, text, ha="left", va="center", fontsize=LABEL_SIZE, color=INK)

    ax.set_xticks(range(len(groups)), [name for (_, name) in groups])
    ax.tick_params(axis="x", length=0, pad=6, labelsize=9)
    ax.tick_params(axis="y", length=0, pad=4)
    ax.set_ylabel("Outcome", labelpad=8)
    ax.spines[["top", "right", "left"]].set_visible(False)
    ax.yaxis.grid(True, color="#E6E9EE", linewidth=0.6)
    ax.set_axisbelow(True)

    ax.legend(ncols=2, loc="lower left", bbox_to_anchor=(0, 1.03), frameon=False,
              handlelength=0.9, handleheight=0.9, handletextpad=0.5, columnspacing=1.4,
              borderaxespad=0, labelcolor=INK)
    fig.savefig(out, format="pdf", bbox_inches="tight", pad_inches=0.03)
    plt.close(fig)

def draw_stack(ax, x, counts, scale, base, label=False):
    bottom = base
    for (idx, v) in counts.items():
        h = scale(v)
        ax.bar(x, h, width=BAR_WIDTH, bottom=bottom, color=COLORS[idx], linewidth=0,
               label=err_to_str(idx) if label else None, zorder=2)
        bottom += h

def fmt_pct(part, whole):
    pct = 100 * part / whole
    return "<0.1%" if 0 < pct < 0.1 else f"{pct:.1f}%"

def spread(ys, gap, lo, hi):
    out = list(ys)
    for i in range(1, len(out)):
        out[i] = max(out[i], out[i - 1] + gap)
    if out and out[-1] > hi:
        out[-1] = hi
        for i in range(len(out) - 2, -1, -1):
            out[i] = min(out[i], out[i + 1] - gap)
    return [max(y, lo) if len(out) == 1 else y for y in out]

if sys.argv[1] == "measure":
    measure(sys.argv[2])
elif sys.argv[1] == "plot":
    plot(sys.argv[2], sys.argv[3])
else:
    print("Unknown command")
