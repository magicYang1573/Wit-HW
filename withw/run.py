from Init_Input_Simulator import Init_Input_Simulator
from Fuzz_Engine import Fuzz_Engine
from Fuzz_Bug_Loc import Fuzz_Bug_Loc
from rates import case_rate, input_cycles, read_rates, positions
import json
import random
import numpy as np
import argparse
import os
import time

def main():

    parser = argparse.ArgumentParser(description='Run Wit-HW')

    parser.add_argument('--data_dir', type=str, default='./example/withw',
                        help='Directory to store generated running data')

    parser.add_argument('--case_info_file', type=str,
                        default="buggy_designs/fsm_16/bug-info-1.json",
                        help='Path to the case info JSON file')

    parser.add_argument('--similarity', type=str, default='merge', choices=['merge', 'paper', 'cov', 'dtw', 'none'],
                        help='Heuristic method to use for similarity')

    parser.add_argument('--diversity', type=str, default='yes',
                        help='Heuristic method to use for diversity')

    parser.add_argument('--iter', type=int, default=100,
                        help='Iteration number')

    parser.add_argument('--mutate_rate', type=float,
                        help='Override mutation_rates.csv (unlisted cases default to 0.3)')

    parser.add_argument('--seed', type=int, help='Seed both Python and NumPy')
    parser.add_argument('--retry-after', type=int, default=0,
                        help='If still without witnesses, mutate failed samples after N trials')
    parser.add_argument('--signal-probability', type=float,
                        help='Independent per-signal mutation probability (Eq. 12)')
    args = parser.parse_args()
    if args.signal_probability is not None and not 0 < args.signal_probability <= 1:
        parser.error('Use a signal probability in (0, 1].')
    if args.retry_after < 0:
        parser.error('Use nonnegative retry-after.')
    with open(args.case_info_file) as f:
        info = json.load(f)
    cycles = input_cycles(info)
    if args.mutate_rate is None:
        rates = read_rates()
        args.mutate_rate = case_rate(info, rates, cycles) if info['case_name'] in rates else 0.3
    if args.iter < 1 or not 0 < args.mutate_rate <= 1:
        parser.error('Use positive iterations and a mutation rate in (0, 1].')
    if args.seed is not None:
        if not 0 <= args.seed < 2**32:
            parser.error('Use an unsigned 32-bit seed.')
        random.seed(args.seed)
        np.random.seed(args.seed)


    print(f"Cycles: {cycles}, mutation rate: {args.mutate_rate}, "
          f"selected cycles: {positions(cycles, args.mutate_rate)}, seed: {args.seed}")
    data_dir = args.data_dir
    os.makedirs(data_dir, exist_ok=True)
    case_info_file = args.case_info_file

    config = {
        'iter': args.iter,
        'retry_after': args.retry_after,
        'signal_probability': args.signal_probability,
        'max_corpus_size': 50,
        'similarity': args.similarity,
        'diversity': args.diversity,
        'mutate_rate': args.mutate_rate,
        'choose_init_seed_rate': 0.2,
        'pos_pri_update_coefficient': 0.1,
        'pos_failed_loss': 5
    }

    start_time = time.time()

    init_sim = Init_Input_Simulator(data_dir, case_info_file)
    init_sim.sim_buggy_and_correct_designs()
    correct_output_path, buggy_output_path, buggy_cov_path, buggy_vcd_path = init_sim.get_init_sim_data()


    fuzz_engine = Fuzz_Engine(data_dir, case_info_file, buggy_cov_path, buggy_vcd_path, config)
    if fuzz_engine.mismatch_count(correct_output_path, buggy_output_path) == 0:
        raise RuntimeError('Input does not trigger a difference between the two designs')
    fuzz_engine.fuzz(config['iter'])

    pass_seeds, failed_seeds = fuzz_engine.get_seeds()

    fuzz_bug_loc = Fuzz_Bug_Loc(data_dir, case_info_file)
    cov_example = fuzz_engine.get_cov_example()
    top_pass_seeds = sorted(pass_seeds, key=lambda seed: seed.fitness, reverse=True)[:10]

    print(f"Witnesses used: {len(top_pass_seeds)}")

    fuzz_bug_loc.cal_suspicious(top_pass_seeds, failed_seeds)
    fuzz_bug_loc.report_suspicious_rank(cov_example)

    fuzz_engine.show_distance()

    end_time = time.time()

    print(f'Wit-HW time: {end_time - start_time:.2f}')

if __name__ == "__main__":
    main()
