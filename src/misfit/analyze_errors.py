"""Build a backend-neutral error-analysis payload from model predictions.

The payload is the analysis boundary for renderers. It contains provenance, formatted
report tables, computed metrics, bucket summaries, outlier listings, and plot-ready raw
arrays. The matplotlib renderer in ``plot_matplotlib.py`` consumes this payload to
produce the legacy ``report.md`` and PDF figures; future web dashboards should consume
this payload instead of recomputing from ``predictions.json``.

Example::

    python src/misfit/analyze_errors.py \
        --pred error_analysis_results/predictions.json \
        --out-dir error_analysis_results
"""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
from typing import Any

# Index by atomic number; index 0 is a placeholder so SYMBOLS[Z] gives the element.
CHEMICAL_SYMBOLS = (
    "X H He Li Be B C N O F Ne Na Mg Al Si P S Cl Ar K Ca Sc Ti V Cr Mn Fe Co Ni "
    "Cu Zn Ga Ge As Se Br Kr Rb Sr Y Zr Nb Mo Tc Ru Rh Pd Ag Cd In Sn Sb Te I Xe "
    "Cs Ba La Ce Pr Nd Pm Sm Eu Gd Tb Dy Ho Er Tm Yb Lu Hf Ta W Re Os Ir Pt Au Hg "
    "Tl Pb Bi Po At Rn Fr Ra Ac Th Pa U Np Pu Am Cm Bk Cf Es Fm Md No Lr"
).split()


METRIC_GUIDE = [
    "Values are reported in the dataset's native units. No unit conversion is applied.",
    "MAE is mean absolute error; RMSE is root mean squared error; bias mean(P-R) is "
    "the signed prediction-minus-reference mean.",
    "Energy errors are reported per atom. Force MAE/RMSE are reported per component; "
    "force magnitude diagnostics use vector norms.",
    "Quantile buckets use [lo, hi) intervals, except the final bucket includes hi.",
]

STRESS_COMPONENTS = ["xx", "xy", "xz", "yx", "yy", "yz", "zx", "zy", "zz"]


def parse_args() -> argparse.Namespace:
    """Parse command-line arguments."""
    p = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    p.add_argument(
        "--pred",
        required=True,
        help="predictions.json from get_predictions.py (dataset schema + pred_* columns)",
    )
    p.add_argument("--out-dir", default="error_analysis_results")
    p.add_argument("--n-buckets", type=int, default=10, help="Quantile buckets.")
    p.add_argument(
        "--delta",
        type=float,
        default=None,
        help="Override the Huber transition for saturation diagnostics.",
    )
    p.add_argument(
        "--loss-type",
        choices=["auto", "huber", "mae", "mse", "unknown"],
        default="auto",
        help="Training loss type. Default: read the prediction metadata sidecar.",
    )
    p.add_argument(
        "--r-cut",
        type=float,
        default=None,
        help="Neighbor cutoff (Angstrom) for the min-distance diagnostic. "
        "Default: read from the prediction metadata sidecar.",
    )
    p.add_argument(
        "--max-scatter",
        type=int,
        default=None,
        help="Maximum points per matplotlib scatter plot. Default: plot all points.",
    )
    p.add_argument("--top-outliers", type=int, default=12)
    p.add_argument(
        "--min-species-count",
        type=int,
        default=1,
        help="Min atoms of an element to include it in the per-species force table/plot "
        "(default 1 = include every element present).",
    )
    p.add_argument(
        "--energy-unit",
        default="eV",
        help="Dataset energy-unit label for reports and plots; values are not converted.",
    )
    p.add_argument(
        "--length-unit",
        default="Å",
        help="Dataset length-unit label for reports and plots; values are not converted.",
    )

    return p.parse_args()


def symbol_of(z: int) -> str:
    """Chemical symbol for atomic number ``z`` (falls back to ``str(z)``)."""
    return CHEMICAL_SYMBOLS[z] if 0 < z < len(CHEMICAL_SYMBOLS) else str(z)


def quantile_buckets(values, n_buckets: int):
    """Yield ``(lo, hi, mask)`` for ``n_buckets`` equal-count quantile buckets."""
    import torch

    if values.numel() == 0:
        return
    quantiles = torch.linspace(
        0, 1, n_buckets + 1, dtype=values.dtype, device=values.device
    )
    edges = torch.quantile(values, quantiles)
    for i in range(n_buckets):
        lo, hi = edges[i], edges[i + 1]
        mask = (values >= lo) & (values < hi) if i < n_buckets - 1 else (values >= lo)
        if int(mask.sum()) > 0:
            yield float(lo), float(hi), mask


