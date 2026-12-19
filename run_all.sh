#!/usr/bin/env bash
# Reproduce data, models, figures, reports and tests (does not start the server).
set -euo pipefail
export PYTHONPATH=src
# The working log is data/raw/shop_log_14days.csv. Check it, do not regenerate
# it: `python -m dsf.generate_data` writes the alternative simulated baseline.
.venv/bin/python -m dsf.validate_log || true
.venv/bin/python -m dsf.features
.venv/bin/python -m dsf.train
.venv/bin/python -m dsf.make_reports
.venv/bin/python -m pytest -q
