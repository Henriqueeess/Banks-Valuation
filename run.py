"""Run the full pipeline: fetch -> transform -> model -> report.

    python run.py            # everything
    python run.py --skip-fetch
"""
import sys

from src import beta_diagnostics, beta_sector, erp, fetch, inputs, basis, dupont, excess_return, goodwill_sensitivity, ke_option_a, ke_sensitivity, model, plots, report, rf, transform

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
    basis.main()
    excess_return.main()
    dupont.main()
    ke_option_a.main()
    ke_sensitivity.main()
    goodwill_sensitivity.main()
    report.main()
    plots.main()
