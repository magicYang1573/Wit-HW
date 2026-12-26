"""Run the Table II benchmarks from the repository root."""
import argparse
import csv
import json
import os
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from statistics import mean
import subprocess
import sys

from evaluate import evaluate, metrics
from rates import RATES, case_rate, input_cycles, positions, read_rates


GROUPS = {
    "easy": {"alu": 6, "decoder_3_to_8": 6},
    "medium": {"counter": 3, "led_controller": 4, "fsm_16": 4, "arbiter": 3},
    "hard": {"sdram_controller": 3, "sha3": 3, "i2c": 6, "reed_solomon_decoder": 3},
}


def load_cases(rates_path):
    by_name = read_rates(rates_path)
    cases = []
    for group, designs in GROUPS.items():
        for design, expected in designs.items():
            paths = sorted((Path("buggy_designs") / design).rglob("bug-info-*.json"))
            if len(paths) != expected:
                raise ValueError(f"{design}: expected {expected} cases, got {len(paths)}")
            for path in paths:
                info = json.loads(path.read_text())
                name = info["case_name"]
                if name not in by_name or Path(name).name != name or name in ("", ".."):
                    raise ValueError(f"Missing, duplicate or invalid case: {name}")
                cycles = input_cycles(info)
                rate = case_rate(info, by_name, cycles)
                del by_name[name]
                cases.append(dict(case=name, group=group, path=str(path),
                                  cycles=cycles, rate=rate))
    if by_name:
        raise ValueError(f"Unknown cases: {sorted(by_name)}")
    return cases


def run_case(args, case, seed):
    folder = args.output / f"seed-{seed}"
    folder.mkdir(exist_ok=True)
    name = case["case"]
    log = folder / f"{name}.log"
    data = folder / "data"
    command = [sys.executable, "-u", "withw/run.py", "--case_info_file", case["path"],
               "--data_dir", str(data), "--iter", str(args.iter), "--seed", str(seed),
               "--mutate_rate", str(case["rate"]), "--retry-after", str(args.retry_after)]
    if args.paper_distance:
        command.extend(["--similarity", "paper"])
    if args.signal_probability is not None:
        command.extend(["--signal-probability", str(args.signal_probability)])
    with log.open("w") as out:
        print(json.dumps(command), file=out, flush=True)
        subprocess.run(command, stdout=out, stderr=subprocess.STDOUT, check=True,
                       env=dict(os.environ, OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1"))
    info = json.loads(Path(case["path"]).read_text())
    return dict(seed=seed, **case, **evaluate(info, data / name))


def summarize(rows, seeds):
    summary = {}
    for group in [*GROUPS, "overall"]:
        selected = [r for r in rows if group == "overall" or r["group"] == group]
        if not selected:
            continue
        per_seed = {seed: metrics([r for r in selected if r["seed"] == seed]) for seed in seeds}
        average = {k: mean(m[k] for m in per_seed.values()) for k in per_seed[seeds[0]]}
        summary[group] = dict(per_seed=per_seed, mean=average)
    return summary


def main(jobs=1):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("example/experiment"))
    parser.add_argument("--rates", type=Path, default=RATES)
    parser.add_argument("--fixed-rate", type=float, help="Override all case rates for a control")
    parser.add_argument("--seeds", type=int, nargs="+", default=[0, 1, 2])
    parser.add_argument("--cases", nargs="+", help="Only run these case names")
    parser.add_argument("--jobs", type=int, default=jobs)
    parser.add_argument("--iter", type=int, default=100)
    parser.add_argument("--retry-after", type=int, default=25, help="0 disables failed-seed reuse")
    parser.add_argument("--paper-distance", action="store_true", help="Use Eqs. 6 and 9")
    parser.add_argument("--signal-probability", type=float, help="Use Eq. 12 instead of legacy sampling")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    if args.jobs < 1 or args.iter < 1 or args.retry_after < 0:
        parser.error("Invalid jobs, iterations or retry threshold")
    if len(set(args.seeds)) != len(args.seeds) or any(not 0 <= s < 2**32 for s in args.seeds):
        parser.error("Use distinct unsigned 32-bit seeds")
    for value in (args.fixed_rate, args.signal_probability):
        if value is not None and not 0 < value <= 1:
            parser.error("Rates must be in (0, 1]")
    cases = load_cases(args.rates)
    if args.cases:
        unknown = set(args.cases) - {c["case"] for c in cases}
        if unknown:
            parser.error(f"Unknown cases: {sorted(unknown)}")
        cases = [c for c in cases if c["case"] in args.cases]
    for c in cases:
        if args.fixed_rate is not None:
            c["rate"] = args.fixed_rate
        c["positions"] = positions(c["cycles"], c["rate"])
    if args.dry_run:
        print(json.dumps(cases, indent=2))
        return

    if args.output.exists():
        parser.error(f"Choose a new output directory. {args.output} already exists.")
    args.output.mkdir(parents=True)
    version = subprocess.check_output(["verilator", "--version"], text=True).strip()
    import fastdtw
    import numpy
    config = dict(options=vars(args), python=sys.version, verilator=version, plan=cases,
                  numpy=numpy.__version__, dtw_backend=fastdtw.fastdtw.__module__)
    (args.output / "plan.json").write_text(json.dumps(config, default=str, indent=2) + "\n")
    rows, errors = [], []
    with ThreadPoolExecutor(args.jobs) as pool:
        futures = {pool.submit(run_case, args, c, seed): (seed, c["case"])
                   for c in sorted(cases, key=lambda c: -c["cycles"]) for seed in args.seeds}
        for future in as_completed(futures):
            seed, name = futures[future]
            try:
                row = future.result()
                rows.append(row)
                print(seed, name, row["rank"], flush=True)
            except Exception as exc:
                errors.append(f"seed-{seed}/{name}.log: {exc}")
    if rows:
        with (args.output / "results.csv").open("w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=rows[0], lineterminator="\n")
            writer.writeheader()
            writer.writerows(sorted(rows, key=lambda r: (r["seed"], r["case"])))
    if errors:
        (args.output / "errors.txt").write_text("\n".join(errors) + "\n")
        raise SystemExit(f"{len(errors)} failures, see {args.output}/errors.txt")
    summary = summarize(rows, args.seeds)
    (args.output / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary["overall"], indent=2))


if __name__ == "__main__":
    main()
