import matplotlib.pyplot as plt
import csv
import sys
from collections import defaultdict

BENCHES_MAPPING = {"fib": "A", "qsort": "B", "bub": "C", "crc32": "D", "primes": "E"}
# EXCLUDED_BENCHES = ["bubfull", "fib", "bub", "primes"]
EXCLUDED_BENCHES = ["bubfull", "crc32", "qsort"]

def import_data(path):
    results = defaultdict(lambda: {"off": [], "an": []})
    with open(path) as fp:
        reader = csv.DictReader(fp)
        for row in reader:
            if row["kind"] == "sample" and row["bench"] not in EXCLUDED_BENCHES:
                results[row["bench"]][row["mode"]].append(int(row["ns"]))
    return results

def plot(results, out):
    fig, ax = plt.subplots()
    for bench in [b for b in BENCHES_MAPPING.keys() if b not in EXCLUDED_BENCHES]:
    # for (bench, values) in results.items():
        values = results[bench]
        try:
            name = BENCHES_MAPPING[bench]
            time_off = sum(values["off"])/len(values["off"])
            time_an = sum(values["an"])/len(values["an"])
            print(f"Slowdown {name}: {time_an / time_off}X")
            ax.bar([f"{name}", f"{name} (AN)"], [time_off / 1000000000, time_an / 1000000000])
        except:
            pass
    ax.set(xlabel="Benchmark", ylabel="Execution time (s)")
    fig.savefig(out, format="pdf")

results = import_data(sys.argv[1])
print(results)
plot(results, sys.argv[2])
