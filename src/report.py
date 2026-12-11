"""Layer 4 — historical ROE − Ke spread table in outputs/.

The report charts are made by src/plots.py; this module only exports the spread table
(Ke with regression beta at each year-end, a cross-check of the valuation base).

    python -m src.report
"""
import pandas as pd

from src import config


def main() -> None:
    df = pd.read_parquet(config.DATA_PROCESSED / "ke_spread.parquet")
    config.OUTPUTS.mkdir(parents=True, exist_ok=True)
    df.to_csv(config.OUTPUTS / "ke_spread.csv", index=False)
    print(f"[OK] {config.OUTPUTS / 'ke_spread.csv'}")


if __name__ == "__main__":
    main()
