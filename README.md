# Position-Specific Monthly Workforce Demand Forecasting — Code Book

Code book for the research assignment *A Data Science Approach to Monthly Workforce Demand Prediction for Position-specific Workforce Planning*, R.M. Ramukumba, MEng (Structured) Industrial Engineering, Stellenbosch University.

The code book carries out the method set out in **Chapter 3** of the thesis and produces the tables and figures reported in **Chapter 4** and **Appendix D**. The version submitted with the thesis is the release tagged `submission-v1`.

## Repository contents

| File | Purpose |
|---|---|
| `Workforce_Demand_Forecast_Codebook_vF_submission_final.ipynb` | The code book (Jupyter notebook) |
| `requirements_pinned.txt` | Python and package versions of the reported run |
| `Initial data review and checks.ipynb` |
| `README.md` | This file |

The data extracts and every restricted output are covered by a non-disclosure agreement and are **not** included (see *Data and confidentiality*).

## What the code book does

The code book is organised into stages that follow the adapted CRISP-DM process model (Section 3.3.5, Figure 5):

| Stage | CRISP-DM phase / section | Chapter 3 specification | Chapter 4 section |
|---|---|---|---|
| 0 | Environment, configuration and helpers | 3.7.7 (software and reproducibility) | 4.1 |
| 1 | Phase I – Business Understanding | 3.4 | 4.2 |
| 2 | Phase II – Data Understanding | 3.5 | 4.3 |
| 3 | Phase III – Data Preparation | 3.6 | 4.4 |
| 4 | Phase IV – Modelling | 3.7 | 4.5 |
| 5 | Phase V – Evaluation | 3.8 | 4.6 |
| 6 | Forecast to establishment | 3.10 | 4.7 |
| 7 | Phase VI – Deployment planning | 3.9 | 4.8 |
| 8 | Export of Chapter 4 results | – | all |
| 9 | Model packaging for deployment | 3.9 | 4.8 |

## Installation

Python 3.10 or later is needed. The reported run used Python 3.14 with the versions pinned in `requirements_pinned.txt`.

To reproduce the reported environment, including the CUDA 12.8 build of PyTorch:

```
pip install -r requirements_pinned.txt --extra-index-url https://download.pytorch.org/whl/cu128
pip install tqdm
```

Alternatively, install the current versions:

```
pip install pandas numpy scipy scikit-learn matplotlib statsmodels xgboost torch shap openpyxl tqdm
```

**Package requirements**
- **Required:** pandas, numpy, scipy, scikit-learn and matplotlib.
- **Recommended:** statsmodels (ETS, ARIMA, ADF/KPSS, STL), xgboost, torch (PyTorch: RNN, LSTM) and shap.

If an optional library is missing, the cells that need it skip with a logged warning, so the pipeline never fails on a missing optional package. The thesis results must still be produced with every package installed (Section 3.7.7).

**GPU.** Track C runs on an NVIDIA GPU by default (`CONFIG["dl_device"]`).
- Install the CUDA build of PyTorch, using the selector at pytorch.org, instead of plain `torch`.
- The run stops if PyTorch cannot see a GPU. To run the standard networks without one, set `CONFIG["dl_device"] = "cpu"`; the large configurations are then skipped.

## Folder layout

```
<project folder>/
├── 00. Raw Data/                  extracts (not included; see below)
│   ├── EmployeeHoursWorked.xlsx
│   ├── EmployeeHoursEarned.xlsx
│   └── TMS_data.csv
└── <code book folder>/
    ├── Workforce_Demand_Forecast_Codebook_vF_submission_alternative.ipynb
    └── outputs/                   written by the code book
        ├── tables/
        ├── figures/
        ├── state/                 restricted
        ├── datasets_restricted/   restricted
        └── deployment_restricted/ restricted
```

## How to run

1. Place the three extracts in `00. Raw Data/`, beside the code book's folder (Stage 0.2).
2. Open the notebook and run the cells in order.

Each stage saves its outputs to `outputs/state/`, and the next stage reloads them. A run can therefore stop after any stage and resume later without running the earlier stages again: set `RESUME = True` in Stage 0.

Every threshold, date, window and parameter is defined in the configuration cell (Stage 0.2), so that no constant is buried in the code.

## Outputs

Tables are written to `outputs/tables/` and figures to `outputs/figures/`. Each output is named after the thesis table or figure it produces:
- `T34_test_accuracy_by_model_position.csv` is Table 34.
- A file starting `TD06_` is Table D.6.
- `F13_daily_hours_by_position.png` is Figure 13.

Other naming rules:
- When two outputs feed one table, each carries a letter (TD24a, TD24b).
- Outputs that support the text without a table or figure of their own are numbered in order: TS01 to TS46 for tables and FS01 to FS30 for figures.
- Datasets are numbered D3_01 to D3_11.

Stage 8 collects the tables into one workbook, `outputs/Chapter4_results.xlsx`. Its index maps each output to its file and to the part of the thesis that uses it. Table D.7 in Appendix D of the thesis lists the outputs by section.

## The `show_year` setting

The configuration setting `show_year` (Stage 0.2) is set to `False`. With this setting:
- figures, tables, the results workbook and the model card show months and days without the calendar year;
- months in the following year are marked "(following year)".

Set `show_year = True` to show full dates.

The setting changes **labels only**. No data handling, model, forecast, accuracy measure, test, establishment or bundle is affected, so the results reported in the thesis (run R4) are unchanged. The restricted datasets, `config_used.json` and the deployment bundles keep full dates, because the bundles need them to produce forecasts.

## Reproducibility

The results reported in the thesis are those of run R4. Run R4 was compared with the previous complete run cell by cell. Every forecast, accuracy measure, test, establishment, forward forecast and bundle was identical, including those of the recurrent networks trained on the GPU with deterministic settings. Only the training times, and the implementation scores derived from them, differed.

Each run records its environment in `outputs/environment_record.json` and its settings in `outputs/config_used.json` (Appendix C of the thesis).

## Data and confidentiality

The following are covered by a non-disclosure agreement and are not published:
- the data extracts;
- the restricted outputs (`datasets_restricted`, `deployment_restricted`, `state`);
- the surrogate map;
- the roles file.

The code book runs only when the extracts are in place. The organisation is not named, and employee identifiers in the extracts are hashed.

The deployment bundles contain pickle-based files (`.joblib`, `.pt`). These can run code when they are loaded, so load them only from a trusted, access-controlled location.
