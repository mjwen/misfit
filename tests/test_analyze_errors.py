"""Tests for error-analysis payload generation."""

from __future__ import annotations

import pandas as pd

from misfit.analyze_errors import build_payload


def test_build_payload_contains_core_sections(tmp_path, prediction_json, analyze_args):
    """Payload generation writes the analysis boundary future renderers consume."""
    args = analyze_args(
        [
            "--pred",
            prediction_json.as_posix(),
            "--out-dir",
            tmp_path.as_posix(),
            "--n-buckets",
            "2",
            "--top-outliers",
            "1",
        ]
    )

    payload = build_payload(args)

    assert payload["schema_version"] == 2
    assert payload["config"]["max_scatter"] is None
    assert payload["provenance"]["structures_analyzed"] == 2
    assert payload["provenance"]["atoms_analyzed"] == 4
    assert {
        "provenance",
        "metric_guide",
        "findings",
        "energy",
        "forces",
    } <= set(payload)
    # Breakdown buckets are computed client-side; the payload only carries the raw
    # plot arrays. n_atoms feeds the dashboard's structure-size bucketing.
    assert len(payload["energy"]["plots"]["n_atoms"]) == len(
        payload["energy"]["plots"]["ref_per_atom"]
    )
    assert payload["energy"]["outliers"][0]["structure"] in {0, 1}
    assert payload["raw_data"]["records"]
    assert {
        "coords",
        "atomic_number",
        "energy",
        "pred_energy",
        "forces",
        "pred_forces",
        "subset",
    } <= set(payload["raw_data"]["records"][0])


def test_schema_v2_point_metadata_is_aligned(tmp_path, prediction_json, analyze_args):
    """Plot points carry the identifiers needed for linked dashboard selections."""
    args = analyze_args(
        ["--pred", prediction_json.as_posix(), "--out-dir", str(tmp_path)]
    )

    payload = build_payload(args)
    energy = payload["energy"]["plots"]
    forces = payload["forces"]["plots"]

    assert len(energy["ref_per_atom"]) == len(energy["structures"])
    assert len(energy["ref_per_atom"]) == len(energy["subsets"])
    assert len(energy["ref_per_atom"]) == len(energy["species"])
    assert len(forces["ref_magnitude"]) == len(forces["structures"])
    assert len(forces["ref_magnitude"]) == len(forces["atoms"])
    assert len(forces["ref_magnitude"]) == len(forces["atomic_numbers"])
    assert len(forces["ref_magnitude"]) == len(forces["subsets"])
    assert "min_distances" not in forces
    assert forces["symbols"] == ["Si", "Si", "O", "Mg"]
    assert {"severity", "title", "detail", "tab", "target"} <= set(
        payload["findings"][0]
    )
    assert payload["stress"] == {
        "available": False,
        "reference_count": 0,
        "total_structures": 2,
    }


def test_schema_v2_stress_summaries_and_identifiers(
    tmp_path, prediction_json, analyze_args
):
    """Stress summaries expose all tensor components and linked point identifiers."""
    frame = pd.read_json(prediction_json)
    frame["stress"] = [
        [1.0, 0.1, 0.2, 0.1, 2.0, 0.3, 0.2, 0.3, 3.0],
        [2.0, 0.2, 0.4, 0.2, 4.0, 0.6, 0.4, 0.6, 6.0],
    ]
    frame["pred_stress"] = [
        [1.1, 0.1, 0.3, 0.2, 1.9, 0.3, 0.1, 0.4, 3.2],
        [1.8, 0.1, 0.4, 0.3, 4.2, 0.5, 0.5, 0.6, 5.8],
    ]
    frame.to_json(prediction_json)
    args = analyze_args(
        ["--pred", prediction_json.as_posix(), "--out-dir", str(tmp_path)]
    )

    payload = build_payload(args)
    stress = payload["stress"]

    assert stress["available"] is True
    assert stress["reference_count"] == 2
    # Per-component bars are derived client-side from residual_components; the payload
    # carries the raw component arrays plus summary metrics.
    assert {m["name"] for m in stress["metrics"]} >= {
        "per-component MAE",
        "per-component RMSE",
        "MBE mean(P-R)",
    }
    assert len(stress["plots"]["residual_components"]) == 18
    assert len(stress["plots"]["ref_components"]) == 18
    assert len(stress["plots"]["structures"]) == 18
    assert stress["plots"]["components"][:9] == [
        "xx",
        "xy",
        "xz",
        "yx",
        "yy",
        "yz",
        "zx",
        "zy",
        "zz",
    ]
    assert stress["outliers"][0]["component"] in stress["plots"]["components"]
