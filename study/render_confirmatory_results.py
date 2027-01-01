"""Render the frozen screening results for the manuscript from score reports."""

import argparse
from hashlib import sha256
import json
from pathlib import Path

METHOD_NAMES = {
    "screen_stall": "Persistent-loss screen",
    "screen_stall_zero_delay": "Persistent-loss screen, zero delay",
    "screen": "Two-model screen",
    "screen_zero_delay": "Two-model screen, zero delay",
    "stay_guard": "Stay and refer",
    "power_heuristic": "Power-window heuristic",
    "schedule_heuristic": "Schedule heuristic",
    "fixed_interruption": "Fixed interruption",
    "frozen_lte": "Frozen LTE queue",
    "trace_replay": "Fixed-cell trace replay",
    "native_only": "Full native sweep",
}
SOURCE_IMPAIRMENT_CASE = "degraded_source-3208"


def get_methods(report):
    for name, title in METHOD_NAMES.items():
        if name not in report["methods"]:
            raise ValueError(f"required frozen method missing: {name}")
        if name == "schedule_heuristic":
            values = report["methods"]
            if values[name]["groups"] == values["power_heuristic"]["groups"]:
                continue
        yield name, title, report["methods"][name]["overall"]


def compare_accepted_decisions(score, uncertainty):
    methods = score["methods"]
    baseline = {row["group"]: row for row in methods["power_heuristic"]["groups"]}
    paired = [(row, baseline[row["group"]]) for row in methods["screen_stall"]["groups"]
              if row["regret_windows"] is not None]
    shared = [(a, b) for a, b in paired if not a["reasons"] and not b["reasons"]]
    different = [(a, b) for a, b in shared if a["policy"] != b["policy"]]
    if [a["group"] for a, _ in different] != [SOURCE_IMPAIRMENT_CASE]:
        raise ValueError("the archived policy disagreement differs from the documented case")
    selected_screen, selected_heuristic = different[0]
    stats = uncertainty["group_uncertainty"]
    screen = methods["screen_stall"]["overall"]
    heuristic = methods["power_heuristic"]["overall"]
    replay = methods["trace_replay"]["overall"]
    if (len(shared) != screen["accepted_count"] or len(shared) != heuristic["accepted_count"]
            or replay["accepted_count"] != replay["group_count"]
            or selected_screen["regret_windows"] or selected_heuristic["regret_windows"]
            or any(m["accepted_count_with_regret_over_one_window"] for m in (screen, heuristic, replay))):
        raise ValueError("the archived decisions do not support the documented coverage and regret findings")

    coverage = 100 * screen["accepted_fraction_of_registered_groups"]
    lower, upper = stats["screen_stall"]["coverage"]["percentile_interval_95"]
    risk = {m: stats[m]["conditional_large_regret_fraction"]["stratified_upper_95_at_observed_mix"]
            for m in ("screen_stall", "power_heuristic", "trace_replay")}
    if risk["screen_stall"] != risk["power_heuristic"]:
        raise ValueError("the two documented methods no longer have a common exceedance bound")
    return [
        f"The persistent-loss screen and power-window heuristic accepted the same {len(shared)} groups, "
        rf"giving {coverage:.1f}\% coverage with a stratified group-bootstrap interval of {lower * 100:.1f}\% to {upper * 100:.1f}\%. "
        "Neither exceeded tolerance among those choices. Their conservative one-sided exceedance bound was "
        rf"{risk['screen_stall'] * 100:.1f}\% at the observed accepted-family mixture, so the zero observed events do not establish a 10\% population-risk bound.",
        "",
        f"% Held-out policy disagreement: {SOURCE_IMPAIRMENT_CASE}.",
        r"The methods differed in policy choice only in the case with cell 1 reduced to $-29$\,dBm and a 12-ms packet-offer interval, "
        f"where the screen chose {selected_screen['policy']} and the heuristic chose {selected_heuristic['policy']}. "
        "Both choices had zero native regret. Thus, this cohort provides no evidence that the screen improved "
        f"selection over the input-only heuristic. Fixed-cell replay accepted all {replay['accepted_count']} groups "
        rf"without an observed exceedance, although its conservative bound was {risk['trace_replay'] * 100:.1f}\%. "
        "The comparison of absolute prediction error and individual disagreements below explains why coverage and decision regret must be considered together.",
        "",
    ]


def render(score, uncertainty):
    if (score["split"] != "reserved" or uncertainty["split"] != "reserved"
            or score["manifest_sha256"] != uncertainty["scenario_manifest_sha256"]):
        raise ValueError("expected matching frozen reserved reports")
    invalid = len(score["invalid_groups"])
    methods = list(get_methods(score))
    if {m["group_count"] for _, _, m in methods} != {64}:
        raise ValueError("the reserved study must report all 64 groups")
    out = [
        r"\subsection{Screening outcomes}",
        f"The frozen comparison included 64 registered groups, with {invalid} groups with invalid 5G-LENA runs.",
        r"Table~\ref{tab:heldout} reports accepted groups against all registered groups and native regret among accepted groups.",
        r"The exceedance count uses the predeclared tolerance of one deadline-deficit window.",
        "The full native sweep evaluates every valid group directly and has zero selection regret by definition.",
        r"\begin{table*}[!t]", r"\centering",
        r"\caption{Held-out coverage and native selection regret over 64 registered groups.}",
        r"\label{tab:heldout}",
        r"\begin{tabular}{lrrrr}",
        r"\toprule",
        r"Method & Accepted & Coverage (\%) & Mean regret (windows) & Exceedances \\",
        r"\midrule",
    ]
    for method, title, metric in methods:
        if method == "native_only":
            out.append(f"{title} & --- & --- & --- & --- " + r"\\")
            continue
        n = metric["accepted_count"]
        coverage = 100 * metric["accepted_fraction_of_registered_groups"]
        mean = metric["accepted_regret_mean_windows"]
        average = f"{mean:.2f}" if mean is not None else "---"
        failed = metric["accepted_count_with_regret_over_one_window"]
        count = f"{failed}/{n}" if n else "---"
        out.append(f"{title} & {n} & {coverage:.1f} & {average} & {count} " + r"\\")
    out.extend((r"\bottomrule", r"\end{tabular}", r"\end{table*}"))

    out.extend(compare_accepted_decisions(score, uncertainty))
    out.append(
        r"\IfFileExists{timing-results.tex}{\input{timing-results.tex}}"
        r"{\par\noindent\textbf{Timing status.} Optimized serial cost comparison pending.}"
    )
    return "\n".join(out) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--score", type=Path, required=True)
    parser.add_argument("--uncertainty", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    score, uncertainty = (path.read_bytes() for path in (args.score, args.uncertainty))
    args.output.write_text(
        f"% Generated from score {sha256(score).hexdigest()} and uncertainty {sha256(uncertainty).hexdigest()}\n"
        + render(json.loads(score), json.loads(uncertainty))
    )


if __name__ == "__main__":
    main()
