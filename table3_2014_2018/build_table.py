"""Build the statewide modeling table with UCLA 2014-2018 labels (all four heat levels).

Starts from data/processed/model_table_ca_ces40_fixed.csv (the input of the Table 3
run in results/member1/ces40_fixed, sha256 ac154a59...) and replaces ONLY the label
columns with the 2014-2018 values from the public UCLA zip_ER layer:
  years, excess_er_rate_per_10k, excess_er_number, n_heat_days
Every feature column, the population column and the ZIP / heat-level rows are kept,
so the rerun differs from the original only in the label period.

Rows are matched on (zip, chs_level). A row is never filled from another row: if a
2014-2018 value is missing, the cell stays missing and run_member1_statewide.py drops
the row, exactly as it does for the 2008-2018 table.

Run from the repository root:
  .venv/bin/python table3_2014_2018/build_table.py
Outputs (in table3_2014_2018/):
  ucla_2014_2018_all_levels_raw.csv   every 2014-2018 zip_ER row, untouched
  model_table_ca_ces40_fixed_2014_2018.csv
  build_check.json                     counts, hashes and population comparison
"""
import hashlib
import json
import pathlib
import urllib.parse
import urllib.request
from datetime import date

import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[1]
HERE = ROOT / "table3_2014_2018"
SRC = ROOT / "data/processed/model_table_ca_ces40_fixed.csv"
SRC_SHA = "ac154a596deb34261ae5d6b2aff0a18d7bf37abe9ede1639352356a48cf1967b"
LAYER = ("https://services7.arcgis.com/2hYXmwteFLemN5bW/arcgis/rest/services/"
         "zip_ER/FeatureServer/0/query")
WHERE = "Years = '2014-2018'"
FIELDS = "FID,zip,cnty_nm,popultn,categry,NumRate,excs_ER,n_ht_dy,Years"


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def fetch_all():
    rows, offset = [], 0
    while True:
        q = urllib.parse.urlencode({"where": WHERE, "outFields": FIELDS, "f": "json",
                                    "orderByFields": "FID", "resultOffset": offset,
                                    "resultRecordCount": 2000, "returnGeometry": "false"})
        with urllib.request.urlopen(f"{LAYER}?{q}", timeout=60) as r:
            d = json.load(r)
        if "error" in d:
            raise SystemExit(f"layer error: {d['error']}")
        feats = [f["attributes"] for f in d["features"]]
        rows += feats
        if not d.get("exceededTransferLimit") and len(feats) < 2000:
            break
        offset += len(feats)
    return pd.DataFrame(rows)


def main():
    assert sha(SRC) == SRC_SHA, "input table is not the one used for results/member1/ces40_fixed"
    raw = fetch_all()
    raw_path = HERE / "ucla_2014_2018_all_levels_raw.csv"
    raw.to_csv(raw_path, index=False)
    assert raw["FID"].is_unique

    raw["zip"] = raw["zip"].astype(int).astype(str).str.zfill(5)
    key = ["zip", "categry"]
    rate = raw[raw.NumRate == "Rate"].set_index(key)
    num = raw[raw.NumRate == "Number"].set_index(key)
    assert rate.index.is_unique and num.index.is_unique

    t = pd.read_csv(SRC, dtype={"zip": str})
    t["zip"] = t["zip"].str.replace(r"\.0$", "", regex=True).str.zfill(5)
    idx = pd.MultiIndex.from_arrays([t["zip"], t["chs_level"].astype(int)])

    old_pop = t["population"].copy()
    t["years"] = "2014-2018"
    t["excess_er_rate_per_10k"] = rate["excs_ER"].reindex(idx).to_numpy()
    t["excess_er_number"] = num["excs_ER"].reindex(idx).to_numpy()
    t["n_heat_days"] = rate["n_ht_dy"].reindex(idx).to_numpy()
    new_pop = rate["popultn"].reindex(idx).to_numpy()

    out = HERE / "model_table_ca_ces40_fixed_2014_2018.csv"
    t.to_csv(out, index=False)

    pop_same = pd.Series(new_pop == old_pop.to_numpy()) | (pd.isna(new_pop) & old_pop.isna().to_numpy())
    check = {
        "built": date.today().isoformat(),
        "layer": LAYER.replace("/query", ""), "where": WHERE,
        "raw_rows": int(len(raw)), "raw_sha256": sha(raw_path),
        "source_table": str(SRC.relative_to(ROOT)), "source_sha256": SRC_SHA,
        "rows": int(len(t)),
        "rows_missing_2014_2018_rate": int(t["excess_er_rate_per_10k"].isna().sum()),
        "rows_population_identical_to_2008_2018_table": int(pop_same.sum()),
        "n_heat_days_level4_values": sorted(pd.Series(t.loc[t.chs_level == 4, "n_heat_days"]).dropna().unique().tolist()),
        "output": str(out.relative_to(ROOT)), "output_sha256": sha(out),
        "changed_columns": ["years", "excess_er_rate_per_10k", "excess_er_number", "n_heat_days"],
    }
    (HERE / "build_check.json").write_text(json.dumps(check, indent=2))
    print(json.dumps(check, indent=2))


if __name__ == "__main__":
    main()
