"""Tests for the matplotlib error-analysis renderer."""

from __future__ import annotations

import json

from misfit.analyze_errors import build_payload
from misfit.plot_matplotlib import main as render_matplotlib


def test_matplotlib_renderer_consumes_payload(
    tmp_path, monkeypatch, prediction_json, analyze_args
):
    """The fallback renderer reads payload JSON and writes report/PDF artifacts."""
    payload = build_payload(
        analyze_args(
            [
                "--pred",
                prediction_json.as_posix(),
                "--out-dir",
                tmp_path.as_posix(),
                "--n-buckets",
                "2",
            ]
        )
    )
    payload_path = tmp_path / "analysis_payload.json"
    payload_path.write_text(json.dumps(payload))
    prediction_json.unlink()

    monkeypatch.setattr(
        "sys.argv",
        [
            "plot_matplotlib.py",
            "--payload",
            payload_path.as_posix(),
            "--out-dir",
            tmp_path.as_posix(),
        ],
    )
    render_matplotlib()

    assert (tmp_path / "report.md").exists()
    assert (tmp_path / "figures" / "energy_scatter.pdf").exists()
    assert (tmp_path / "figures" / "forces_scatter.pdf").exists()
