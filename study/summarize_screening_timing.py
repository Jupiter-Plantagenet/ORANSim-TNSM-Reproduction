"""Summarize paired timing records without treating repetitions as scenario groups."""

import argparse
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path
from statistics import median

METHODS = {
    "screen": "Persistent-loss screen",
    "power_heuristic": "Power-window heuristic",
    "fixed_cell_replay": "Fixed-cell replay",
}
SCENARIOS = {
    "development-51": "Nominal",
    "development-53": "Cell 1 low power",
    "development-55": "Cell 2 low power",
    "development-58": "High load",
}


def summarize(benchmark):
    by_group = defaultdict(list)
    for row in benchmark["records"]:
        by_group[row["group"]].append(row)
    repeats = benchmark["repeats"]
    if (len(by_group) != 4
            or any({r["repetition"] for r in items} != set(range(1, repeats + 1))
                   or len(items) != repeats for items in by_group.values())):
        raise ValueError("expected the four registered timing groups and complete repeats")

    groups = {}
    for name, records in by_group.items():
        basis = median(row["all_native_seconds"] for row in records)
        methods = {}
        for method in METHODS:
            field = ("fixed_cell_replay_seconds" if method == "fixed_cell_replay"
                     else f"{method}_seconds_with_referral")
            times = [row[field] for row in records]
            ratios = [row["all_native_seconds"] / row[field] for row in records]
            if method == "fixed_cell_replay":
                decisions = {row["replay_referred"] for row in records}
            else:
                decisions = {bool(row["reduced"][method]["reasons"]) for row in records}
            if len(decisions) != 1:
                raise ValueError(f"inconsistent repeated decisions for {name} {method}")
            methods[method] = {
                "median_seconds_including_referral": median(times),
                "paired_median_speed_ratio": median(ratios),
                "referred": decisions.pop(),
            }
        groups[name] = {"full_native_median_seconds": basis, "methods": methods}
    return {
        "groups": groups,
        "group_median_speed_ratio": {
            method: median(r["methods"][method]["paired_median_speed_ratio"] for r in groups.values())
            for method in METHODS
        },
        "total_group_median_cost_ratio": {
            method: (sum(r["full_native_median_seconds"] for r in groups.values())
                     / sum(r["methods"][method]["median_seconds_including_referral"]
                           for r in groups.values()))
            for method in METHODS
        },
        "replay_setup_seconds": benchmark["replay_setup_seconds"],
    }


def tex(summary, digest):
    groups = summary["groups"]
    if groups.keys() != SCENARIOS.keys():
        raise ValueError("expected publication labels for the four registered timing groups")
    mapping = "; ".join(f"{label} = {name}" for name, label in SCENARIOS.items())
    lines = [
        f"% Generated from optimized serial timing SHA-256 {digest}",
        f"% Benchmark mapping: {mapping}.",
        r"\subsection{Optimized end-to-end cost}",
        r"We timed the four prespecified development scenarios with three serial repetitions per group. "
        r"Nominal uses 30\,dBm and a 10-ms packet-offer interval. Cell 1 low power reduces cell 1 to "
        r"$-26$\,dBm, and Cell 2 low power reduces cell 2 to $-35$\,dBm. Both use the same 10-ms "
        r"packet-offer interval. High load uses nominal power and a 3-ms packet-offer interval. "
        r"Table~\ref{tab:runtime} reports median wall times including trace acquisition and full native fallback on referral.",
        r"\begin{table}[!tbp]", r"\centering",
        r"\caption{Median wall time (seconds) by benchmark scenario.}", r"\label{tab:runtime}",
        r"\begin{tabular}{lrrrr}", r"\toprule",
        r"Scenario & Native & Screen & Heuristic & Replay \\", r"\midrule",
    ]
    for name, label in SCENARIOS.items():
        group = groups[name]
        fields = [f"{group['full_native_median_seconds']:.2f}"]
        fields.extend(
            f"{group['methods'][method]['median_seconds_including_referral']:.3g}"
            for method in METHODS
        )
        lines.append(" & ".join([label, *fields]) + r" \\")
    lines.extend((r"\bottomrule", r"\end{tabular}", r"\end{table}"))
    ratios = summary["total_group_median_cost_ratio"]
    ratios_text = ", ".join(f"{ratio:.2f}" for ratio in ratios.values())
    note = (
        "Relative to summed native scenario medians, the full-native-to-method time "
        f"ratios were {ratios_text} for the screen, the power-window heuristic, and fixed-cell "
        "replay, respectively."
    )
    high_load = groups["development-58"]
    if (high_load["methods"]["screen"]["median_seconds_including_referral"]
            > high_load["full_native_median_seconds"] and ratios["screen"] > 1):
        note += " The screen took longer than the native sweep under high load, despite its lower summed time across the four scenarios."
    lines.append(note + " These measurements support a within-host comparison.")
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--benchmark", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--tex", type=Path)
    args = parser.parse_args()
    data = args.benchmark.read_bytes()
    digest = sha256(data).hexdigest()
    benchmark = json.loads(data)
    result = {"benchmark_sha256": digest, **summarize(benchmark)}
    args.output.write_text(json.dumps(result, indent=2) + "\n")
    if args.tex:
        args.tex.write_text(tex(result, digest))


if __name__ == "__main__":
    main()
