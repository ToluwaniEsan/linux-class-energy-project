from __future__ import annotations

import argparse
from pathlib import Path
from typing import Tuple

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns


REQUIRED_COLUMNS = {
    "Month": "month_raw",
    "Total Fossil Fuels Consumption": "fossil_cons",
    "Total Renewable Energy Consumption": "renewable_cons",
    "Nuclear Electric Power Consumption": "nuclear_cons",
    "Total Primary Energy Consumption": "total_primary_cons",
}

DATA_FILENAME = "Table_1.1_Primary_Energy_Overview_CSV.csv"


def resolve_default_input_path() -> Path:
    """Prefer CSV next to this script, then ~/Downloads (cross-platform)."""
    script_dir = Path(__file__).resolve().parent
    candidates = [
        script_dir / DATA_FILENAME,
        Path.home() / "Downloads" / DATA_FILENAME,
    ]
    for path in candidates:
        if path.is_file():
            return path
    raise FileNotFoundError(
        f"Could not find {DATA_FILENAME}. Place it in:\n"
        f"  - {candidates[0]}\n"
        f"  - {candidates[1]}\n"
        "Or pass an explicit path: python energy_sustainability_analysis.py --input <path>"
    )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Analyze sustainability trends in U.S. primary energy data."
    )
    parser.add_argument(
        "--input",
        type=Path,
        default=None,
        help="Path to the input CSV file (default: same folder as script, else Downloads).",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("output"),
        help="Directory for generated tables and figures.",
    )
    return parser.parse_args()


def find_header_row(csv_path: Path) -> int:
    with csv_path.open("r", encoding="utf-8-sig") as handle:
        for idx, line in enumerate(handle):
            if line.strip().startswith("Month,"):
                return idx
    raise ValueError("Could not locate CSV header row beginning with 'Month,'.")


def load_data(csv_path: Path) -> pd.DataFrame:
    header_row = find_header_row(csv_path)
    raw = pd.read_csv(csv_path, skiprows=header_row)

    missing = [col for col in REQUIRED_COLUMNS if col not in raw.columns]
    if missing:
        raise ValueError(f"Missing required columns: {missing}")

    df = raw[list(REQUIRED_COLUMNS.keys())].rename(columns=REQUIRED_COLUMNS).copy()

    # Drop metadata unit row and rows that cannot parse as year-month dates.
    df["date"] = pd.to_datetime(df["month_raw"], format="%Y %B", errors="coerce")
    df = df.dropna(subset=["date"]).copy()

    numeric_cols = ["fossil_cons", "renewable_cons", "nuclear_cons", "total_primary_cons"]
    for col in numeric_cols:
        df[col] = pd.to_numeric(df[col], errors="coerce")

    df = df.dropna(subset=["fossil_cons", "renewable_cons"]).sort_values("date")
    df["year"] = df["date"].dt.year
    df["month"] = df["date"].dt.month
    return df.reset_index(drop=True)


def compute_metrics(monthly_df: pd.DataFrame) -> pd.DataFrame:
    df = monthly_df.copy()
    df["tracked_total_cons"] = df["fossil_cons"] + df["renewable_cons"]
    df = df[df["tracked_total_cons"] > 0].copy()

    df["renewable_share_pct"] = (df["renewable_cons"] / df["tracked_total_cons"]) * 100
    df["fossil_share_pct"] = (df["fossil_cons"] / df["tracked_total_cons"]) * 100

    # Year-over-year monthly percent changes (same month prior year).
    df["renewable_yoy_pct"] = df["renewable_cons"].pct_change(periods=12) * 100
    df["fossil_yoy_pct"] = df["fossil_cons"].pct_change(periods=12) * 100
    df["share_total_check"] = df["renewable_share_pct"] + df["fossil_share_pct"]

    return df


