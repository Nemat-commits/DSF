# Contributions — DSC293 · Project 14/35 · Shelf Stock Level Forecast

One repository, three members. The table records the primary owner of each area; every
member reviewed the whole pipeline and can answer questions about the data, the models
and the dashboard in the individual viva. The commit history shows the integration work.

| Member | Registration | Primary responsibilities | Files / changes | What they can demonstrate in the viva |
|---|---|---|---|---|
| **Nemat Ullah** | FA23-BSE-088 | Field collection and data governance: log-sheet design, consent and privacy rules, import, validation, anonymisation, data audit and evidence pack | `data/raw/`, `src/dsf/import_log.py`, `src/dsf/validate_log.py`, `src/dsf/dataset.py`, `docs/DATA_COLLECTION_PROTOCOL.md`, `docs/FIELD_VISIT_SCRIPT.md`, `docs/DATA_REVIEW_store_log.md`, `docs/DATA_AUDIT.md` | Why three days are empty; why one refill is inferred (+6) and marked; how shop/product names were removed; what the validator checks; where the consent slip is kept and why it is not uploaded |
| **Saud Akbar Khan** | FA23-BSE-105 | Analysis and modelling: feature engineering, chronological split, three models plus baseline, leakage prevention, evaluation, bootstrap uncertainty and all EDA/model figures | `src/dsf/features.py`, `src/dsf/train.py`, `src/dsf/evaluate.py`, `outputs/models/metrics.json`, `outputs/figures/eda_*.png`, `outputs/figures/model_mae.png`, `outputs/figures/actual_vs_predicted.png`, `outputs/figures/residuals.png` | How the next-check target is built; why shuffling would leak; why persistence wins; what the bootstrap interval means; why Random Forest overfits and what would change the ranking |
| **Muhammad Waleed** | FA23-BSE-081 | Frontend and reporting: Flask dashboard, filters/KPIs/charts, range guard, report and deck build, screenshots, reproducibility scripts and tests | `src/dsf/dashboard_app.py`, `dashboard/templates/index.html`, `src/dsf/make_reports.py`, `outputs/reports/`, `tests/test_pipeline.py`, `run_all.sh`, `README.md` | The model selector and threshold slider; the five dashboard charts; the HTTP 422 range guard; the 12-section report and 15-slide deck; how one command rebuilds every artefact |

## Shared work

All three members contributed to the problem definition, the decision question, the
privacy rules, the review of the results and the viva preparation. The group agreed the
final wording of the recommendation: persistence is the default rule, the models are a
cross-check, and every alert is confirmed with a physical count.

## Evidence of progress

- `git log --oneline` — the build, the group-cover change, the handbook-compliance pass
  and the final evidence/report pass are separate commits.
- `docs/SUBMISSION_CHECKLIST.md` — requirement-to-file map used for the group review.
- `outputs/reports/` — the generated PDF, PPTX, blank log sheet and visit kit.
- `evidence/` — the group's own scans/photos, added by the member who collected them
  (see `evidence/README.md`); the consent slip stays private.

_If the group's actual division differed, edit this table before submission; do not
leave a responsibility that nobody performed._
