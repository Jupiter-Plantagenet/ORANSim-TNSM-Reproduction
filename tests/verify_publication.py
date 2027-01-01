"""Check generated manuscript tables against the frozen screening evidence."""

import argparse
from collections import Counter
from io import BytesIO
import json
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile


SCENARIOS = (
    ("development-51", "Nominal", 10, None, None),
    ("development-53", "Cell 1 low power", 10, "cell-1", -26),
    ("development-55", "Cell 2 low power", 10, "cell-2", -35),
    ("development-58", "High load", 3, None, None),
)
NON_PUBLICATION_TEXT = re.compile(
    r"\b(?:pending|todo|fixme|tbd|placeholder|original\s+screen|development-\d+|"
    r"degraded\\?_(?:source|target)-\d+|(?:nominal|overload)-\d+)\b", re.IGNORECASE,
)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def model_inputs(archive, path):
    return json.loads(archive.read(path))


def visible_latex(source):
    return re.sub(r"(?<!\\)%[^\n]*", "", source)


def check_publication_language(timing, results):
    for name, source in (("timing-results.tex", timing), ("results.tex", results)):
        match = NON_PUBLICATION_TEXT.search(visible_latex(source))
        require(match is None, f"Draft language or internal ID in {name}: {match[0] if match else ''}")
    visible_results = visible_latex(results)
    required = r"\input{timing-results.tex}"
    require(visible_results.count(required) == 1 and required in visible_results.splitlines()
            and r"\IfFileExists{timing-results.tex}" not in visible_results,
            "Screening results must require the timing LaTeX fragment")


def check_scenarios(archive, timing, results):
    data = model_inputs(archive, "study/screening-development-inputs/manifest.json")
    rows = {row["group"]: row for row in data["groups"]}
    visible_timing = visible_latex(timing)
    for group, label, offer_ms, cell, power in SCENARIOS:
        row = rows[group]
        window = row["power_window"] or {}
        setting = row["base_power_dbm"], row["offer_interval_ms"], window.get("cell"), window.get("power_dbm")
        require(setting == (30, offer_ms, cell, power), f"Archived setting differs for {group}")
        require(group in timing and group not in visible_timing and f"{label} & " in visible_timing,
                f"Manuscript labeling differs for {group}")
    for condition in (r"30\,dBm", r"$-26$\,dBm", r"$-35$\,dBm", "10-ms", "3-ms"):
        require(condition in visible_timing, f"Missing benchmark condition {condition}")
    data = model_inputs(archive, "study/screening-reserved-inputs/manifest.json")
    case = next(row for row in data["groups"] if row["group"] == "degraded_source-3208")
    power = case["power_window"]
    require((power["cell"], power["power_dbm"], case["offer_interval_ms"]) == ("cell-1", -29, 12),
            "Archived held-out disagreement setting differs")
    visible_results = visible_latex(results)
    require("% Held-out policy disagreement: degraded_source-3208." in results
            and "degraded" not in visible_results and r"$-29$\,dBm and a 12-ms" in visible_results,
            "Held-out example lacks a publication label and a traceable ID")


def check_fit(archive):
    root = "study/link-service-fit"
    fit = model_inputs(archive, f"{root}/summary.json")
    grid = model_inputs(archive, f"{root}/grid.json")
    family_sources = {
        "constant_power": "development-runs",
        "power_window": "link-stress-run-1",
        "target_bracket": "target-power-bracket",
    }
    counts = Counter()
    for family, folder in family_sources.items():
        records = model_inputs(archive, f"study/{folder}/summary.json")
        if family == "constant_power":
            records = records["cases"]
        require(all("error" not in row for row in records), f"Invalid fit case in {family}")
        counts[family] = len(records)
    require(counts == {"constant_power": 48, "power_window": 10, "target_bracket": 8},
            "Archived calibration family counts differ")
    require(set(fit["inputs_sha256"]) == set(counts) and sum(counts.values()) == fit["input_count"] == 66,
            "Fit does not identify the 66 archived cases")
    require(not fit["invalid"] and len(grid) == fit["candidate_count"] == 216
            and len({json.dumps(row["model"], sort_keys=True) for row in grid}) == 216,
            "Archived grid does not identify 216 distinct settings")


def verify(archive, repository):
    with TemporaryDirectory(prefix="oransim-publication-") as folder:
        scratch = Path(folder)
        names = (
            "study/summarize_screening_timing.py", "study/render_confirmatory_results.py",
            "timing/optimized-serial-records.json", "expected/reserved/score.json",
            "expected/reserved/uncertainty.json",
        )
        for member in names:
            data = archive.read(member)
            (scratch / Path(member).name).write_bytes(data)
            if repository and member.startswith("study/"):
                require((repository / member).read_bytes() == data, f"Repository differs from archive: {member}")
        commands = (
            ("summarize_screening_timing.py", "--benchmark", "optimized-serial-records.json",
             "--output", "timing.json", "--tex", "timing-results.tex"),
            ("render_confirmatory_results.py", "--score", "score.json", "--uncertainty", "uncertainty.json",
             "--output", "results.tex"),
        )
        for argv in commands:
            subprocess.run([sys.executable, *argv], cwd=scratch, check=True)
        require((scratch / "timing.json").read_bytes() == archive.read("timing/summary.json"),
                "Timing JSON differs from the frozen archive")
        for name in ("timing-results.tex", "results.tex"):
            relative = f"publication/{name}"
            generated = (scratch / name).read_bytes()
            require(generated == archive.read(relative), f"Generated LaTeX differs from archive: {name}")
            if repository:
                require(generated == (repository / relative).read_bytes(), f"Generated LaTeX differs from repository: {name}")
        timing = (scratch / "timing-results.tex").read_text()
        results = (scratch / "results.tex").read_text()
        check_publication_language(timing, results)
        check_scenarios(archive, timing, results)
        check_fit(archive)
    print("Timing JSON, publication LaTeX, required timing input, scenario conditions, and calibration counts verified.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--repository", type=Path, help="also compare the checked-in sources and LaTeX")
    args = parser.parse_args()
    with ZipFile(args.archive) as incoming:
        if "manifest.json" not in incoming.namelist():
            verify(incoming, args.repository)
            return
        details = json.loads(incoming.read("manifest.json"))["screening"]
        with ZipFile(BytesIO(incoming.read(details["file"]))) as screening:
            verify(screening, args.repository)


if __name__ == "__main__":
    main()
