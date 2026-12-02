import matplotlib.pyplot as plt
import csv
import sys
from collections import defaultdict
import pprint

BENCHES_MAPPING = {"fib": "A", "qsort": "B", "bub": "C", "crc32": "D", "primes": "E"}
# EXCLUDED_BENCHES = ["bubfull", "fib", "bub", "primes"]
# EXCLUDED_BENCHES = ["bubfull", "crc32", "qsort"]
EXCLUDED_BENCHES = ["bubfull"]
SQLITE_BENCHES = ["st_main", "st_orm", "st_fp", "st_star"]
OUTCOMES = ["correct", "sdc", "an-detected", "trap", "crash", "timeout"]
COLORS = {
    "correct": "#CCDCF0",
    "sdc": "#CC4430",
    "an-detected": "#46A274",
    "trap": "#ECA838",
    "crash": "#56428F",
    "timeout": "#1E2833",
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

def import_data(path):
    results = defaultdict(lambda: {mode: {"correct": 0, "sdc": 0, "an-detected": 0, "trap": 0, "crash": 0, "timeout": 0} for mode in ["off", "an"]})
    with open(path) as fp:
        reader = csv.DictReader(fp)
        for row in reader:
            if row["bench"] not in EXCLUDED_BENCHES:
                # results[row["bench"]][row["mode"]].append(int(row["ns"]))
                mode = row["mode"]
                region = row["region"]
                outcome = row["outcome"]
                if outcome != "golden":
                    results[row["bench"]][mode][outcome] += 1
                    print(row)
    return results

BAR_WIDTH = 0.18
X_MAIN = -0.27
X_ZOOM = 0.0
ZOOM_SPAN = (0.4, 0.9)
LABEL_SIZE = 6.5

def plot(results, out, mode="off"):
    with plt.rc_context(STYLE):
        _plot(results, out, mode)

def _plot(results, out, mode):
    fig, ax = plt.subplots(figsize=(6.4, 3.3))
    benches = []
    dataset = {o: [] for o in OUTCOMES}
    selected_micros = [b for b in BENCHES_MAPPING.keys() if b not in EXCLUDED_BENCHES]
    selected_benches = SQLITE_BENCHES if any([b in  SQLITE_BENCHES for b in results.keys()]) else selected_micros
    for bench in selected_benches:
        benches.append(BENCHES_MAPPING.get(bench, bench))
        for (k, v) in results[bench][mode].items():
            dataset[k].append(v)
    totals = [sum(col) for col in zip(*dataset.values())]
    top = max(totals) or 1
    (z_lo, z_hi) = (ZOOM_SPAN[0] * top, ZOOM_SPAN[1] * top)
    half = BAR_WIDTH / 2

    ax.set_xlim(-0.6, len(benches) - 0.4)
    ax.set_ylim(0, top * 1.02)
    axes_height_in = fig.get_size_inches()[1] * ax.get_position().height
    label_gap = LABEL_SIZE * 1.3 / 72 / axes_height_in * top * 1.02

    for (i, bench) in enumerate(benches):
        counts = {o: dataset[o][i] for o in OUTCOMES}
        total = totals[i]
        if total == 0:
            continue
        faults = total - counts["correct"]
        (x_main, x_zoom) = (i + X_MAIN, i + X_ZOOM)

        draw_stack(ax, x_main, counts, lambda v: v, 0, label=(i == 0))

        ax.text(x_zoom - half, z_lo - 0.03 * top, fmt_pct(faults, total),
                ha="left", va="top", fontsize=8, fontweight="bold", color=INK)
        if faults == 0:
            continue

        fault_counts = {o: v for (o, v) in counts.items() if o != "correct"}
        scale = (z_hi - z_lo) / faults
        draw_stack(ax, x_zoom, fault_counts, lambda v: v * scale, z_lo)

        ax.fill([x_main + half, x_main + half, x_zoom - half, x_zoom - half],
                [counts["correct"], total, z_hi, z_lo],
                color=MUTED, alpha=0.16, linewidth=0, zorder=1)

        segments = []
        bottom = z_lo
        for (o, v) in fault_counts.items():
            if v:
                segments.append((bottom + v * scale / 2, fmt_pct(v, total)))
            bottom += v * scale
        label_x = x_zoom + half + 0.09
        for ((y_seg, text), y_lab) in zip(segments, spread([y for (y, _) in segments], label_gap, z_lo, z_hi)):
            ax.plot([x_zoom + half + 0.015, x_zoom + half + 0.05, label_x - 0.015],
                    [y_seg, y_lab, y_lab], color=MUTED, linewidth=0.5, solid_capstyle="round")
            ax.text(label_x, y_lab, text, ha="left", va="center", fontsize=LABEL_SIZE, color=INK)

    ax.set_xticks(range(len(benches)), benches)
    ax.tick_params(axis="x", length=0, pad=6, labelsize=9)
    ax.tick_params(axis="y", length=0, pad=4)
    ax.set_xlabel("Benchmark", labelpad=6)
    ax.set_ylabel("Outcome", labelpad=8)
    ax.spines[["top", "right", "left"]].set_visible(False)
    ax.yaxis.grid(True, color="#E6E9EE", linewidth=0.6)
    ax.set_axisbelow(True)

    if mode == "off":
        ax.legend(ncols=len(OUTCOMES), loc="lower left", bbox_to_anchor=(0, 1.03), frameon=False,
                  handlelength=0.9, handleheight=0.9, handletextpad=0.5, columnspacing=1.4,
                  borderaxespad=0, labelcolor=INK)
    fig.savefig(out, format="pdf", bbox_inches="tight", pad_inches=0.03)
    plt.close(fig)

def draw_stack(ax, x, counts, scale, base, label=False):
    bottom = base
    for (outcome, v) in counts.items():
        h = scale(v)
        ax.bar(x, h, width=BAR_WIDTH, bottom=bottom, color=COLORS[outcome], linewidth=0,
               label=outcome if label else None, zorder=2)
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

results = import_data(sys.argv[1])
pprint.pp(dict(results))
plot(results, sys.argv[2], sys.argv[3])