def build_annual_summary(metrics_df: pd.DataFrame) -> pd.DataFrame:
    annual = (
        metrics_df.groupby("year", as_index=False)
        .agg(
            fossil_cons=("fossil_cons", "mean"),
            renewable_cons=("renewable_cons", "mean"),
            nuclear_cons=("nuclear_cons", "mean"),
            total_primary_cons=("total_primary_cons", "mean"),
            renewable_share_pct=("renewable_share_pct", "mean"),
            fossil_share_pct=("fossil_share_pct", "mean"),
        )
        .sort_values("year")
    )

    annual["renewable_yoy_pct"] = annual["renewable_cons"].pct_change() * 100
    annual["fossil_yoy_pct"] = annual["fossil_cons"].pct_change() * 100
    return annual


def validate_share_balance(metrics_df: pd.DataFrame, tolerance: float = 0.05) -> None:
    max_diff = (metrics_df["share_total_check"] - 100).abs().max()
    if np.isnan(max_diff):
        return
    if max_diff > tolerance:
        raise ValueError(
            f"Renewable+fossil share exceeds tolerance. Max difference from 100 is {max_diff:.4f}."
        )


def setup_plot_style() -> None:
    sns.set_theme(style="whitegrid")
    plt.rcParams["figure.figsize"] = (12, 6)
    plt.rcParams["savefig.dpi"] = 300


def plot_trend_lines(metrics_df: pd.DataFrame, figures_dir: Path) -> None:
    fig, ax = plt.subplots()
    ax.plot(metrics_df["date"], metrics_df["renewable_cons"], label="Renewable", linewidth=2.2)
    ax.plot(metrics_df["date"], metrics_df["fossil_cons"], label="Fossil", linewidth=2.2)
    ax.set_title("Renewable vs Fossil Energy Consumption Over Time")
    ax.set_xlabel("Year")
    ax.set_ylabel("Consumption (Quadrillion Btu)")
    ax.legend()
    fig.tight_layout()
    fig.savefig(figures_dir / "01_renewable_vs_fossil_trend.png")
    plt.close(fig)


def plot_share_trend(metrics_df: pd.DataFrame, figures_dir: Path) -> None:
    fig, ax = plt.subplots()
    ax.plot(
        metrics_df["date"],
        metrics_df["renewable_share_pct"],
        label="Renewable Share (%)",
        linewidth=2.2,
    )
    ax.plot(
        metrics_df["date"],
        metrics_df["fossil_share_pct"],
        label="Fossil Share (%)",
        linewidth=2.2,
    )
    ax.set_title("Renewable vs Fossil Share of Tracked Consumption")
    ax.set_xlabel("Year")
    ax.set_ylabel("Share (%)")
    ax.legend()
    fig.tight_layout()
    fig.savefig(figures_dir / "02_share_trend.png")
    plt.close(fig)


def plot_annual_renewable_share(annual_df: pd.DataFrame, figures_dir: Path) -> None:
    fig, ax = plt.subplots()
    ax.plot(
        annual_df["year"],
        annual_df["renewable_share_pct"],
        marker="o",
        linewidth=2.2,
        color="#2a9d8f",
    )
    ax.set_title("Annual average renewable share of (renewable + fossil)")
    ax.set_xlabel("Year")
    ax.set_ylabel("Renewable share (%)")

    first = annual_df.iloc[0]
    last = annual_df.iloc[-1]
    ax.annotate(
        f"Start: {first['renewable_share_pct']:.1f}%",
        xy=(first["year"], first["renewable_share_pct"]),
        xytext=(10, 10),
        textcoords="offset points",
    )
    ax.annotate(
        f"Latest: {last['renewable_share_pct']:.1f}%",
        xy=(last["year"], last["renewable_share_pct"]),
        xytext=(10, -18),
        textcoords="offset points",
    )
    fig.tight_layout()
    fig.savefig(figures_dir / "03_annual_renewable_share.png")
    plt.close(fig)


