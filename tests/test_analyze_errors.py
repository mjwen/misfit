"""Tests for error-analysis payload generation."""

from __future__ import annotations

import json

import pandas as pd

from misfit.analyze_errors import build_payload


def test_build_payload_contains_core_sections(tmp_path, prediction_json, analyze_args):
    """Payload generation writes the analysis boundary future renderers consume."""
    args = analyze_args(
        pred=prediction_json.as_posix(),
        out_dir=tmp_path.as_posix(),
        top_outliers=1,
    )

    payload = build_payload(args)

    assert payload["schema_version"] == 2
    # max_scatter is a renderer choice (misfit plot), not an analysis input.
    assert "max_scatter" not in payload["config"]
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
    args = analyze_args(pred=prediction_json.as_posix(), out_dir=str(tmp_path))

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


def test_property_specific_huber_deltas_from_metadata(
    tmp_path, prediction_json, analyze_args
):
    """Property-specific Huber transitions drive their matching diagnostics."""
    meta_path = prediction_json.with_name("predictions_meta.json")
    meta_path.write_text(
        json.dumps(
            {
                "loss": {
                    "type": "huber",
                    "delta": {"energy": 0.05, "forces": 1.0, "stress": 2.0},
                }
            }
        )
    )

    payload = build_payload(
        analyze_args(pred=prediction_json.as_posix(), out_dir=str(tmp_path))
    )

    assert payload["config"]["huber_delta"] is None
    assert payload["config"]["huber_deltas"] == {
        "energy": 0.05,
        "forces": 1.0,
        "stress": 2.0,
    }
    energy_saturation = next(
        metric
        for metric in payload["energy"]["metrics"]
        if metric["name"] == "% |err| > delta"
    )
    force_saturation = next(
        metric
        for metric in payload["forces"]["metrics"]
        if metric["name"] == "% components |err| > delta"
    )
    assert energy_saturation["value"] == 100.0
    assert force_saturation["value"] == 0.0


def test_scalar_huber_delta_applies_to_all_properties(
    tmp_path, prediction_json, analyze_args
):
    """A scalar Huber transition remains shared by every property."""
    meta_path = prediction_json.with_name("predictions_meta.json")
    meta_path.write_text(json.dumps({"loss": {"type": "huber", "delta": 0.05}}))

    payload = build_payload(
        analyze_args(pred=prediction_json.as_posix(), out_dir=str(tmp_path))
    )

    assert payload["config"]["huber_delta"] == 0.05
    assert payload["config"]["huber_deltas"] == {
        "energy": 0.05,
        "forces": 0.05,
        "stress": 0.05,
    }


def test_magnetic_forces_section(tmp_path, prediction_json, analyze_args):
    """Magnetic forces are analyzed like forces, but only with a reference column."""
    # No reference magnetic_forces column -> section absent.
    base = build_payload(
        analyze_args(pred=prediction_json.as_posix(), out_dir=str(tmp_path))
    )
    assert base["magnetic_forces"] == {"available": False}

    # With reference + predicted magnetic forces -> a forces-shaped, aligned section.
    df = pd.read_json(prediction_json)
    df["magnetic_forces"] = [
        [[0.0, 0.0, 0.1], [0.0, 0.0, -0.1]],
        [[0.0, 0.05, 0.0], [0.0, -0.05, 0.0]],
    ]
    df["pred_magnetic_forces"] = [
        [[0.0, 0.0, 0.12], [0.0, 0.0, -0.08]],
        [[0.0, 0.04, 0.0], [0.0, -0.06, 0.0]],
    ]
    mag_pred = tmp_path / "mag.json"
    df.to_json(mag_pred)

    payload = build_payload(
        analyze_args(pred=mag_pred.as_posix(), out_dir=str(tmp_path))
    )
    plots = payload["magnetic_forces"]["plots"]
    n = len(plots["ref"])
    assert payload["magnetic_forces"]["available"] is True
    assert n == 4  # 2 structures x 2 atoms
    assert (
        n
        == len(plots["pred"])
        == len(plots["ref_magnitude"])
        == len(plots["structures"])
        == len(plots["atoms"])
    )
    assert payload["units"]["magnetic_force"].endswith("/μB")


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
    args = analyze_args(pred=prediction_json.as_posix(), out_dir=str(tmp_path))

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
