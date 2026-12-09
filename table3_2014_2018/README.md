# Table 3 rerun with UCLA 2014-2018 labels

Question from the team (2026-12-08): why do the statewide cross-validation and the
heat-level transfer results (final report Table 3) still use the 2008-2018 labels while
the rest of the paper uses 2014-2018?

There was no methodological reason. The statewide pipeline was built on 2008-2018
before the switch and was never rerun. The UCLA `zip_ER` layer has 2014-2018 values
for every California ZIP and all four heat levels (3,372 rows per period and level,
the same coverage as 2008-2018), so this folder reruns Table 3 on them.

Nothing outside this folder is modified. The published run stays in
`results/member1/ces40_fixed/`.

## What changes and what does not

- Input: `data/processed/model_table_ca_ces40_fixed.csv`, the exact table of the
  published run (sha256 `ac154a59...`, rebuilt with
  `scripts/build_member1_ces_tables.py`; that script then stops at the CES 3.0 step
  because `data/raw/ces30/` is not on disk, which does not affect this table).
- Only the label columns are replaced: `years`, `excess_er_rate_per_10k`,
  `excess_er_number`, `n_heat_days`, matched on (zip, heat level). Features,
  population (identical in both periods for all 6,744 rows), rows, models, seed and
  folds are unchanged. No value is imputed: every row has a 2014-2018 label.
- Models: `scripts/run_member1_statewide.py`, unchanged. Its `config.json` field
  `label_years` is hard-coded to "2008-2018"; for the runs here the label years are
  given by the folder name and `build_check.json`.

## Reproduction check

Rerunning the published 2008-2018 configuration today reproduces all 70 rows of
`results/member1/ces40_fixed/metrics_by_level.csv` exactly (max difference 0).
The 2014-2018 LA level-4, level-specific Poisson result (R2 0.043, rho 0.744) matches
the earlier Part 1 rerun in `part1_2014_2018/`.

## Population >= 1,000 sensitivity

The 2014-2018 labels contain extreme rates in tiny ZIPs (92415, population 12: 941.7
per 10,000; 92385, population 17: 290.1; 96017, population 13: 178.5). The largest
2008-2018 label is 55.5. These rows distort training, not only scoring, so the
`*_pop1000` runs drop ZIPs with population below 1,000 from training and testing
(1,407 ZIPs statewide, 276 in LA), for both periods so they stay comparable. Folds are
recomputed on the remaining ZIPs, so these runs are a sensitivity check, not a
drop-in replacement for the published table.

## Results (all-level models, R2 / Spearman rho; full tables with MAE in `table3_comparison.md`)

| Test rows | Labels | ZIPs | Poisson | Random forest | Gradient boosting |
|---|---|---|---|---|---|
| CA, all levels | 2008-2018 | all (published) | 0.525 / 0.871 | 0.629 / 0.900 | 0.665 / 0.888 |
| CA, all levels | 2014-2018 | all | 0.044 / 0.851 | -0.119 / 0.877 | -0.254 / 0.850 |
| CA, all levels | 2014-2018 | pop >= 1,000 | 0.487 / 0.864 | 0.581 / 0.910 | 0.600 / 0.881 |
| CA, level 4 | 2008-2018 | all (published) | -0.015 / 0.512 | 0.199 / 0.567 | 0.284 / 0.585 |
| CA, level 4 | 2014-2018 | all | -0.016 / 0.441 | -0.191 / 0.513 | -0.332 / 0.509 |
| CA, level 4 | 2014-2018 | pop >= 1,000 | -0.014 / 0.447 | 0.140 / 0.540 | 0.186 / 0.531 |
| LA, level 4 | 2008-2018 | all (published) | 0.349 / 0.730 | -0.483 / 0.688 | -0.291 / 0.683 |
| LA, level 4 | 2014-2018 | all | 0.014 / 0.739 | 0.103 / 0.779 | 0.156 / 0.621 |
| LA, level 4 | 2014-2018 | pop >= 1,000 | 0.344 / 0.765 | 0.571 / 0.827 | 0.406 / 0.712 |

For reference, 2008-2018 with pop >= 1,000: CA all levels 0.574 / 0.665 / 0.685 R2,
CA level 4 0.092 / 0.271 / 0.320, LA level 4 0.393 / 0.034 / 0.056.

What this shows:
- Rankings hold across periods. Transfer to LA still improves with heat level
  (2014-2018, pop >= 1,000: LA level-1 rho 0.13-0.28, level-4 rho 0.71-0.83).
- On all ZIPs the 2014-2018 R2 collapses because of the tiny-ZIP outliers above.
  With pop >= 1,000 it recovers, and at LA level 4 every model is better than the
  published 2008-2018 table (forest R2 0.571, rho 0.827).
- The published claim that a level-4-only model does worse than the all-level model
  (Poisson R2 0.174 vs 0.349) does not hold on 2014-2018: the level-4-only model is
  equal or better (pop >= 1,000: Poisson 0.473 vs 0.344, boosting 0.472 vs 0.406).
- Statewide level-4 rankings are weaker on 2014-2018 (rho 0.44-0.54 vs 0.51-0.59).
- The CES 3.0 comparison quoted next to Table 3 cannot be rerun here because the CES
  3.0 raw file is not in the repository.