def min_neighbor_distance(coords, cell, pbc, r_cut: float):
    """Each atom's nearest-neighbor distance via carnet's neighbor list.

    Args:
        coords: ``(N, 3)`` Cartesian coordinates.
        cell: ``(3, 3)`` lattice vectors, or ``None`` for non-periodic systems.
        pbc: Length-3 booleans for periodicity per lattice direction.
        r_cut: Neighbor cutoff.

    Returns:
        ``(N,)`` array; ``inf`` for atoms without a neighbor within ``r_cut``.
    """
    import numpy as np
    from carnet.data.neighbor import get_neigh

    coords = np.asarray(coords, dtype=float)
    out = np.full(len(coords), np.inf)

    cell_arr = np.asarray(cell, dtype=float) if cell is not None else None
    if cell_arr is None or cell_arr.ndim != 2 or not np.isfinite(cell_arr).all():
        cell_arr = None
    if cell_arr is None or np.ndim(pbc) == 0:
        pbc_arr = np.array([False, False, False])
    else:
        pbc_arr = np.asarray(pbc).ravel()
        finite = np.isfinite(np.asarray(pbc_arr, dtype=float)).all()
        pbc_arr = (
            pbc_arr.astype(bool)
            if pbc_arr.shape == (3,) and finite
            else (np.array([False, False, False]))
        )

    try:
        edge_index, _, edge_vec, _ = get_neigh(
            coords, r_cut, pbc=pbc_arr, cell=cell_arr
        )
    except RuntimeError:
        return out
    dist = np.linalg.norm(edge_vec, axis=1)
    np.minimum.at(out, edge_index[0], dist)

    return out


