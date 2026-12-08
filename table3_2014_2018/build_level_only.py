"""Level-only target (level k minus level k-1) for the 2014-2018 tables.

Applies scripts/build_member1_level_only_table.py's exact logic to this folder's
tables instead of the 2008-2018 one. Nothing outside table3_2014_2018/ is written.

Run from the repository root:
  .venv/bin/python table3_2014_2018/build_level_only.py
"""
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
HERE = ROOT / "table3_2014_2018"
sys.path.insert(0, str(ROOT / "scripts"))
import build_member1_level_only_table as L  # noqa: E402

for stem in ("model_table_ca_ces40_fixed_2014_2018", "model_table_ca_ces40_fixed_2014_2018_pop1000",
             "model_table_ca_ces40_fixed_pop1000"):
    L.SRC = HERE / f"{stem}.csv"
    L.OUT = HERE / f"{stem}_level_only.csv"
    L.COPY = HERE / "level_only_checks" / f"{stem}_level_only.csv"
    L.CHECK = HERE / "level_only_checks" / f"{stem}_checks.csv"
    print(f"== {stem}")
    L.main()
