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

def plot(inf, out):
    with open(inf) as fp:
        results = json.load(fp)
    fig, ax = plt.subplots()
    bottom = [0, 0]
    for idx in INDICES:
        ax.bar(["Unencoded", "AN-Encoded"], [results["off"][idx], results["an"][idx]], label=err_to_str(idx), bottom=bottom)
        bottom[0] += results["off"][idx]
        bottom[1] += results["an"][idx]
    ax.legend(ncols=3, loc="upper left", bbox_to_anchor=(0, 1.2))
    fig.savefig(out, format="pdf", bbox_inches="tight")

if sys.argv[1] == "measure":
    measure(sys.argv[2])
elif sys.argv[1] == "plot":
    plot(sys.argv[2], sys.argv[3])
else:
    print("Unknown command")
