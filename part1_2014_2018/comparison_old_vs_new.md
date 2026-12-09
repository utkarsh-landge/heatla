# Part 1 (train outside LA, test on LA): 2008-2018 vs 2014-2018 labels

Old numbers: `results/member1/ces40_fixed/metrics_by_level.csv` (la_holdout, all_level, level 4) and `results/siting_decision_check.csv` (153 centers, 2 mi, K = 20). New numbers: this folder.

**Not a pure label swap.** The old Part 1 trained on all four heat levels pooled (heat level as a feature; random forest and gradient boosting unweighted) and was scored on the 287 level-4 LA rows. The new run, following Setup 4, trains on level-4 rows only with population weights for all three models. The old siting used Part 2's augmented-Poisson out-of-fold predictions and the 2008-2018 label; the new siting uses the Part 1 transfer predictions and the 2014-2018 label.

## Rate target (excess ER visits per 10,000), 287 LA ZIPs

| Metric | 2008-2018 | 2014-2018 |
|---|---|---|
| Poisson Spearman | 0.730 | 0.744 |
| Poisson R² | 0.349 | 0.043 |
| Poisson top-10% recall | 0.345 | 0.483 |
| Random forest Spearman | 0.688 | 0.781 |
| Random forest R² | -0.483 | 0.107 |
| Random forest top-10% recall | 0.138 | 0.448 |
| Gradient boosting Spearman | 0.683 | 0.746 |
| Gradient boosting R² | -0.291 | 0.116 |
| Gradient boosting top-10% recall | 0.241 | 0.483 |

## Siting at K = 20 (153 centers, 2-mile radius), % of real burden covered

| Method | 2008-2018 | 2014-2018 |
|---|---|---|
| Model predictions (Poisson) | 35.2% | 36.3% |
| True UCLA label (best case) | 35.7% | 36.4% |
| Population | 33.9% | 35.4% |
| Random (mean of 100) | 17.9% | 19.1% |

## 2014-2018 count target (excess ER visits), 287 LA ZIPs

No 2008-2018 count metrics exist in the repo for Part 1, so this table is new-only.

| Model | R² | MAE | Spearman | Top-10% found |
|---|---|---|---|---|
| Poisson | 0.899 | 3.388 | 0.965 | 23/29 |
| Random forest | 0.925 | 3.323 | 0.971 | 24/29 |
| Gradient boosting | 0.927 | 3.335 | 0.967 | 23/29 |
| Poisson without ER inputs | 0.889 | 3.943 | 0.949 | 23/29 |
| Population only (baseline) | 0.837 | 5.166 | 0.912 | 22/29 |
