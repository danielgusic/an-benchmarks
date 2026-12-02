import matplotlib.pyplot as plt
import csv
import sys
from collections import defaultdict

# EXCLUDED_TESTSETS = ["star"]
EXCLUDED_TESTSETS = ["main", "orm", "fp"]

def import_data(path):
    results = defaultdict(lambda: {f"{st}.{conf}": {"time": [], "rss": []} for st in ["mem", "disk"] for conf in ["native.off", "softfloat.off", "softfloat.an"]})
    with open(path) as fp:
        reader = csv.DictReader(fp)
        for row in reader:
            test = row["testset"]
            if test in EXCLUDED_TESTSETS:
                continue
            config = f"{row['storage']}.{row['config']}"
            results[test][config]["time"].append(float(row["total_s"]))
            results[test][config]["rss"].append(int(row["peak_rss_kb"]))
    return results

def conf_to_readable(conf):
    parts = conf.split(".")
    st = "Memory" if parts[0] == "mem" else "Disk"
    fp = "Native" if parts[1] == "native" else "Softfloat"
    enc = "Encoded" if parts[2] == "an" else "Unencoded"
    return f"{st} / {fp} / {enc}"

def plot(results, out):
    fig, ax = plt.subplots()
    tests = []
    dataset = {conf_to_readable(f"{st}.{conf}"): [] for st in ["mem", "disk"] for conf in ["native.off", "softfloat.off", "softfloat.an"]}
    for (test, values) in results.items():
        print("---")
        print(test, values)
        tests.append(test)
        for conf in values.keys():
            vals = values[conf]["time"]
            dataset[conf_to_readable(conf)].append(sum(vals) / len(vals))
    ax.grouped_bar(dataset, tick_labels=tests)
    ax.set(xlabel="Benchmark", ylabel="Execution time (s)")
    # ax.legend()
    fig.savefig(out, format="pdf")

results = import_data(sys.argv[1])
print(results)
plot(results, sys.argv[2])
