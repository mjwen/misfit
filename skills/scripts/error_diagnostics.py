"""Reusable diagnostic helpers for the misfit prediction-aware skills.

These wrap the re-derivations that the ``with_predictions`` playbooks ask for
but that ``analysis_payload.json`` does not already carry: per-structure error
ranking, outlier ranking, PBC minimum interatomic distance, and a per-atom
magnetic-moment-versus-error table.

All functions take a list of *records*, where a record is a dict with the
schema produced by ``get_predictions*.py`` (and stored under
``analysis_payload.json`` -> ``raw_data.records``): keys ``atomic_number``,
``coords``, ``cell``, ``energy``, ``forces``, ``stress``, optional ``magmom``,
plus the corresponding ``pred_energy``, ``pred_forces``, ``pred_stress``.

Uses NumPy and Misfit’s neighbor search. It is a helper module (not part of the
installed ``misfit`` package); import it by adding ``skills/scripts`` to the
path. Example::

    import sys

    sys.path.insert(0, "skills/scripts")
    from error_diagnostics import load_records, per_structure_errors

    recs = load_records("error_analysis_results/analysis_payload.json")
    tbl = per_structure_errors(recs)  # list of dicts, one per structure
    worst = rank_outliers(tbl, key="f_mae")[:10]  # top-10 by force MAE
"""

from __future__ import annotations

import json
from typing import Any

import numpy as np


def load_records(path: str) -> list[dict[str, Any]]:
    """Load prediction records from an analysis payload or a raw prediction dump.

    Accepts either ``analysis_payload.json`` (reads ``raw_data.records``) or a
    standalone ``*_predictions.json`` written as a list/orient-table of records.
    """
    with open(path) as fh:
        obj = json.load(fh)
    if isinstance(obj, dict) and "raw_data" in obj:
        return list(obj["raw_data"]["records"])
    if isinstance(obj, dict) and "records" in obj:
        return list(obj["records"])
    if isinstance(obj, list):
        return obj
    # pandas to_json(orient="columns"): dict of column -> {idx: value}
    if isinstance(obj, dict) and "atomic_number" in obj:
        cols = list(obj.keys())
        idx = list(obj[cols[0]].keys())
        return [{c: obj[c][i] for c in cols} for i in idx]
    raise ValueError(f"unrecognized prediction file schema: {path}")


def _moment_component(magmom: np.ndarray) -> np.ndarray:
    """Per-atom scalar moment: signed x-projection if collinear, else vector norm."""
    m = np.asarray(magmom, dtype=float)
    if m.ndim == 1:
        return m
    yz = np.abs(m[:, 1:]).max() if m.shape[1] >= 3 else 0.0
    if yz < 1e-8:  # collinear along x -> keep the sign
        return m[:, 0]
    return np.linalg.norm(m, axis=1)


def per_structure_errors(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Per-structure energy/force/stress error metrics plus max atomic moment.

    Returns one dict per structure with keys: ``struct``, ``n_atoms``,
    ``e_mae_per_atom``, ``f_mae``, ``f_max``, ``s_mae``, ``e_per_atom`` and,
    when ``magmom`` is present, ``max_moment``.
    """
    out = []
    for k, r in enumerate(records):
        z = np.asarray(r["atomic_number"])
        n = len(z)
        row: dict[str, Any] = {"struct": k, "n_atoms": n}
        if "pred_energy" in r and r.get("energy") is not None:
            row["e_per_atom"] = float(r["energy"]) / n
            row["e_mae_per_atom"] = (
                abs(float(r["pred_energy"]) - float(r["energy"])) / n
            )
        if "pred_forces" in r and r.get("forces") is not None:
            F = np.asarray(r["forces"], float)
            Fp = np.asarray(r["pred_forces"], float)
            row["f_mae"] = float(np.mean(np.abs(Fp - F)))
            row["f_max"] = float(np.max(np.abs(Fp - F)))
        if "pred_stress" in r and r.get("stress") is not None:
            S = np.asarray(r["stress"], float)
            Sp = np.asarray(r["pred_stress"], float)
            row["s_mae"] = float(np.mean(np.abs(Sp - S)))
        if r.get("magmom") is not None:
            row["max_moment"] = float(_moment_component(r["magmom"]).max())
        out.append(row)
    return out


def rank_outliers(
    table: list[dict[str, Any]],
    key: str,
    top: int | None = None,
    ascending: bool = False,
) -> list[dict[str, Any]]:
    """Sort a ``per_structure_errors`` table by ``key`` (worst first by default)."""
    ranked = sorted(
        (r for r in table if key in r), key=lambda r: r[key], reverse=not ascending
    )
    return ranked[:top] if top else ranked


def min_distance_pbc(coords, cell, pbc, r_cut=None) -> tuple[float, tuple[int, int]]:
    """Return the closest atom pair (including periodic images) and its distance.

    Pass the record's periodic flags. With a cutoff, an empty search returns
    infinity and (-1, -1). Without one, expand the search to the nearest pair.
    """
    from misfit.neighbors import neighbor_pairs

    periodic = (
        np.ndim(cell) == 2
        and pbc is not None
        and np.isfinite(pbc).all()
        and np.any(pbc)
    )
    if not len(coords) or (len(coords) == 1 and not periodic):
        return np.inf, (-1, -1)
    cutoff = 2.0 if r_cut is None else r_cut
    while True:
        centers, neighbors, distances = neighbor_pairs(coords, cell, pbc, cutoff)
        if len(distances):
            k = distances.argmin()

            return float(distances[k]), (int(centers[k]), int(neighbors[k]))
        if r_cut is not None:
            return np.inf, (-1, -1)
        cutoff *= 2


def moment_error_table(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Per-atom moment vs force error, flat across all structures.

    Returns one dict per atom with keys ``struct``, ``atom``, ``atomic_number``,
    ``moment``, ``force_error``, plus a dataset-level ``moment_z`` (z-score of the
    atomic moment within its own element). Sort by ``force_error`` or filter on
    high ``moment_z`` to find out-of-distribution magnetic sites.
    """
    rows: list[dict[str, Any]] = []
    for k, r in enumerate(records):
        if r.get("magmom") is None:
            continue
        z = np.asarray(r["atomic_number"])
        mom = _moment_component(r["magmom"])
        dF = None
        if "pred_forces" in r and r.get("forces") is not None:
            dF = np.linalg.norm(
                np.asarray(r["pred_forces"], float) - np.asarray(r["forces"], float),
                axis=1,
            )
        for a in range(len(z)):
            rows.append(
                {
                    "struct": k,
                    "atom": a,
                    "atomic_number": int(z[a]),
                    "moment": float(mom[a]),
                    "force_error": (float(dF[a]) if dF is not None else None),
                }
            )
    # per-element z-score of the moment
    by_elem: dict[int, list[float]] = {}
    for row in rows:
        by_elem.setdefault(row["atomic_number"], []).append(row["moment"])
    stats = {
        el: (float(np.mean(v)), float(np.std(v)) or 1.0) for el, v in by_elem.items()
    }
    for row in rows:
        mu, sd = stats[row["atomic_number"]]
        row["moment_z"] = (row["moment"] - mu) / sd
    return rows