def _jsonify(value: Any) -> Any:
    """Convert numpy, pandas, torch, and non-finite values to JSON-safe objects."""
    import numpy as np
    import pandas as pd
    import torch

    if isinstance(value, torch.Tensor):
        return _jsonify(value.detach().cpu().tolist())
    if isinstance(value, np.ndarray):
        return _jsonify(value.tolist())
    if isinstance(value, np.generic):
        return _jsonify(value.item())
    if isinstance(value, pd.Timestamp):
        return value.isoformat()
    if isinstance(value, dict):
        return {str(k): _jsonify(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_jsonify(v) for v in value]
    if isinstance(value, float):
        return value if math.isfinite(value) else None

    return value


def _metric(name: str, value: Any, unit: str | None = None) -> dict[str, Any]:
    return {"name": name, "value": _jsonify(value), "unit": unit}


def _table(
    headers: list[str], rows: list[list[Any]], description: str = ""
) -> dict[str, Any]:
    return {"headers": headers, "rows": _jsonify(rows), "description": description}


def _bucket(label: str, lo: float, hi: float, count: int, metrics: dict[str, Any]):
    return {
        "label": label,
        "lo": _jsonify(lo),
        "hi": _jsonify(hi),
        "count": count,
        "metrics": _jsonify(metrics),
    }


def _finding(
    severity: str,
    title: str,
    detail: str,
    tab: str,
    target: dict[str, Any] | None = None,
):
    return {
        "severity": severity,
        "title": title,
        "detail": detail,
        "tab": tab,
        "target": target or {},
    }


def _stress9(x):
    import numpy as np

    a = np.asarray(x, dtype=float).reshape(-1)

    return a if a.size == 9 else np.full(9, np.nan)


def build_payload(args: argparse.Namespace) -> dict[str, Any]:
    """Build an analysis payload from a prediction dump."""
    import numpy as np
    import pandas as pd
    import torch

    pred_path = Path(args.pred)
    df = pd.read_json(pred_path)
    meta_path = pred_path.with_name(f"{pred_path.stem}_meta.json")
    meta = json.loads(meta_path.read_text()) if meta_path.exists() else {}
    meta_loss = meta.get("loss", {})
    loss_type = (
        str(meta_loss.get("type", "unknown")).lower()
        if args.loss_type == "auto"
        else args.loss_type
    )
    if args.loss_type == "auto" and loss_type == "unknown" and args.delta is not None:
        loss_type = "huber"
    delta = args.delta if args.delta is not None else meta_loss.get("delta")
    huber_delta = float(delta) if loss_type == "huber" and delta is not None else None
    r_cut = args.r_cut if args.r_cut is not None else meta.get("r_cut")

    energy_unit = args.energy_unit
    length_unit = args.length_unit
    energy_atom_unit = f"{energy_unit}/atom"
    force_unit = f"{energy_unit}/{length_unit}"
    stress_unit = f"{energy_unit}/{length_unit}³"

    n_at = torch.tensor([len(c) for c in df["coords"]], dtype=torch.float64)
    e_ref = torch.tensor(df["energy"].to_list(), dtype=torch.float64)
    e_pred = torch.tensor(df["pred_energy"].to_list(), dtype=torch.float64)
    f_ref = torch.cat([torch.tensor(x, dtype=torch.float64) for x in df["forces"]])
    f_pred = torch.cat(
        [torch.tensor(x, dtype=torch.float64) for x in df["pred_forces"]]
    )
    z = torch.cat([torch.tensor(x) for x in df["atomic_number"]])
    struct = torch.repeat_interleave(torch.arange(len(df)), n_at.long())
    atom_index = torch.cat([torch.arange(int(count)) for count in n_at])
    structure_subsets = (
        df["subset"].astype(str).tolist()
        if "subset" in df.columns
        else [None] * len(df)
    )
    atom_subsets = [structure_subsets[int(index)] for index in struct]
    structure_species = [
        sorted({symbol_of(int(atomic_number)) for atomic_number in numbers})
        for numbers in df["atomic_number"]
    ]

    has_cell = "cell" in df.columns
    has_pbc = "pbc" in df.columns
    if r_cut is not None:
        mind = torch.tensor(
            np.concatenate(
                [
                    min_neighbor_distance(
                        row["coords"],
                        row["cell"] if has_cell else None,
                        row["pbc"] if has_pbc else None,
                        r_cut,
                    )
                    for _, row in df.iterrows()
                ]
            )
        )
    else:
        mind = torch.full((int(n_at.sum()),), float("inf"), dtype=torch.float64)

    epa_pred, epa_ref = e_pred / n_at, e_ref / n_at
    e_err = epa_pred - epa_ref
    err = f_pred - f_ref
    fc_err = err.abs().reshape(-1)
    fa_err = err.norm(dim=-1)
    mag_pred, mag_ref = f_pred.norm(dim=-1), f_ref.norm(dim=-1)
    mag_diff = mag_pred - mag_ref
    eps = 1e-9
    fr_hat = f_ref / mag_ref.clamp_min(eps).unsqueeze(-1)
    err_par = (err * fr_hat).sum(-1)
    err_perp = (err - err_par.unsqueeze(-1) * fr_hat).norm(dim=-1)
    cos = (f_pred * fr_hat).sum(-1) / mag_pred.clamp_min(eps)
    angle = torch.rad2deg(torch.arccos(cos.clamp(-1, 1)))
    inv_sqrt3 = 1 / 3**0.5

    energy_size_buckets = []
    for lo, hi, m in quantile_buckets(n_at, args.n_buckets):
        energy_size_buckets.append(
            _bucket(
                f"[{lo:.0f},{hi:.0f}]",
                lo,
                hi,
                int(m.sum()),
                {
                    "mae_per_atom": float(e_err[m].abs().mean()),
                    "rmse_per_atom": float(e_err[m].pow(2).mean().sqrt()),
                    "bias": float(e_err[m].mean()),
                },
            )
        )
    energy_ref_buckets = []
    for lo, hi, m in quantile_buckets(epa_ref, args.n_buckets):
        metrics = {
            "mae_per_atom": float(e_err[m].abs().mean()),
            "rmse_per_atom": float(e_err[m].pow(2).mean().sqrt()),
            "bias": float(e_err[m].mean()),
        }
        if huber_delta is not None:
            metrics["pct_abs_err_gt_delta"] = float(
                100 * (e_err[m].abs() > huber_delta).float().mean()
            )
        energy_ref_buckets.append(
            _bucket(f"[{lo:.4f},{hi:.4f})", lo, hi, int(m.sum()), metrics)
        )

    energy_order = e_err.abs().argsort(descending=True)[: args.top_outliers]
    energy_outliers = [
        {
            "structure": int(i),
            "n_atoms": int(n_at[i]),
            "ref_energy_per_atom": float(epa_ref[i]),
            "error_per_atom": float(e_err[i]),
        }
        for i in energy_order
    ]

    sig = mag_ref > 0.1
    force_metrics = [
        _metric("per-component MAE", float(fc_err.mean()), force_unit),
        _metric("per-component RMSE", float(fc_err.pow(2).mean().sqrt()), force_unit),
        _metric("magnitude bias mean(|Fp|-|Fr|)", float(mag_diff.mean()), force_unit),
        _metric(
            "magnitude MAE mean(||Fp|-|Fr||)", float(mag_diff.abs().mean()), force_unit
        ),
        _metric(
            "mean angle, |F_ref|>0.1",
            float(angle[sig].mean()) if int(sig.sum()) else None,
            "deg",
        ),
    ]
    if huber_delta is not None:
        force_metrics.insert(
            -1,
            _metric(
                "% components |err| > delta",
                float(100 * (fc_err > huber_delta).float().mean()),
                "%",
            ),
        )

    force_buckets = []
    force_bucket_masks = []
    for lo, hi, m in quantile_buckets(mag_ref, args.n_buckets):
        angle_mask = m & sig
        force_buckets.append(
            _bucket(
                f"[{lo:.2f},{hi:.2f})",
                lo,
                hi,
                int(m.sum()),
                {
                    "mae": float(fa_err[m].mean() * inv_sqrt3),
                    "mag_bias": float(mag_diff[m].mean()),
                    "mag_mae": float(mag_diff[m].abs().mean()),
                    "angle": float(angle[angle_mask].mean())
                    if int(angle_mask.sum())
                    else None,
                    "abs_parallel": float(err_par[m].abs().mean()),
                    "perpendicular": float(err_perp[m].mean()),
                },
            )
        )
        force_bucket_masks.append(m)

    b0 = float(mag_diff[force_bucket_masks[0]].mean()) if force_bucket_masks else 0.0
    b1 = float(mag_diff[force_bucket_masks[-1]].mean()) if force_bucket_masks else 0.0
    note = (
        "magnitude **shrinkage** (overshoots small forces, undershoots large)"
        if b0 > 0 > b1
        else "systematic undershoot"
        if b1 < 0
        else "systematic overshoot"
    )
    force_note = (
        f"magnitude bias runs {b0:+.6f} → {b1:+.6f} {force_unit} from smallest "
        f"to largest |F_ref| → {note}."
    )

    force_order = fa_err.argsort(descending=True)[: args.top_outliers]
    force_outliers = [
        {
            "structure": int(struct[i]),
            "atom": int(atom_index[i]),
            "atomic_number": int(z[i]),
            "symbol": symbol_of(int(z[i])),
            "ref_force_magnitude": float(mag_ref[i]),
            "force_error_magnitude": float(fa_err[i]),
            "min_distance": float(mind[i]) if torch.isfinite(mind[i]) else None,
        }
        for i in force_order
    ]

    species_rows = []
    for zz in z.unique().tolist():
        m = z == zz
        cnt = int(m.sum())
        if cnt < args.min_species_count:
            continue
        species_rows.append(
            {
                "atomic_number": int(zz),
                "symbol": symbol_of(int(zz)),
                "count": cnt,
                "bias": float(err[m].mean()),
                "mae": float(err[m].abs().mean()),
            }
        )
    species_rows.sort(key=lambda r: r["atomic_number"])

    subsets = None
    if "subset" in df.columns:
        struct_subset = np.array(df["subset"].astype(str).tolist(), dtype=object)
        atom_subset = struct_subset[struct.numpy()]
        subset_rows = []
        for sub in sorted(set(struct_subset.tolist())):
            sm = torch.tensor(struct_subset == sub)
            am = torch.tensor(atom_subset == sub)
            subset_rows.append(
                {
                    "subset": sub,
                    "structures": int(sm.sum()),
                    "atoms": int(am.sum()),
                    "energy_mae_per_atom": float(e_err[sm].abs().mean()),
                    "energy_bias_per_atom": float(e_err[sm].mean()),
                    "force_mae": float(err[am].abs().mean()),
                    "force_mag_bias": float(mag_diff[am].mean()),
                }
            )
        subsets = {
            "description": "Per-subset errors when the prediction dataset has a subset column.",
            "rows": subset_rows,
        }

    has_stress_columns = "pred_stress" in df.columns and "stress" in df.columns
    stress = {"available": False, "reference_count": 0, "total_structures": len(df)}
    if has_stress_columns:
        s_ref_all = torch.tensor(
            np.stack([_stress9(x) for x in df["stress"]]), dtype=torch.float64
        )
        s_pred_all = torch.tensor(
            np.stack([_stress9(x) for x in df["pred_stress"]]), dtype=torch.float64
        )
        finite = torch.isfinite(s_ref_all).all(1) & torch.isfinite(s_pred_all).all(1)
        s_ref, s_pred = s_ref_all[finite], s_pred_all[finite]
        if int(finite.sum()) > 0:
            serr = (s_pred - s_ref).reshape(-1)
            finite_structures = torch.arange(len(df))[finite]
            stress_structures = torch.repeat_interleave(finite_structures, 9)
            stress_components = STRESS_COMPONENTS * int(finite.sum())
            stress_metrics = [
                _metric("per-component MAE", float(serr.abs().mean()), stress_unit),
                _metric(
                    "per-component RMSE", float(serr.pow(2).mean().sqrt()), stress_unit
                ),
                _metric("bias mean(P-R)", float(serr.mean()), stress_unit),
            ]
            if huber_delta is not None:
                stress_metrics.append(
                    _metric(
                        "% |err| > delta",
                        float(100 * (serr.abs() > huber_delta).float().mean()),
                        "%",
                    )
                )
            stress_component_rows = []
            for component_index, component in enumerate(STRESS_COMPONENTS):
                component_error = s_pred[:, component_index] - s_ref[:, component_index]
                stress_component_rows.append(
                    {
                        "component": component,
                        "count": int(component_error.numel()),
                        "mae": float(component_error.abs().mean()),
                        "rmse": float(component_error.pow(2).mean().sqrt()),
                        "bias": float(component_error.mean()),
                    }
                )
            stress_order = serr.abs().argsort(descending=True)[: args.top_outliers]
            stress_outliers = [
                {
                    "structure": int(stress_structures[i]),
                    "component": stress_components[int(i)],
                    "reference": float(s_ref.reshape(-1)[i]),
                    "prediction": float(s_pred.reshape(-1)[i]),
                    "residual": float(serr[i]),
                }
                for i in stress_order
            ]
            stress = {
                "available": True,
                "reference_count": int(finite.sum()),
                "total_structures": len(df),
                "metrics": stress_metrics,
                "component_rows": stress_component_rows,
                "outliers": stress_outliers,
                "plots": {
                    "ref_components": _jsonify(s_ref.reshape(-1)),
                    "pred_components": _jsonify(s_pred.reshape(-1)),
                    "residual_components": _jsonify(serr),
                    "structures": _jsonify(stress_structures),
                    "components": stress_components,
                },
            }

    fm = torch.isfinite(mind)
    numerical_buckets = []
    if int(fm.sum()) > 0:
        for lo, hi, m in quantile_buckets(mind[fm], args.n_buckets):
            numerical_buckets.append(
                _bucket(
                    f"[{lo:.2f},{hi:.2f})",
                    lo,
                    hi,
                    int(m.sum()),
                    {"force_mae": float(fa_err[fm][m].mean() * inv_sqrt3)},
                )
            )

    n_bad_forces = int(torch.isnan(f_pred).sum() + torch.isinf(f_pred).sum())
    findings = []
    if n_bad_forces:
        findings.append(
            _finding(
                "critical",
                "Non-finite predicted forces",
                f"{n_bad_forces} predicted force components are NaN or infinite.",
                "overview",
                {"kind": "numerical_health"},
            )
        )
    findings.append(
        _finding(
            "warning" if note != "systematic overshoot" else "info",
            f"Force {note.replace('**', '')}",
            force_note.replace("**", ""),
            "forces",
            {"kind": "force_magnitude"},
        )
    )
    if species_rows:
        worst_species = max(species_rows, key=lambda row: row["mae"])
        findings.append(
            _finding(
                "warning",
                f"{worst_species['symbol']} has the largest force MAE",
                f"Per-component MAE is {worst_species['mae']:.6f} {force_unit}.",
                "forces",
                {"kind": "species", "value": worst_species["symbol"]},
            )
        )
    if energy_ref_buckets:
        worst_energy_bucket = max(
            energy_ref_buckets, key=lambda bucket: bucket["metrics"]["mae_per_atom"]
        )
        findings.append(
            _finding(
                "warning",
                "Worst energy reference range",
                f"{worst_energy_bucket['label']} has MAE "
                f"{worst_energy_bucket['metrics']['mae_per_atom']:.6f} "
                f"{energy_atom_unit}.",
                "energy",
                {
                    "kind": "energy_reference_bucket",
                    "value": worst_energy_bucket["label"],
                },
            )
        )
    findings.append(
        _finding(
            "info" if stress["available"] else "warning",
            "Stress coverage",
            f"Reference stress is available for {stress['reference_count']} of "
            f"{stress['total_structures']} structures.",
            "stress",
            {"kind": "stress_coverage"},
        )
    )

    payload = {
        "schema_version": 2,
        "provenance": {
            "predictions": str(pred_path),
            "checkpoint": meta.get("checkpoint"),
            "test_json": meta.get("test_json"),
            "n_sampled": meta.get("n_sampled"),
            "n_total": meta.get("n_total"),
            "n_dropped_unsupported": meta.get("n_dropped_unsupported", 0),
            "structures_analyzed": len(df),
            "atoms_analyzed": int(len(z)),
        },
        "config": {
            "n_buckets": args.n_buckets,
            "delta": args.delta,
            "loss_type_requested": args.loss_type,
            "loss_type": loss_type,
            "huber_delta": huber_delta,
            "r_cut": r_cut,
            "max_scatter": args.max_scatter,
            "top_outliers": args.top_outliers,
            "min_species_count": args.min_species_count,
        },
        "units": {
            "energy": energy_unit,
            "length": length_unit,
            "energy_per_atom": energy_atom_unit,
            "force": force_unit,
            "stress": stress_unit,
        },
        "metric_guide": METRIC_GUIDE,
        "findings": findings,
        "energy": {
            "metrics": [
                _metric("MAE/atom", float(e_err.abs().mean()), energy_atom_unit),
                _metric(
                    "RMSE/atom", float(e_err.pow(2).mean().sqrt()), energy_atom_unit
                ),
                _metric("bias mean(P-R)", float(e_err.mean()), energy_atom_unit),
                *(
                    [
                        _metric(
                            "% |err| > delta",
                            float(100 * (e_err.abs() > huber_delta).float().mean()),
                            "%",
                        )
                    ]
                    if huber_delta is not None
                    else []
                ),
            ],
            "structure_size_buckets": energy_size_buckets,
            "reference_buckets": energy_ref_buckets,
            "outliers": energy_outliers,
            "plots": {
                "ref_per_atom": _jsonify(epa_ref),
                "pred_per_atom": _jsonify(epa_pred),
                "n_atoms": _jsonify(n_at.long()),
                "structures": list(range(len(df))),
                "species": structure_species,
                **({"subsets": structure_subsets} if "subset" in df.columns else {}),
            },
        },
        "forces": {
            "metrics": force_metrics,
            "reference_magnitude_buckets": force_buckets,
            "auto_note": force_note,
            "outliers": force_outliers,
            "plots": {
                "ref": _jsonify(f_ref),
                "pred": _jsonify(f_pred),
                "ref_magnitude": _jsonify(mag_ref),
                "pred_magnitude": _jsonify(mag_pred),
                "structures": _jsonify(struct),
                "atoms": _jsonify(atom_index),
                "atomic_numbers": _jsonify(z),
                "symbols": [symbol_of(int(atomic_number)) for atomic_number in z],
                **({"subsets": atom_subsets} if "subset" in df.columns else {}),
                **({"min_distances": _jsonify(mind)} if r_cut is not None else {}),
            },
        },
        "species": {
            "min_count": args.min_species_count,
            "rows": species_rows,
        },
        "subsets": subsets,
        "stress": stress,
        "numerical_health": {
            "nan_inf_predicted_forces": n_bad_forces,
            "min_distance_buckets": numerical_buckets,
        },
        "raw_data": {
            "records": _jsonify(df.to_dict(orient="records")),
            "meta": _jsonify(meta),
        },
    }

    return _jsonify(payload)


def main() -> None:
    """Write ``analysis_payload.json`` from a prediction dump."""
    args = parse_args()
    if args.r_cut is None:
        pred_path = Path(args.pred)
        meta_path = pred_path.with_name(f"{pred_path.stem}_meta.json")
        meta = json.loads(meta_path.read_text()) if meta_path.exists() else {}
        if meta.get("r_cut") is None:
            print(
                "[warn] no r_cut (pass --r-cut or regenerate predictions); "
                "skipping min-neighbor-distance diagnostic."
            )

    payload = build_payload(args)
    out = Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    payload_path = out / "analysis_payload.json"
    payload_path.write_text(json.dumps(payload, separators=(",", ":")))
    print(f"[info] wrote {payload_path}")


if __name__ == "__main__":
    main()
