import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, "withw")
from evaluate import evaluate, matches, metrics, target_lines
from experiment import load_cases, summarize
from rates import RATES, case_rate, positions, read_rates
from Fuzz_Engine import Fuzz_Engine
from Seed import Seed


class ExperimentTests(unittest.TestCase):
    def test_table_i(self):
        cases = load_cases(RATES)
        self.assertEqual(len(cases), 41)
        self.assertEqual(len({c["case"] for c in cases}), 41)
        for case in cases:
            self.assertTrue(target_lines(json.loads(Path(case["path"]).read_text())))
        ordered = sorted((c["cycles"], c["rate"]) for c in cases)
        self.assertEqual(sorted(r for _, r in ordered), [r for _, r in ordered])
        self.assertEqual(positions(3, 0.05), 1)
        self.assertEqual(positions(3111, 0.26), 808)

    def test_invalid_config(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "rates.csv"
            for bad in ("abc,6,0", "abc,6,nan", "abc,6,1.1", "abc,6,.2\nabc,6,.3"):
                path.write_text("case,cycles,mutate_rate\n" + bad)
                with self.assertRaises(ValueError):
                    read_rates(path)
        with self.assertRaises(ValueError):
            case_rate({"case_name": "abc"}, {"abc": (6, .2)}, 7)

    def test_coverpoint_ranges_and_ties(self):
        fields = {"f": "a.v", "S": "2,4-7", "l": "2"}
        self.assertTrue(matches(fields, "a.v", [5]))
        self.assertFalse(matches(fields, "b.v", [5]))
        self.assertFalse(matches(fields, "a.v", [3]))
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder / "a.v").write_text("//buggy\n// buggy\n")
            (folder / "distance.txt").write_text("0,1,1\n" * 13)
            (folder / "result.txt").write_text(
                "Rank 1 (Suspicious: 1.0): Branch: |f: b.v |l: 1\n"
                "Rank 2 (Suspicious: 0.5): Branch: |f: a.v |l: 2\n"
                "Rank 3 (Suspicious: 0.5): Branch: |f: a.v |l: 3\n"
                "Rank 4 (Suspicious: 0): Branch: |f: a.v |l: 1\n")
            row = evaluate({"case_name": "a", "buggy_design": str(folder / "a.v")}, folder)
            self.assertEqual((row["rank"], row["witnesses"]), (2.5, 10))
            self.assertEqual(metrics([dict(row, covered=False)])["top5"], 0)
            rows = [dict(row, seed=i, group="easy", rank=i+1) for i in (0, 1)]
            self.assertEqual(summarize(rows, [0, 1])["overall"]["mean"]["top1"], .5)

    def test_mutation_and_fitness(self):
        seed = Seed(input_signals=[("bus", 2)], sequential_flag=False)
        seed.value = [0] * 5
        child = seed.copy_for_mutation()
        selected = child.mutate_with_pri(.4, [1] * 5, 1.0)
        self.assertEqual(len(set(selected)), 2)
        self.assertEqual(seed.value, [0] * 5)
        self.assertTrue(all(0 <= v < 4 for v in child.value))
        child.branch_hit_total, seed.branch_hit_total = [3, 4, 0], [0, 0, 0]
        child.cal_fitness(seed, "paper")
        self.assertAlmostEqual(child.fitness, 1 / (1 + 5 / 3))

    def test_retry_uses_fewest_output_mismatches(self):
        engine = Fuzz_Engine.__new__(Fuzz_Engine)
        engine.pass_seeds = []
        engine.failed_seeds = [Seed(), Seed(), Seed()]
        for i, seed in enumerate(engine.failed_seeds):
            seed.input_signals, seed.value, seed.mismatches = [("bus", 2)], [i], 3 - i
        engine.init_bug_trigger_seed = engine.failed_seeds[0]
        engine.mutate_rate, engine.mut_pos_pri, engine.signal_probability = 1, [1], 0
        engine.retry_after = 2
        engine.input_total_cnt = 1
        self.assertEqual(engine.generate_new_seed()[0].value, [0])
        engine.input_total_cnt = 2
        self.assertEqual(engine.generate_new_seed()[0].value, [2])
