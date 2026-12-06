# Claude vs real reverts: labels_2026-12-06.csv

Produced by `python ai/score_labels.py --labels ai\labels\labels_2026-12-06.csv --truth <edit_truth export>`.

| item | value |
|---|---|
| labeled rows | 100 |
| rows without truth (not in export) | 19 |
| rows dropped for leak | 0 |
| scored rows | 81 |
| truly reverted (by someone else) | 24 (29.6%) |
| diffs used | 79 |

| Claude label | edits |
|---|---|
| good_faith | 55 |
| unclear | 14 |
| vandalism | 12 |

| predictor | n | TP | FP | FN | TN | precision | recall | F1 | accuracy |
|---|---|---|---|---|---|---|---|---|---|
| Claude (unclear = good faith) | 81 | 12 | 0 | 12 | 57 | 1.000 | 0.500 | 0.667 | 0.852 |
| Claude (unclear dropped) | 67 | 12 | 0 | 5 | 50 | 1.000 | 0.706 | 0.828 | 0.925 |
| baseline: temporary account | 81 | 20 | 36 | 4 | 21 | 0.357 | 0.833 | 0.500 | 0.506 |
| baseline: removed >= 200 bytes | 81 | 5 | 10 | 19 | 47 | 0.333 | 0.208 | 0.256 | 0.642 |
| baseline: temporary or < 10 edits | 81 | 23 | 36 | 1 | 21 | 0.390 | 0.958 | 0.554 | 0.543 |

ROC AUC of Claude's p_vandalism vs was_reverted: 0.920

Caveat: was_reverted is a proxy. Some reverted edits are good-faith (policy, sourcing) and some vandalism is never reverted inside the collected window, so neither precision nor recall can reach 1 even for a perfect labeler. The baselines face the same proxy.
