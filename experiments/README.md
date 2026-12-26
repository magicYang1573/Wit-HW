# Table II reproduction

We ran the 41 cases in Tables I and II of [Wit-HW](https://arxiv.org/pdf/2508.14414) with Verilator 5.027 devel (8db9c1d), Python 3.12.11, NumPy 1.26.4 and the compiled FastDTW 0.3.4 extension. The pure Python backend can change the runtime and alignment. Each seed runs all cases with 100 mutations. These are means of counts out of 41. Lower MAR is better.

## Evaluation on seeds 101, 102 and 103

| Setting | Top-1 | Top-5 | Top-10 | Top-20 | MAR | No witnesses |
|---|---:|---:|---:|---:|---:|---:|
| Fixed 0.20 | 15.67 | 29.33 | 32.00 | 34.33 | 18.56 | 0.67 |
| Per case | 15.33 | 29.33 | 32.00 | 34.33 | 18.55 | 0.67 |
| Fixed 0.20 with Eqs. 6, 9, 12 | 15.67 | 27.33 | 31.67 | 34.33 | 18.49 | 1.00 |
| Per case with Eqs. 6, 9, 12 | 15.67 | 27.67 | 31.67 | 34.33 | 18.46 | 1.00 |
| Paper Table II | 20 | 30 | 36 | 36 | 16.90 | — |

[Per-case results](results.csv) include all four settings and all three seeds. The run names in table order are `control`, `smooth`, `paper_fixed` and `paper`.

The final schedule changes the integer mutation count for 6 of 41 inputs compared with 0.20. With the original signal sampler, Top-5 and Top-10 are unchanged on average. Top-1 falls by one hit across three repeats and the MAR change is below 0.01. The two long Reed-Solomon cases alone account for more than half of the total rank in each repeat. The rate change does not establish an improvement over the control.

## Calibration

We used seed 42 for exploratory runs, including a rate sweep on selected cases. We then compared a [first schedule](pilot_rates.csv) with fixed rates on seeds 0, 1 and 2. We smoothed the schedule before running the evaluation above. These pilot results are separate from the evaluation. The same designs occur in both sets. The comparison measures sensitivity to random seeds.

| Setting | Top-1 | Top-5 | Top-10 | Top-20 | MAR | No witnesses |
|---|---:|---:|---:|---:|---:|---:|
| Fixed 0.20, retry off | 15.67 | 26.67 | 32.00 | 34.67 | 18.42 | 3.67 |
| Fixed 0.20 | 16.00 | 27.67 | 32.00 | 34.33 | 18.40 | 1.33 |
| First schedule | 15.00 | 27.33 | 31.67 | 34.00 | 18.89 | 1.33 |
| First schedule with Eqs. 6, 9, 12 | 15.33 | 28.00 | 31.67 | 34.67 | 18.25 | 1.00 |

## Scoring

The repository supplies ranked Verilator coverpoints and RTL comments. It does not include the paper's evaluation script. We match each `//buggy` annotation to the same RTL filename and the Verilator `S` line ranges, falling back to `l` when ranges are absent. The two deleted assignments have no executable lines. We map counter-3 line 39 to the enclosing branch at 38 and i2c-1 line 404 to the block at 402. The evaluator alone reads these annotations.

We use the highest-scoring matching point and the average position of all points tied at its score. A zero-score match is flagged as uncovered and excluded from all Top-k counts. For MAR we retain its tied position in the repository's full ranking. In decoder_3_to_8_4 the marked case item at line 22 repeats the preceding selector. Its coverpoint is never hit by the initial failure. This is one reason exact agreement with the published metrics is uncertain.

Runs with no passing witnesses still use the initial failure for ranking. They remain in all denominators and are flagged in the CSV. The paper reports statement localization, so the coverpoint mapping and this fallback should be checked against the original evaluation procedure before treating the numbers as directly equivalent.

## Repeating the comparison

Run the two commands in the root README and repeat both with `--paper-distance --signal-probability 0.5` and fresh output directories. The two modes retain FastDTW and the original seed corpus limit. They share the same retry rule. Each pair isolates the effect of the cycle rates within its mode.
