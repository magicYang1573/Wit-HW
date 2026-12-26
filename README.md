# Wit-HW: Bug Localization in Hardware Design Code via Witness Test Case Generation

This repository contains the source code for the paper "Wit-HW: Bug Localization in Hardware Design Code via Witness Test Case Generation" (ICCAD'25).

## Overview

Wit-HW is a novel approach for bug localization in hardware design code. It addresses the challenge of identifying bug locations in complex hardware designs by generating targeted witness test cases that help isolate faulty components.

### The Problem
Debugging hardware designs is time-consuming and challenging due to:
- Increasing design complexity
- Limited observability during execution
- Difficulty in creating test cases that trigger specific bugs

### Our Approach
Wit-HW employs a three-stage methodology:
1. **Initial Simulation**: Runs initial test cases to identify behavioral differences between buggy and correct designs
2. **Mutation Engine**: Generates targeted witness test cases that maximize bug-revealing potential
3. **Bug Localization**: Computes suspiciousness scores for design elements using coverage data from witness test cases


<img src="overview.png" alt="Wit-HW Overview" width="50%" height="auto">

## Prerequisites

- Python >= 3.11
- Verilator >= 5.027


## Running the Table II experiments

Install a C++ toolchain and Verilator, then install the Python dependencies in a virtual environment. Use Python 3.11 or 3.12 with the pinned packages. For faster runs, install Cython 0.29.37 and NumPy 1.26.4 before building FastDTW from its .pyx source. The plan records which backend was loaded. Run the commands from the repository root.

```bash
python -m pip install -r requirements.txt
python withw/experiment.py --dry-run
python withw/experiment.py --output example/length --jobs 4 --seeds 101 102 103
python withw/experiment.py --output example/fixed --jobs 4 --seeds 101 102 103 --fixed-rate 0.2
```

[mutation_rates.csv](withw/mutation_rates.csv) lists the 41 inputs and their cycle counts. Each rate selects a fraction of the cycles, with `max(1, int(cycles * rate))` distinct positions sampled by priority. Edit a row or pass a complete CSV with `--rates`. A length mismatch stops the experiment. For example, 6 cycles at 0.08 selects one cycle and 3111 at 0.26 selects 808. Selecting a cycle does not guarantee that a signal changes.

Each run needs a new output directory. The runner saves the plan, per-seed logs and rankings, `results.csv` and `summary.json`. A failed job prevents publication of a partial summary. Use a local disk for the intermediate Verilator files when available. The serial and parallel scripts delegate to this runner.

- Use `--cases alu_1 i2c-2` for a subset or `--seeds 101` for one repeat. The default budget is 100 mutations in addition to the initial simulation. Up to ten passing witnesses are used.
- After 25 trials without a witness the runner samples generated failures with the fewest differing output rows until a witness is found. This is a bounded heuristic inspired by Algorithm 1. It uses the original budget. Pass `--retry-after 0` to disable it.
- Add `--paper-distance --signal-probability 0.5` to both commands to use all coverpoints for normalization, reciprocal fitness on combined distance and independent per-signal sampling (Eqs. 6, 9 and 12). Defaults retain the repository's merged fitness and random signal subset. The cycle rate and per-signal probability are separate.
- Run `python -m unittest discover -s tests` for the configuration, scoring, mutation and retry tests.

See the [reproduction notes](experiments/README.md) for measured results, assumptions and limitations.

### Single case

```bash
python withw/run.py --case_info_file buggy_designs/fsm_16/bug-info-1.json --seed 101 --retry-after 25
```

The single-case entry point reads the same rate table, falls back to 0.3 for an unlisted case and accepts an explicit `--mutate_rate` override. Failed-seed reuse is off by default for single runs.

### Running Tarsel (Baseline)

```bash
python tarsel/run.py
```

### Example Buggy Designs

The `buggy_designs` directory contains several buggy hardware designs. Each design has a corresponding `bug-info-*.json` file that describes the bug.

## Citation

We would appreciate it if you cite our paper when using Wit-HW in your research:

```bibtex
@inproceedings{
  title={Wit-HW: Bug Localization in Hardware Design Code via Witness Test Case Generation},
  author={Ruiyang Ma, Daikang Kuang, Ziqian Liu, Jiaxi Zhang, Ping Fan, Guojie Luo},
  booktitle={2025 International Conference on Computer-Aided Design (ICCAD)},
  year={2025}
}
```