def plot_source_breakdown_area(annual_df: pd.DataFrame, figures_dir: Path) -> None:
    fig, ax = plt.subplots()
    ax.stackplot(
        annual_df["year"],
        annual_df["fossil_cons"],
        annual_df["renewable_cons"],
        annual_df["nuclear_cons"],
        labels=["Fossil", "Renewable", "Nuclear"],
        alpha=0.85,
    )
    ax.set_title("Annual Energy Source Composition (Consumption)")
    ax.set_xlabel("Year")
    ax.set_ylabel("Avg Monthly Consumption (Quadrillion Btu)")
    ax.legend(loc="upper left")
    fig.tight_layout()
    fig.savefig(figures_dir / "04_source_breakdown_stacked_area.png")
    plt.close(fig)


def plot_yoy_change_bars(annual_df: pd.DataFrame, figures_dir: Path) -> None:
    yoy = annual_df.dropna(subset=["renewable_yoy_pct", "fossil_yoy_pct"]).copy()
    x = np.arange(len(yoy))
    width = 0.42

    fig, ax = plt.subplots()
    ax.bar(x - width / 2, yoy["renewable_yoy_pct"], width, label="Renewable YoY %")
    ax.bar(x + width / 2, yoy["fossil_yoy_pct"], width, label="Fossil YoY %")
    ax.axhline(0, color="black", linewidth=0.8)
    ax.set_xticks(x)
    ax.set_xticklabels(yoy["year"].astype(str), rotation=90)
    ax.set_title("YoY change in annual average monthly consumption (vs prior year)")
    ax.set_xlabel("Year")
    ax.set_ylabel("YoY change (%, on yearly means)")
    ax.legend()
    fig.tight_layout()
    fig.savefig(figures_dir / "05_yoy_change_bars.png")
    plt.close(fig)


def save_outputs(metrics_df: pd.DataFrame, annual_df: pd.DataFrame, output_dir: Path) -> Tuple[Path, Path]:
    monthly_path = output_dir / "processed_energy_metrics.csv"
    annual_path = output_dir / "annual_energy_summary.csv"
    metrics_df.to_csv(monthly_path, index=False)
    annual_df.to_csv(annual_path, index=False)
    return monthly_path, annual_path


def run_analysis(input_path: Path, output_dir: Path) -> dict:
    figures_dir = output_dir / "figures"
    output_dir.mkdir(parents=True, exist_ok=True)
    figures_dir.mkdir(parents=True, exist_ok=True)

    monthly = load_data(input_path)
    metrics = compute_metrics(monthly)
    annual = build_annual_summary(metrics)
    validate_share_balance(metrics)

    setup_plot_style()
    plot_trend_lines(metrics, figures_dir)
    plot_share_trend(metrics, figures_dir)
    plot_annual_renewable_share(annual, figures_dir)
    plot_source_breakdown_area(annual, figures_dir)
    plot_yoy_change_bars(annual, figures_dir)

    monthly_out, annual_out = save_outputs(metrics, annual, output_dir)

    return {
        "rows_monthly": len(metrics),
        "rows_annual": len(annual),
        "monthly_csv": monthly_out,
        "annual_csv": annual_out,
        "figures_dir": figures_dir,
        "start_year": int(annual["year"].min()),
        "end_year": int(annual["year"].max()),
        "start_renewable_pct": float(annual.iloc[0]["renewable_share_pct"]),
        "end_renewable_pct": float(annual.iloc[-1]["renewable_share_pct"]),
    }


def main() -> None:
    args = parse_args()
    input_path = args.input if args.input is not None else resolve_default_input_path()
    results = run_analysis(input_path, args.output_dir)
    print("Sustainability analysis complete.")
    print(f"Monthly rows: {results['rows_monthly']}")
    print(f"Annual rows: {results['rows_annual']}")
    print(f"Year range: {results['start_year']} - {results['end_year']}")
    print(
        f"Renewable share (annual avg %): {results['start_renewable_pct']:.2f} -> "
        f"{results['end_renewable_pct']:.2f}"
    )
    print(f"Processed monthly CSV: {results['monthly_csv']}")
    print(f"Processed annual CSV: {results['annual_csv']}")
    print(f"Figures directory: {results['figures_dir']}")


if __name__ == "__main__":
    main()
