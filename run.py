"""Run the full pipeline: fetch -> transform -> model -> report.

    python run.py            # everything
    python run.py --skip-fetch
"""
import sys

from src import beta_diagnostics, beta_sector, erp, fetch, inputs, model, report, rf, transform

if __name__ == "__main__":
    if "--skip-fetch" not in sys.argv:
        fetch.main()
    transform.main()
    rf.main()
    erp.main()
    inputs.main()
    beta_sector.main()
    beta_diagnostics.main()
    model.main()
    report.main()
