# ORANSim TNSM reproduction

This repository contains the experimental evidence for *Auditing Fixed-Cell Replay for 5G NR Handover Policy Selection*.

Download the [versioned reproduction bundle](https://github.com/Jupiter-Plantagenet/ORANSim-TNSM-Reproduction/releases/tag/v1.0.2), extract it, and follow the included README. The offline verifier requires Python 3.10 or newer.

```bash
unzip ORANSim-TNSM-reproduction.zip -d oransim-reproduction
cd oransim-reproduction
python3 verify.py
```

The bundle organizes the frozen inputs, native traces, and analysis code around three questions.

1. When does fixed-cell replay preserve the native policy choice?
2. How sensitive are the reference rankings and replay failures to run numbers, geometry, and impairment timing?
3. How many native acquisitions can referral and verification save at a given regret tolerance?

The top-level verifier checks the archives and recomputes results from recorded traces. The component READMEs also document fresh native runs and report regeneration with the pinned simulator sources. Release downloads include a SHA-256 checksum file.

## Manuscript tables

The bundle regenerates [Table III](publication/timing-results.tex) and the [held-out screening results](publication/results.tex) from the archived inputs. The timing table names the nominal, cell 1 low-power, cell 2 low-power, and high-load scenarios. The original identifiers remain in JSON and LaTeX comments. The screening fragment requires `timing-results.tex` at compile time.

From this repository, run the publication regression check against the downloaded release ZIP.

```bash
python3 tests/verify_publication.py /path/to/ORANSim-TNSM-reproduction.zip --repository .
```

The calibration compared 216 candidate settings using 66 native simulation cases across three equally weighted experiment families. The families contain 48 constant-power cases, 10 power-window cases, and eight target-power bracket cases.

The reusable Python library and policy-audit tutorial are in [ORANSim v0.1.1](https://github.com/Jupiter-Plantagenet/ORANSim/tree/v0.1.1).
