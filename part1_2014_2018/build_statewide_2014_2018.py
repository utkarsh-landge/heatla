"""Step 1: build part1_2014_2018/statewide_2014_2018_level4.csv.

Labels: UCLA zip_ER layer (the layer Setup 4's provenance.json cites), Years='2014-2018',
categry=4. NumRate='Rate' -> excess_er_rate_per_10k, NumRate='Number' -> excess_er_number,
popultn -> population, cnty_nm -> county. Raw rows are saved as downloaded.

Features: the 2008-2018 Part 1 statewide table with the CalEnviroScreen -999 fix
(data/corrected/model_table_ca_corrected.csv, level-4 rows). Features do not depend on the
label period, so only the label columns change. Same cleaning as the original Part 1
(scripts/run_models_ca.py: drop rows without label, lat/lon or population).

Reads existing files only; writes only inside part1_2014_2018/.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import pathlib
import urllib.parse
import urllib.request

import numpy as np
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[1]
OUT = ROOT / "part1_2014_2018"
LAYER = "https://services7.arcgis.com/2hYXmwteFLemN5bW/arcgis/rest/services/zip_ER/FeatureServer/0"
WHERE = "Years = '2014-2018' AND categry = 4"
FIELDS = ["FID", "zip", "cnty_nm", "popultn", "categry", "NumRate", "excs_ER", "Years"]
FEATURES_SRC = ROOT / "data/corrected/model_table_ca_corrected.csv"
BASE = ["pm25", "ozone", "asthma_ed_per10k", "cardiovascular_ed_per10k", "poverty_pct",
        "elderly65_pct", "edu_lt_hs_pct", "ling_isol_pct", "unemployment_pct",
        "housing_burden_pct", "pop_density_per_sqmi"]
COLUMNS = ["zip", "county", "excess_er_rate_per_10k", "excess_er_number", "population"] + BASE + ["ces4_percentile"]


def fetch() -> pd.DataFrame:
    rows, offset = [], 0
    while True:
        q = urllib.parse.urlencode({"where": WHERE, "outFields": ",".join(FIELDS), "returnGeometry": "false",
                                    "orderByFields": "FID", "resultOffset": offset, "resultRecordCount": 1000,
                                    "f": "json"})
        with urllib.request.urlopen(f"{LAYER}/query?{q}", timeout=60) as r:
            js = json.load(r)
        if "error" in js:
            raise SystemExit(f"layer error: {js['error']}")
        feats = [f["attributes"] for f in js["features"]]
        rows += feats
        if not js.get("exceededTransferLimit") and len(feats) < 1000:
            break
        offset += len(feats)
    return pd.DataFrame(rows, columns=FIELDS)


def main() -> None:
    raw = fetch()
    raw_path = OUT / "ucla_2014_2018_level4_raw.csv"
    raw.to_csv(raw_path, index=False)
    assert raw.FID.is_unique
    assert set(raw.Years) == {"2014-2018"} and set(raw.categry) == {4}
    raw["zip"] = raw["zip"].astype(int).astype(str).str.zfill(5)

    lab = raw.pivot_table(index="zip", columns="NumRate", values="excs_ER", aggfunc="first")
    assert raw.groupby(["zip", "NumRate"]).size().max() == 1, "duplicate zip x NumRate rows"
    meta = raw.groupby("zip").agg(county=("cnty_nm", "first"), population=("popultn", "first"),
                                  n_county=("cnty_nm", "nunique"), n_pop=("popultn", "nunique"))
    assert (meta.n_county == 1).all() and (meta.n_pop == 1).all()
    labels = meta[["county", "population"]].join(
        lab.rename(columns={"Rate": "excess_er_rate_per_10k", "Number": "excess_er_number"})).reset_index()

    feat = pd.read_csv(FEATURES_SRC, dtype={"zip": str})
    feat = feat[feat.chs_level == 4].copy()
    feat["zip"] = feat["zip"].str.zfill(5)
    assert feat.zip.is_unique

    d = labels.merge(feat[["zip", "lat", "lon"] + BASE + ["ces4_percentile"]], on="zip", how="left",
                     validate="one_to_one", indicator=True)
    n_labels, n_nofeat = len(d), int((d._merge == "left_only").sum())
    # CalEnviroScreen -999 must be missing, never a number
    for c in BASE + ["ces4_percentile"]:
        d.loc[d[c] <= -999, c] = np.nan
    # same cleaning as the original Part 1
    keep = d[["excess_er_rate_per_10k", "lat", "lon", "population"]].notna().all(axis=1) & (d.population > 0)
    dropped = d.loc[~keep, ["zip", "county", "population", "lat", "lon"]]
    d = d[keep].sort_values("zip")
    d[COLUMNS].to_csv(OUT / "statewide_2014_2018_level4.csv", index=False)
    dropped.to_csv(OUT / "dropped_zips.csv", index=False)

    prov = {
        "built": dt.date.today().isoformat(),
        "label_layer": LAYER, "label_where": WHERE,
        "label_fields": "excs_ER with NumRate='Rate' -> excess_er_rate_per_10k, NumRate='Number' -> excess_er_number; "
                        "popultn -> population; cnty_nm -> county",
        "label_raw_file": raw_path.name, "label_raw_rows": int(len(raw)),
        "label_raw_sha256": hashlib.sha256(raw_path.read_bytes()).hexdigest(),
        "note": "Downloaded directly from the public layer; the teammate's UCLA_2014-2018_CA_ZIP_Heat_Labels.csv "
                "was not available, so its sha256 in Setup 4 provenance.json cannot be checked against this file.",
        "features_file": str(FEATURES_SRC.relative_to(ROOT)),
        "features_sha256": hashlib.sha256(FEATURES_SRC.read_bytes()).hexdigest(),
        "zips_in_labels": n_labels, "zips_without_features": n_nofeat,
        "zips_dropped_missing_label_latlon_or_population": int((~keep).sum()),
        "zips_written": int(len(d)),
    }
    (OUT / "provenance.json").write_text(json.dumps(prov, indent=2))
    print(json.dumps(prov, indent=2))


if __name__ == "__main__":
    main()
