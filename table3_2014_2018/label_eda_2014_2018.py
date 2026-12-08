"""Figure 2 and the Section 3.5 label statistics on the 2014-2018 labels.

Runs scripts/member3_label_eda.py unchanged except for the period-specific values:
the raw file (2014-2018 rate rows of zip_ER, all fields, downloaded here), the
warm-season day count (184 x 5 = 920) and the period named in the figure text.
The same ZIP cleaning as the models is applied. Outputs go to label_eda_2014_2018/.

Run from the repository root (add --pop1000 for ZIPs with population >= 1,000):
  .venv/bin/python table3_2014_2018/label_eda_2014_2018.py
"""
import json
import sys
import pathlib
import urllib.parse
import urllib.request

import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[1]
HERE = ROOT / "table3_2014_2018"
RAW = HERE / "ucla_2014_2018_rate_all_fields_raw.csv"
LAYER = ("https://services7.arcgis.com/2hYXmwteFLemN5bW/arcgis/rest/services/"
         "zip_ER/FeatureServer/0/query")


def fetch():
    rows, offset = [], 0
    while True:
        q = urllib.parse.urlencode({"where": "Years = '2014-2018' AND NumRate = 'Rate'",
                                    "outFields": "*", "f": "json", "orderByFields": "FID",
                                    "resultOffset": offset, "resultRecordCount": 2000,
                                    "returnGeometry": "false"})
        with urllib.request.urlopen(f"{LAYER}?{q}", timeout=60) as r:
            d = json.load(r)
        if "error" in d:
            raise SystemExit(f"layer error: {d['error']}")
        feats = [f["attributes"] for f in d["features"]]
        rows += feats
        if not d.get("exceededTransferLimit") and len(feats) < 2000:
            break
        offset += len(feats)
    df = pd.DataFrame(rows)
    df.to_csv(RAW, index=False)
    return len(df)


if not RAW.exists():
    print("downloaded rows:", fetch())

# --pop1000: keep only ZIPs with population >= 1,000 (same filter as the *_pop1000 model runs)
POP1000 = "--pop1000" in sys.argv

src = (ROOT / "scripts/member3_label_eda.py").read_text()
out_dir = HERE / ("label_eda_2014_2018_pop1000" if POP1000 else "label_eda_2014_2018")
patches = [
    ('OUT = pathlib.Path("results/member3/label_eda")', f'OUT = pathlib.Path("{out_dir.as_posix()}")'),
    ('SEASON_DAYS = 184 * 11          # 1 May - 31 Oct, 2008-2018',
     'SEASON_DAYS = 184 * 5           # 1 May - 31 Oct, 2014-2018'),
    ('total over May-Oct 2008-2018"', 'total over May-Oct 2014-2018"'),
    ('raw = pd.read_csv("data/raw/ca_excess_er_zip.csv")', f'raw = pd.read_csv("{RAW.as_posix()}")'),
    ('set(raw["Years"]) == {"2008-2018"}', 'set(raw["Years"]) == {"2014-2018"}'),
    ("Totals over the warm seasons (May–October) of 2008–2018",
     "Totals over the warm seasons (May–October) of 2014–2018"),
]
if POP1000:
    patches.append(('clean = set(model.dropna(subset=["excess_er_rate_per_10k", "lat", "lon", "population"])["zip"])',
                    'clean = set(model.dropna(subset=["excess_er_rate_per_10k", "lat", "lon", "population"])'
                    '.query("population >= 1000")["zip"])'))
    patches.append(("\"residents.\", fontsize", "\"residents; ZIPs with at least 1,000 residents.\", fontsize"))
for old, new in patches:
    assert src.count(old) == 1, f"patch target not found exactly once: {old!r}"
    src = src.replace(old, new)
assert "2008" not in src.replace("2008-2018 rate rows", ""), "a 2008 reference is left unpatched"
exec(compile(src, "member3_label_eda.py (2014-2018)", "exec"), {"__name__": "__main__"})
