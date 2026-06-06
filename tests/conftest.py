"""Shared fixtures for error-analysis tests."""

from __future__ import annotations

import pandas as pd
import pytest


@pytest.fixture
def prediction_json(tmp_path):
    """Write a tiny prediction JSON with energy, force, and subset data."""
    pred = tmp_path / "predictions.json"
    df = pd.DataFrame(
        [
            {
                "coords": [[0, 0, 0], [1, 0, 0]],
                "atomic_number": [14, 14],
                "energy": -2.0,
                "pred_energy": -1.8,
                "forces": [[0.1, 0.0, 0.0], [-0.1, 0.0, 0.0]],
                "pred_forces": [[0.12, 0.01, 0.0], [-0.08, -0.01, 0.0]],
                "subset": "bulk",
            },
            {
                "coords": [[0, 0, 0], [0, 1, 0]],
                "atomic_number": [8, 12],
                "energy": -1.0,
                "pred_energy": -1.1,
                "forces": [[0.0, 0.2, 0.0], [0.0, -0.2, 0.0]],
                "pred_forces": [[0.0, 0.18, 0.02], [0.0, -0.22, -0.02]],
                "subset": "surface",
            },
        ]
    )
    df.to_json(pred)

    return pred


@pytest.fixture
def analyze_args(monkeypatch):
    """Parse analyze_errors CLI args from an argv list."""

    def _parse(argv):
        from misfit.analyze_errors import parse_args

        monkeypatch.setattr("sys.argv", ["analyze_errors.py", *argv])

        return parse_args()

    return _parse
