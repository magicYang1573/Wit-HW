"""Case-specific fractions of input cycles selected for mutation."""
import csv
from pathlib import Path

RATES = Path(__file__).with_name("mutation_rates.csv")


def read_rates(path=RATES):
    rates = {}
    with path.open(newline="") as f:
        for row in csv.DictReader(f):
            name = row["case"]
            cycles, rate = int(row["cycles"]), float(row["mutate_rate"])
            if name in rates or cycles < 1 or not 0 < rate <= 1:
                raise ValueError(f"{path}: duplicate case or invalid settings for {name}")
            rates[name] = (cycles, rate)
    return rates


def input_cycles(info):
    inputs = Path(info["bug_trigger_input"]).read_text().splitlines()
    if not inputs or any(len(x.split(",")) != len(info["input_signals"]) for x in inputs):
        raise ValueError(f"{info['case_name']}: malformed input")
    return len(inputs)


def case_rate(info, rates, cycles):
    name = info["case_name"]
    expected, rate = rates[name]
    if cycles != expected:
        raise ValueError(f"{name}: expected {expected} cycles, found {cycles}. Review mutation rate.")
    return rate


def positions(cycles, rate):
    return max(1, int(cycles * rate))
