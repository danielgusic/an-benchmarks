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

def import_data(path):
    results = defaultdict(lambda: {mode: {"correct": 0, "sdc": 0, "an-detected": 0, "trap": 0, "crash": 0, "timeout": 0} for mode in ["off", "an"]})
    # results = defaultdict(lambda: {mode: {"correct": 0, "sdc": 0, "an-detected": 0, "trap": 0, "crash": 0, "timeout": 0} for mode in ["off", "an"] for region in ["memory", "shadow", "stack", "code", "runtime"]})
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

def plot(results, out, mode="off"):
    fig, ax = plt.subplots()
    benches = []
    dataset = {"correct": [], "sdc": [], "an-detected": [], "trap": [], "crash": [], "timeout": []}
    selected_micros = [b for b in BENCHES_MAPPING.keys() if b not in EXCLUDED_BENCHES]
    selected_benches = SQLITE_BENCHES if any([b in  SQLITE_BENCHES for b in results.keys()]) else selected_micros
    for bench in selected_benches:
        try:
            benches.append(BENCHES_MAPPING[bench])
        except KeyError:
            benches.append(bench)
        for (k, v) in results[bench][mode].items():
            dataset[k].append(v)
    # ax.grouped_bar(dataset, tick_labels=benches)
    bottom = [0 for _ in range(len(benches))]
    for (category, ds) in dataset.items():
        ax.bar(benches, ds, label=category, bottom=bottom)
        bottom = [b + v for (b, v) in zip(bottom, ds)]
    ax.set(xlabel="Benchmark", ylabel="Outcome")
    if mode == "off":
        ax.legend(ncols=3, loc="upper left", bbox_to_anchor=(0, 1.2))
    fig.savefig(out, format="pdf", bbox_inches="tight")

results = import_data(sys.argv[1])
pprint.pp(dict(results))
plot(results, sys.argv[2], sys.argv[3])