## Files

| File | What |
|---|---|
| `build_table.py` | downloads the 2014-2018 labels, writes the new table and `build_check.json` |
| `ucla_2014_2018_all_levels_raw.csv` | every 2014-2018 `zip_ER` row, untouched (retrieved 2026-12-08) |
| `model_table_ca_ces40_fixed_2014_2018.csv` | the 2014-2018 modeling table |
| `model_table_ca_ces40_fixed*_pop1000.csv` | the same tables restricted to population >= 1,000 |
| `results/<run>/` | outputs of `run_member1_statewide.py` |
| `compare_table3.py` | Table 3 side by side for every run, plus MAE, level-4-only model, Table 5 row, label mean/SD |
| `table3_comparison.md`, `.csv` | its output |
| `logs/` | run logs |

## Run

```
.venv/bin/python scripts/build_member1_ces_tables.py   # rebuilds the 2008-2018 input (stops at CES 3.0, expected)
.venv/bin/python table3_2014_2018/build_table.py
.venv/bin/python scripts/run_member1_statewide.py --tag ces40_fixed_2014_2018 \
    --table table3_2014_2018/model_table_ca_ces40_fixed_2014_2018.csv \
    --out table3_2014_2018/results/ces40_fixed_2014_2018
# pop >= 1,000 runs: same command with the *_pop1000 tables and output folders
.venv/bin/python table3_2014_2018/compare_table3.py
```

## Update: the rest of the report on 2014-2018 (Figure 2, Section 3.5, Section 4.4, Table 5)

After Table 3, the remaining analyses that still used the 2008-2018 labels were rerun the same way:
same scripts and settings, only the label columns replaced.

- `build_level_only.py`: builds the level-4-days target (level 4 minus level 3) from the
  2014-2018 tables with `scripts/build_member1_level_only_table.py`. No ZIP has a negative value.
- Six more runs of `scripts/run_member1_statewide.py`, on all ZIPs and on ZIPs with population >= 1,000:
  `*_no_ed` (asthma and heart-attack ER rates dropped), `*_level_only` and `*_level_only_no_ed`.
- `compare_sec44_table5.py`: Section 4.4 ablation and Table 5 rows for the published 2008-2018 runs
  and the 2014-2018 reruns, written to `sec44_table5_comparison.md` / `.csv`. Running it on the
  published runs reproduces every 2008-2018 number in the report (0.730 -> 0.633, 0.681 -> 0.502,
  Table 5 rows 0.300/0.647/0.105/0.241, 0.498/0.707/0.148/0.370, 0.254/0.597/0.090/0.286, and 0.535).
- `label_eda_2014_2018.py`: Figure 2 and the Section 3.5 statistics, by running
  `scripts/member3_label_eda.py` with only the period-specific values changed (raw file, 920 warm-season
  days, figure text). Outputs in `label_eda_2014_2018/` (all ZIPs) and, with `--pop1000`,
  `label_eda_2014_2018_pop1000/`.

Key 2014-2018 values (all 1,675 ZIPs):

| Item | 2008-2018 (published) | 2014-2018 |
|---|---|---|
| Level-4 mean, CA / LA | 13.80 / 10.04 | 9.27 / 6.79 |
| Level-4-days burden, LA / rest of CA | 3.11 / 7.75 | 2.83 / 6.37 |
| Spearman, level 1 vs level 4 | -0.29 | -0.23 |
| LA L4 Poisson rho, with / without ER rates | 0.730 / 0.633 | 0.739 / 0.636 |
| LA L4-days Poisson rho, with / without ER rates | 0.681 / 0.502 | 0.694 / 0.528 |
| Table 5 statewide CV L4 (index rho, model rho, index top10, model top10) | 0.300, 0.647, 0.105, 0.241 | 0.331, 0.564, 0.120, 0.271 |
| Table 5 LA transfer L4 days | 0.498, 0.707, 0.148, 0.370 | 0.572, 0.718, 0.222, 0.444 |
| Table 5 statewide CV L4 days | 0.254, 0.597, 0.090, 0.286 | 0.280, 0.574, 0.113, 0.361 |
| LA L4 days without ER rates, model vs index rho | 0.535 vs 0.498 | 0.565 vs 0.572 |

Not rerun: the CalEnviroScreen 3.0 comparison (the raw CES 3.0 file is not in the repo) and the
library scenario of Section 5.3 (`data/raw/heatrisk/sites_libraries.geojson` is not in the repo).

## Limitations check: within-LA level-4-days target (2014-2018)

`la_level4_days_2014_2018.py` reruns `analysis_final/la_label_2014_2018.py` (within-LA, 5 spatial folds,
rate scoring) with the 2014-2018 level-4-days target (level 4 minus level 3). Output:
`la_level4_days_2014_2018.csv`. The published level-4 rows reproduce the existing file exactly
(augmented Poisson R² 0.026 on all 287 ZIPs, 0.408 on ZIPs with at least 1,000 residents). On the
level-4-days target the augmented Poisson R² is -0.015 on all 287 ZIPs, the value quoted in the
report's Limitations.
