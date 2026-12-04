"""Tests for error-analysis payload generation."""

from __future__ import annotations

import json

import pandas as pd
import pytest

from misfit.analyze_errors import build_payload


def test_build_payload_contains_core_sections(tmp_path, prediction_json, analyze_args):
    """Payload generation writes the analysis boundary the dashboard consumes."""
    args = analyze_args(
        pred=prediction_json.as_posix(),
        out_dir=tmp_path.as_posix(),
        top_outliers=1,
    )

    payload = build_payload(args)

    # max_scatter is a dashboard rendering choice, not an analysis input.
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


def test_payload_point_metadata_is_aligned(tmp_path, prediction_json, analyze_args):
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


def test_build_payload_accepts_reference_only_input(
    tmp_path, prediction_json, analyze_args
):
    """Input-only datasets still provide reference arrays for data audits."""
    frame = pd.read_json(prediction_json).drop(columns=["pred_energy", "pred_forces"])
    reference_json = tmp_path / "reference.json"
    frame.to_json(reference_json)

    payload = build_payload(
        analyze_args(pred=reference_json.as_posix(), out_dir=str(tmp_path))
    )

    assert payload["provenance"]["structures_analyzed"] == 2
    assert payload["provenance"]["atoms_analyzed"] == 4
    assert payload["energy"]["metrics"] == []
    assert payload["energy"]["outliers"] == []
    assert "pred_per_atom" not in payload["energy"]["plots"]
    assert len(payload["energy"]["plots"]["ref_per_atom"]) == 2
    assert payload["forces"]["metrics"] == []
    assert payload["forces"]["outliers"] == []
    assert payload["forces"]["auto_note"] is None
    assert "pred" not in payload["forces"]["plots"]
    assert "pred_magnitude" not in payload["forces"]["plots"]
    assert len(payload["forces"]["plots"]["ref"]) == 4
    assert payload["findings"] == [
        {
            "severity": "warning",
            "title": "Stress coverage",
            "detail": "Reference stress is available for 0 of 2 structures.",
            "tab": "stress",
            "target": {"kind": "stress_coverage"},
        }
    ]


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

    # With reference magnetic forces only -> reference arrays are available for audits.
    df = pd.read_json(prediction_json)
    df["magnetic_forces"] = [
        [[0.0, 0.0, 0.1], [0.0, 0.0, -0.1]],
        [[0.0, 0.05, 0.0], [0.0, -0.05, 0.0]],
    ]
    mag_ref = tmp_path / "mag_ref.json"
    df.drop(columns=["pred_energy", "pred_forces"]).to_json(mag_ref)

    ref_payload = build_payload(
        analyze_args(pred=mag_ref.as_posix(), out_dir=str(tmp_path))
    )
    ref_plots = ref_payload["magnetic_forces"]["plots"]
    assert ref_payload["magnetic_forces"]["available"] is True
    assert ref_payload["magnetic_forces"]["metrics"] == []
    assert (
        ref_payload["provenance"]["prediction_properties"]["magnetic_forces"] is False
    )
    assert "pred" not in ref_plots
    assert len(ref_plots["ref"]) == 4

    # With reference + predicted magnetic forces -> a forces-shaped, aligned section.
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

    df["pred_magnetic_forces"] = [[1, -1], [1, -1]]
    df.to_json(mag_pred)
    with pytest.raises(ValueError, match="components"):
        build_payload(analyze_args(pred=str(mag_pred)))

    df["magnetic_forces"] = [[[1], [-1]], [[1], [-1]]]
    df["magmom"] = [[-2, 1], [2, -1]]
    df.to_json(mag_pred)
    payload = build_payload(analyze_args(pred=str(mag_pred)))
    assert payload["reference_magmom"]["plots"]["ref"] == [[-2], [1], [2], [-1]]
    assert payload["magnetic_forces"]["metrics"][0]["value"] == 0


def test_stress_summaries_and_identifiers(tmp_path, prediction_json, analyze_args):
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


def test_nearest_distance_across_periodic_boundary(tmp_path, analyze_args):
    cell = [[4, 0, 0], [0, 4, 0], [0, 0, 4]]
    rows = [
        dict(cell=cell, pbc=True, coords=[[0.1, 0, 0], [3.9, 0, 0]]),
        dict(coords=[[0, 0, 0], [0.4, 0, 0]]),
        dict(
            cell=[[0.7, 0, 0], [0, 4, 0], [0, 0, 4]],
            pbc=[True, False, False],
            coords=[[0, 0, 0]],
        ),
    ]
    path = tmp_path / "mixed.json"
    path.write_text(
        json.dumps(
            [
                dict(
                    row,
                    atomic_number=[1] * len(row["coords"]),
                    forces=[[0, 0, 0]] * len(row["coords"]),
                )
                for row in rows
            ]
        )
    )
    payload = build_payload(analyze_args(pred=str(path), r_cut=1.0))
    assert payload["forces"]["plots"]["min_distances"] == pytest.approx(
        [0.2, 0.2, 0.4, 0.4, 0.7]
    )
