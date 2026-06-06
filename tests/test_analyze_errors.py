"""Tests for error-analysis payload generation."""

from __future__ import annotations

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

    assert payload["schema_version"] == 1
    assert payload["provenance"]["structures_analyzed"] == 2
    assert payload["provenance"]["atoms_analyzed"] == 4
    assert {"provenance", "metric_guide", "energy", "forces", "species"} <= set(payload)
    assert len(payload["energy"]["reference_buckets"]) == 2
    assert len(payload["forces"]["reference_magnitude_buckets"]) == 2
    assert payload["energy"]["outliers"][0]["structure"] in {0, 1}
    assert payload["raw_data"]["records"]
