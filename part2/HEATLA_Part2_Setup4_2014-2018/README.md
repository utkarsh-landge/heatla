# HEATLA Part 2 Setup 4

This package reproduces the within-Los Angeles comparison with UCLA's published 2014–2018 Level 4 labels. It uses 287 ZIP codes and the five original spatial folds. Base uses 11 community features. Augmented adds four ACS 2014–2018 indicators. Each model was fit on four folds and used to predict the fifth, for 30 fits in total.

## Data and training

- `data/la_base.csv` and `data/la_augmented.csv` are the exact model input files. The two tables use identical ZIP codes, folds, shared features, population and outcomes. The `group` column is the original fold assignment.
- `excess_er_rate_per_10k` is the training outcome. All three models use ZIP population as the training sample weight. The model's inputs are listed in `setup4_config.json`. Total population serves as a weight and as the rate-to-count conversion factor.
- Missing predictors are imputed with medians estimated separately in each training fold. Poisson also standardizes the imputed features within its training fold. Random Forest uses 500 trees and a minimum leaf size of 2. Gradient Boosting uses squared-error loss. Shape and default hyperparameters resolve through the pinned scikit-learn version.
- Predicted counts equal each held-out predicted rate multiplied by the ZIP's population and divided by 10,000. All count metrics use UCLA's published `excess_er_number` as the evaluation target. ZIPs have equal weight during evaluation. Top 10% recall is calculated over 29 ZIPs, with ties resolved by ascending ZIP code.
- The reference period of the four added ACS indicators matches the UCLA target. The population and CalEnviroScreen indicators have their original reference years. See `provenance.json` for the source and hashes.

## Reproduce

From this folder, using Python 3.12 in an isolated environment:

```text
python -m pip install -r requirements.txt
python train_setup4.py --verify-reference
```

The script writes `reproduced/metrics.csv` and `reproduced/predictions_oof.csv`. `--verify-reference` compares all six prediction series and the metrics against `reference/`. Verification was run on Windows with Python 3.12.14. Small numerical differences can occur across operating systems.

| Model | Count MAE, Base → Augmented | Count R², Base → Augmented | Top 10% recall, Base → Augmented |
|---|---:|---:|---:|
| Poisson | 3.594 → 3.334 | 0.897 → 0.916 | 23/29 → 23/29 |
| Random Forest | 3.137 → 3.020 | 0.931 → 0.934 | 25/29 → 25/29 |
| Gradient Boosting | 3.126 → 3.058 | 0.934 → 0.936 | 25/29 → 25/29 |
