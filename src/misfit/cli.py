"""Misfit command-line interface (``misfit <subcommand>``)."""

from __future__ import annotations

import json
from pathlib import Path

import click

from .analyze_errors import AnalyzeConfig, build_payload


@click.group()
def cli() -> None:
    """Misfit: visual diagnosis of model prediction errors."""


@cli.command()
@click.option(
    "--pred",
    required=True,
    type=click.Path(exists=True, dir_okay=False),
    help="predictions.json with the dataset schema and pred_* columns.",
)
@click.option(
    "--out-dir",
    default="error_analysis_results",
    show_default=True,
    type=click.Path(file_okay=False),
    help="Directory to write analysis_payload.json into.",
)
@click.option(
    "--delta",
    type=float,
    default=None,
    help="Override the Huber transition for saturation diagnostics.",
)
@click.option(
    "--loss-type",
    type=click.Choice(["auto", "huber", "mae", "mse", "unknown"]),
    default="auto",
    show_default=True,
    help="Training loss type; 'auto' reads the prediction metadata sidecar.",
)
@click.option(
    "--r-cut",
    type=float,
    default=None,
    help="Neighbor cutoff (Å) for the min-distance diagnostic; default reads the sidecar.",
)
@click.option(
    "--max-scatter",
    type=int,
    default=None,
    help="Maximum points per matplotlib scatter plot; default plots all points.",
)
@click.option("--top-outliers", default=12, show_default=True)
@click.option(
    "--min-species-count",
    default=1,
    show_default=True,
    help="Min atoms of an element to include it in the per-species force table.",
)
@click.option(
    "--energy-unit",
    default="eV",
    show_default=True,
    help="Energy-unit label for reports/plots; values are not converted.",
)
@click.option(
    "--length-unit",
    default="Å",
    show_default=True,
    help="Length-unit label for reports/plots; values are not converted.",
)
def analyze(
    pred: str,
    out_dir: str,
    delta: float | None,
    loss_type: str,
    r_cut: float | None,
    max_scatter: int | None,
    top_outliers: int,
    min_species_count: int,
    energy_unit: str,
    length_unit: str,
) -> None:
    """Write analysis_payload.json from a prediction dump."""
    config = AnalyzeConfig(
        pred=pred,
        out_dir=out_dir,
        delta=delta,
        loss_type=loss_type,
        r_cut=r_cut,
        max_scatter=max_scatter,
        top_outliers=top_outliers,
        min_species_count=min_species_count,
        energy_unit=energy_unit,
        length_unit=length_unit,
    )
    if config.r_cut is None:
        meta_path = Path(config.pred).with_name(f"{Path(config.pred).stem}_meta.json")
        meta = json.loads(meta_path.read_text()) if meta_path.exists() else {}
        if meta.get("r_cut") is None:
            click.echo(
                "[warn] no r_cut (pass --r-cut or regenerate predictions); "
                "skipping min-neighbor-distance diagnostic."
            )

    payload = build_payload(config)
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    payload_path = out / "analysis_payload.json"
    payload_path.write_text(json.dumps(payload, separators=(",", ":")))
    click.echo(f"[info] wrote {payload_path}")


@cli.command()
@click.option(
    "--payload",
    default="error_analysis_results/analysis_payload.json",
    show_default=True,
    type=click.Path(exists=True, dir_okay=False),
    help="analysis_payload.json written by 'misfit analyze'.",
)
@click.option(
    "--out-dir",
    default=None,
    type=click.Path(file_okay=False),
    help="Output directory for report.md and figures/; defaults to the payload's parent.",
)
@click.option(
    "--n-buckets",
    default=10,
    show_default=True,
    help="Quantile buckets for the breakdown figures.",
)
def plot(payload: str, out_dir: str | None, n_buckets: int) -> None:
    """Render the matplotlib report (report.md + figures/) from a payload."""
    from .plot_matplotlib import render_report

    render_report(payload, out_dir, n_buckets)


if __name__ == "__main__":
    cli()
