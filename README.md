# ORANSim TNSM reproduction

This repository contains the experimental evidence for *Auditing Fixed-Cell Replay for 5G NR Handover Policy Selection*.

Download the [versioned reproduction bundle](https://github.com/Jupiter-Plantagenet/ORANSim-TNSM-Reproduction/releases/tag/v1.0.0), extract it, and follow the included README. The offline verifier requires Python 3.10 or newer.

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

The reusable Python library and policy-audit tutorial are in [ORANSim v0.1.1](https://github.com/Jupiter-Plantagenet/ORANSim/tree/v0.1.1).
