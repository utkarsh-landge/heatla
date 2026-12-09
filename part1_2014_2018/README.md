# Part 1 on UCLA 2014-2018 labels: train outside LA, test on LA (report Table 4)

This folder is the source of Table 4 (transfer to Los Angeles, scored on 2014-2018 level-4 counts),
the transfer numbers quoted in Sections 4.4 and 4.5, and the siting results in Section 5.

- `build_statewide_2014_2018.py` builds `statewide_2014_2018_level4.csv` (1,675 ZIPs, heat level 4) from
  the public UCLA `zip_ER` layer (`ucla_2014_2018_level4_raw.csv`) and the corrected CalEnviroScreen
  table. Provenance and checksums are in `provenance.json`.
- `../train_part1_2014_2018.py` trains Poisson, random forest and gradient boosting on the 1,388 ZIPs
  outside LA and predicts the 287 LA ZIPs. It mirrors Part 2 Setup 4: **all three models are trained
  with population weights**. Outputs: `metrics_part1_transfer.csv`, `predictions_la_transfer.csv`.
- `run_siting_2014_2018.py` runs the maximal covering model on these predictions (`siting/`).
- `extra/` holds the follow-up checks (same-setup 2008-2018 rerun, pop >= 1,000 scoring,
  CalEnviroScreen like-for-like on 273 ZIPs, drivers, cumulative-label checks).

## Why Table 4 differs from `table3_2014_2018/` for the tree models

`scripts/run_member1_statewide.py` (used for Table 3 in `table3_2014_2018/`) weights only the Poisson
model by population; the random forest and gradient boosting are unweighted. Here all three are
weighted. Scored on the same 287 LA ZIPs (count R² / top-29 found / rate Spearman):

| Model | This folder (all weighted) | table3_2014_2018 level-4-specific |
|---|---|---|
| Poisson | 0.898 / 23 / 0.744 | 0.898 / 23 / 0.744 (identical predictions) |
| Random forest | 0.925 / 24 / 0.781 | 0.924 / 24 / 0.781 |
| Gradient boosting | 0.927 / 23 / 0.746 | 0.916 / 22 / 0.706 |

`validate_statewide.py` and `extra/d_drivers_2014_2018.py` read the Part 2 Setup 4 data
(`data/la_base.csv` from branch `2014-2018part2`); pass its path as the first argument.
