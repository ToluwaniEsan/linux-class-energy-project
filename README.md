# Energy sustainability analysis — project documentation

This repository analyzes U.S. Energy Information Administration (EIA) primary energy data to compare renewable and fossil fuel consumption over time, export cleaned tables, and generate charts.

For a short run checklist, see [RUN_INSTRUCTIONS.txt](RUN_INSTRUCTIONS.txt).

---

## 1. Repository layout

| Path | Role |
|------|------|
| [energy_sustainability_analysis.py](energy_sustainability_analysis.py) | Main application: CLI, data loading, metrics, validation, plotting, CSV export. |
| [energy_sustainability_analysis.ipynb](energy_sustainability_analysis.ipynb) | Jupyter workflow: imports `run_analysis`, reloads CSV outputs, displays the same figures inline. |
| [RUN_INSTRUCTIONS.txt](RUN_INSTRUCTIONS.txt) | PowerShell commands, expected outputs, troubleshooting (including `.venv` pip usage). |
| [requirements.txt](requirements.txt) | Python dependencies for `pip install -r requirements.txt`. |
| [.gitignore](.gitignore) | Ignores `__pycache__/`, `*.pyc`, etc. |
| `Table_1.1_Primary_Energy_Overview_CSV.csv` | **Input data** (not committed by default). EIA Table 1.1 export; place next to the script or in `Downloads/`. |
| `output/` | **Generated** when you run the script: processed CSVs and `figures/` PNGs. |
| `output/processed_energy_metrics.csv` | One row per month after cleaning and derived columns. |
| `output/annual_energy_summary.csv` | One row per calendar year (means of monthly values plus annual YoY). |
| `output/figures/*.png` | Five charts (see section 8). |

---

## 2. How the program fits together

```mermaid
flowchart LR
  subgraph inputs [Inputs]
    CSV[EIA_CSV]
  end
  subgraph app [energy_sustainability_analysis.py]
    CLI[main_parse_args]
    load[load_data]
    metrics[compute_metrics]
    annual[build_annual_summary]
    val[validate_share_balance]
    plots[plot_functions]
    save[save_outputs]
  end
  subgraph outputs [Outputs]
    MCSV[processed_energy_metrics.csv]
    ACSV[annual_energy_summary.csv]
    PNG[figures/*.png]
  end
  CSV --> load --> metrics --> annual --> val --> plots --> save
  save --> MCSV
  save --> ACSV
  plots --> PNG
  CLI --> load
```

- **`main()`** resolves the input path (CLI `--input` or default search), calls **`run_analysis()`**, prints a summary.
- **`run_analysis()`** is the single entry point used by the notebook as well: same logic, same files on disk.

---

## 3. `energy_sustainability_analysis.py` — module reference

| Symbol | Purpose |
|--------|---------|
| `REQUIRED_COLUMNS` | Maps EIA CSV column names to internal names (`fossil_cons`, `renewable_cons`, etc.). |
| `DATA_FILENAME` | Expected input filename: `Table_1.1_Primary_Energy_Overview_CSV.csv`. |
| `resolve_default_input_path()` | Returns first existing path: script directory, then `Path.home() / "Downloads"`. |
| `parse_args()` | `--input`, `--output-dir` (default `output`). |
| `find_header_row()` | Scans the file for a line starting with `Month,` (EIA preamble skipped). |
| `load_data()` | Reads CSV, parses `Month` as `%Y %B`, coerces numerics, drops invalid rows, sorts by date. |
| `compute_metrics()` | `tracked_total_cons = fossil + renewable`; renewable/fossil **share %**; **monthly** YoY via `pct_change(12)`; `share_total_check` for validation. |
| `build_annual_summary()` | Groups by `year`, takes **mean** of monthly series; **`pct_change()` on those yearly means** for `renewable_yoy_pct` / `fossil_yoy_pct` (used by chart 05). |
| `validate_share_balance()` | Ensures renewable + fossil shares are within 0.05 of 100%. |
| `setup_plot_style()` | Seaborn theme and matplotlib defaults. |
| `plot_trend_lines()` | `01_renewable_vs_fossil_trend.png` |
| `plot_share_trend()` | `02_share_trend.png` |
| `plot_annual_renewable_share()` | `03_annual_renewable_share.png` |
| `plot_source_breakdown_area()` | `04_source_breakdown_stacked_area.png` |
| `plot_yoy_change_bars()` | `05_yoy_change_bars.png` |
| `save_outputs()` | Writes both CSVs under `output_dir`. |
| `run_analysis()` | Full pipeline; returns a `dict` with row counts, paths, year range, start/end renewable share. |

**Interpretation note:** “Renewable share (%)” uses **renewable ÷ (renewable + fossil) × 100**. Nuclear appears in the stacked chart and in raw columns but **not** in that share denominator.

---

## 4. Command-line interface

```text
python energy_sustainability_analysis.py [--input PATH] [--output-dir DIR]
```

- Omit `--input` to use `resolve_default_input_path()` (script folder, then `Downloads`).
- Figures always go under `{output-dir}/figures/`.

---

## 5. Successful run (example terminal transcript)

Running the script with the project virtual environment’s Python, after the EIA CSV is available and dependencies are installed, produces output like this:

```text
(.venv) PS C:\Users\esant\OneDrive\Documents\Linux Class Project> & "c:/Users/esant/OneDrive/Documents/Linux Class Project/.venv/Scripts/python.exe" "c:/Users/esant/OneDrive/Documents/Linux Class Project/energy_sustainability_analysis.py"
Sustainability analysis complete.
Monthly rows: 636
Annual rows: 53
Year range: 1973 - 2025
Renewable share (annual avg %): 3.41 -> 10.04
Processed monthly CSV: output\processed_energy_metrics.csv
Processed annual CSV: output\annual_energy_summary.csv
Figures directory: output\figures
(.venv) PS C:\Users\esant\OneDrive\Documents\Linux Class Project>
```

**What each printed line means**

| Line | Meaning |
|------|--------|
| `Sustainability analysis complete.` | Pipeline finished without raising. |
| `Monthly rows: 636` | Rows in the monthly metrics table after cleaning (depends on dataset revision). |
| `Annual rows: 53` | Distinct calendar years in that range (example: 1973–2025). |
| `Year range: 1973 - 2025` | First and last year in the annual summary. |
| `Renewable share (annual avg %): 3.41 -> 10.04` | First vs last year’s **mean monthly renewable share** (% of renewable + fossil). |
| `Processed monthly CSV: ...` | Path to `processed_energy_metrics.csv`. |
| `Processed annual CSV: ...` | Path to `annual_energy_summary.csv`. |
| `Figures directory: ...` | Directory containing the five PNG charts. |

Row counts and percentages change when EIA updates the source CSV.

---

## 6. Generated CSV columns

### `output/processed_energy_metrics.csv` (monthly)

| Column | Description |
|--------|-------------|
| `month_raw` | Original `Month` string from EIA. |
| `fossil_cons`, `renewable_cons`, `nuclear_cons`, `total_primary_cons` | Consumption (quadrillion Btu). |
| `date` | Parsed timestamp. |
| `year`, `month` | Calendar parts. |
| `tracked_total_cons` | `fossil_cons + renewable_cons`. |
| `renewable_share_pct`, `fossil_share_pct` | Percent of tracked total. |
| `renewable_yoy_pct`, `fossil_yoy_pct` | **Same month vs 12 months earlier** (`pct_change(periods=12)`). |
| `share_total_check` | Sum of the two shares (should be ~100). |

### `output/annual_energy_summary.csv` (yearly)

| Column | Description |
|--------|-------------|
| `year` | Calendar year. |
| `fossil_cons`, `renewable_cons`, `nuclear_cons`, `total_primary_cons` | Mean of monthly values for that year. |
| `renewable_share_pct`, `fossil_share_pct` | Mean of monthly shares for that year. |
| `renewable_yoy_pct`, `fossil_yoy_pct` | **YoY % change of those yearly means** vs the previous year (basis for chart 05). |

---

## 7. Generated figures (`output/figures/`)

| File | Content |
|------|---------|
| `01_renewable_vs_fossil_trend.png` | Monthly renewable vs fossil consumption (absolute quads). |
| `02_share_trend.png` | Monthly renewable vs fossil **share** of (renewable + fossil). |
| `03_annual_renewable_share.png` | Yearly average renewable share (%), with start/end annotations. |
| `04_source_breakdown_stacked_area.png` | Stacked annual **means**: fossil, renewable, nuclear. |
| `05_yoy_change_bars.png` | Paired bars: YoY % change in **annual average monthly** renewable vs fossil consumption. |

---

## 8. Notebook (`energy_sustainability_analysis.ipynb`)

- Imports `resolve_default_input_path` and `run_analysis` from the Python module (no duplicated analysis logic).
- Runs analysis, reads the written CSVs, displays the same PNGs, and prints a short narrative using `renewable_share_pct` from the annual file.

---

## 9. Dependencies and common issues

- Install from the repo root: `python -m pip install -r requirements.txt`  
  If you use the bundled **`.venv`**, target that interpreter so packages match the IDE:

  `.\.venv\Scripts\python.exe -m pip install -r requirements.txt`

- **Missing input file:** `resolve_default_input_path()` raises `FileNotFoundError` with paths to try.
- **EIA format change:** missing `Month,` header or renamed columns → update `find_header_row` / `REQUIRED_COLUMNS` / date parsing in `load_data`.
- **Share validation failure:** data inconsistent with renewable + fossil ≈ 100% for the tracked definition.

---

## 10. Limitations (by design)

- Shares are **not** “percent of all primary energy”; nuclear and other categories are excluded from the share denominator.
- **Monthly** YoY in the CSV (12-month lag) is **not** the same series as **annual** YoY used in chart 05; the README and chart titles describe the annual case.

This document reflects the codebase as of the analysis script and outputs described above.
