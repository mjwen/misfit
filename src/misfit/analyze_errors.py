"""Build a dashboard analysis payload from reference data or model predictions.

The payload is the analysis boundary for the web dashboard. It contains provenance,
computed metrics, audit summaries, outlier listings, and plot-ready arrays so the
dashboard can stay fast and avoid recomputing from the source JSON.

Example::

    misfit analyze \
        --pred error_analysis_results/predictions.json \
        --out-dir error_analysis_results
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Any

# ASE's chemical_symbols table (index = atomic number, [0] = "X"), loaded lazily by
# symbol_of so importing this module stays free of the scientific stack.
_CHEMICAL_SYMBOLS: tuple[str, ...] = ()


METRIC_GUIDE = [
    "Values are reported in the dataset's native units. No unit conversion is applied.",
    "MAE is mean absolute error; RMSE is root mean squared error; MBE (mean bias "
    "error) is the signed prediction-minus-reference mean.",
    "Energy errors are reported per atom. Force MAE/RMSE are reported per component; "
    "force magnitude diagnostics use vector norms.",
    "Quantile buckets use [lo, hi) intervals, except the final bucket includes hi.",
]

STRESS_COMPONENTS = ["xx", "xy", "xz", "yx", "yy", "yz", "zx", "zy", "zz"]

# Bucket count for the server-side diagnostics that ship in the payload. Detailed
# interactive buckets are computed client-side in the dashboard.
DIAGNOSTIC_BUCKETS = 10


@dataclass
class AnalyzeConfig:
    """Inputs for :func:`build_payload`, mirroring the ``misfit analyze`` CLI options.

    Args:
        pred: Path to input JSON with reference data and optional predictions.
        out_dir: Directory the CLI writes ``analysis_payload.json`` into.
        delta: Override the Huber transition for saturation diagnostics.
        loss_type: Training loss type; ``"auto"`` reads the prediction metadata sidecar.
        r_cut: Neighbor cutoff (length units) for the min-distance diagnostic; ``None``
            reads the sidecar.
        top_outliers: Number of largest-residual records to list.
        min_species_count: Minimum atoms of an element to include it in per-species rows.
        energy_unit: Energy-unit label for the dashboard; values are not converted.
        length_unit: Length-unit label for the dashboard; values are not converted.
    """

    pred: str
    out_dir: str = "error_analysis_results"
    delta: float | None = None
    loss_type: str = "auto"
    r_cut: float | None = None
    top_outliers: int = 12
    min_species_count: int = 1
    energy_unit: str = "eV"
    length_unit: str = "Å"


def symbol_of(z: int) -> str:
    """Chemical symbol for atomic number ``z`` (falls back to ``str(z)``).

    Backed by ASE's ``chemical_symbols`` table, imported lazily and cached on first
    use so the module imports cheaply (e.g. for ``--help``).
    """
    global _CHEMICAL_SYMBOLS
    if not _CHEMICAL_SYMBOLS:
        from ase.data import chemical_symbols

        _CHEMICAL_SYMBOLS = tuple(chemical_symbols)

    return _CHEMICAL_SYMBOLS[z] if 0 < z < len(_CHEMICAL_SYMBOLS) else str(z)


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
    """Each atom's nearest-neighbor distance within the cutoff using matscipy.

    Args:
        coords: ``(N, 3)`` Cartesian coordinates.
        cell: ``(3, 3)`` lattice vectors, or ``None`` for non-periodic systems.
        pbc: Length-3 booleans for periodicity per lattice direction.
        r_cut: Neighbor cutoff.

    Returns:
        ``(N,)`` array; ``inf`` for atoms without a neighbor within ``r_cut``.
    """
    import numpy as np

    from misfit.neighbors import neighbor_pairs

    out = np.full(len(coords), np.inf)
    centers, _, distances = neighbor_pairs(coords, cell, pbc, r_cut)
    np.minimum.at(out, centers, distances)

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


def _mae(errors) -> float:
    """Mean absolute error of a tensor of (predicted − reference) values."""
    return float(errors.abs().mean())


def _rmse(errors) -> float:
    """Root-mean-square error of a tensor of (predicted − reference) values."""
    return float(errors.pow(2).mean().sqrt())


def _mbe(errors) -> float:
    """Mean bias error (signed mean) of a tensor of (predicted − reference) values."""
    return float(errors.mean())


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


def _huber_deltas(loss_type: str, delta: Any) -> dict:
    """Normalize scalar or per-property Huber transitions."""
    if loss_type != "huber" or delta is None:
        return {}
    if isinstance(delta, dict):
        return {
            name: value
            for name, value in delta.items()
            if name in {"energy", "forces", "stress"} and value is not None
        }
    value = float(delta)

    return {name: value for name in ("energy", "forces", "stress")}


def _huber_saturation(error, reference, delta):
    """Percentage of components outside their reference-dependent quadratic region."""
    import torch

    if isinstance(delta, dict):
        bins = torch.bucketize(
            reference.abs(), reference.new_tensor(delta["threshold"]), right=True
        )
        delta = reference.new_tensor(delta["delta"])[bins]

    return float(100 * (error.abs() > delta).float().mean())


def _atomic_magnetic_values(column, atom_counts):
    """Align scalar or vector values with each structure's atoms before concatenation."""
    import torch

    values = []
    for index, (row, count) in enumerate(zip(column, atom_counts, strict=True)):
        tensor = torch.as_tensor(row, dtype=torch.float64)
        if tensor.ndim == 1:
            tensor = tensor.unsqueeze(-1)
        if tensor.shape not in ((count, 1), (count, 3)):
            raise ValueError(
                f"{column.name} at structure {index} requires one scalar or vector per atom."
            )
        if values and tensor.shape[1] != values[0].shape[1]:
            raise ValueError(f"{column.name} mixes scalar and vector structures.")
        values.append(tensor)

    return torch.cat(values)


def build_payload(args: AnalyzeConfig) -> dict[str, Any]:
    """Build an analysis payload from a prediction dump."""
    import numpy as np
    import pandas as pd
    import torch

    pred_path = Path(args.pred)
    df = pd.read_json(pred_path, dtype={"pbc": object})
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
    huber_deltas = _huber_deltas(loss_type, delta)
    energy_huber_delta = huber_deltas.get("energy")
    force_huber_delta = huber_deltas.get("forces")
    stress_huber_delta = huber_deltas.get("stress")
    r_cut = args.r_cut if args.r_cut is not None else meta.get("r_cut")

    energy_unit = args.energy_unit
    length_unit = args.length_unit
    energy_atom_unit = f"{energy_unit}/atom"
    force_unit = f"{energy_unit}/{length_unit}"
    stress_unit = f"{energy_unit}/{length_unit}³"
    magnetic_force_unit = f"{energy_unit}/μB"
    magmom_unit = "μB"

    has_energy = "energy" in df.columns
    has_energy_predictions = has_energy and "pred_energy" in df.columns
    has_forces = "forces" in df.columns
    has_force_predictions = has_forces and "pred_forces" in df.columns

    structure_count = len(df)
    atom_counts = [len(numbers) for numbers in df["atomic_number"]]
    atom_count = sum(atom_counts)
    n_at = torch.tensor(atom_counts, dtype=torch.float64)
    e_ref = (
        torch.tensor(df["energy"].to_list(), dtype=torch.float64)
        if has_energy
        else None
    )
    e_pred = (
        torch.tensor(df["pred_energy"].to_list(), dtype=torch.float64)
        if has_energy_predictions
        else None
    )
    f_ref = (
        torch.cat([torch.tensor(x, dtype=torch.float64) for x in df["forces"]])
        if has_forces
        else None
    )
    f_pred = (
        torch.cat([torch.tensor(x, dtype=torch.float64) for x in df["pred_forces"]])
        if has_force_predictions
        else None
    )
    z = torch.cat([torch.tensor(x) for x in df["atomic_number"]])
    struct = torch.repeat_interleave(torch.arange(structure_count), n_at.long())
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
    atom_symbols = [symbol_of(int(atomic_number)) for atomic_number in z]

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
        mind = torch.full((atom_count,), float("inf"), dtype=torch.float64)

    atom_plot_metadata = {
        "structures": _jsonify(struct),
        "atoms": _jsonify(atom_index),
        "atomic_numbers": _jsonify(z),
        "symbols": atom_symbols,
        **({"subsets": atom_subsets} if "subset" in df.columns else {}),
        **({"min_distances": _jsonify(mind)} if r_cut is not None else {}),
    }

    eps = 1e-9
    inv_sqrt3 = 1 / 3**0.5  # per-component MAE = atom-error norm / √3

    epa_ref = e_ref / n_at if e_ref is not None else None
    epa_pred = e_pred / n_at if e_pred is not None else None
    e_err = epa_pred - epa_ref if epa_pred is not None and epa_ref is not None else None
    err = f_pred - f_ref if f_pred is not None and f_ref is not None else None
    fa_err = err.norm(dim=-1) if err is not None else None
    mag_ref = f_ref.norm(dim=-1) if f_ref is not None else None
    mag_pred = f_pred.norm(dim=-1) if f_pred is not None else None
    mag_diff = (
        mag_pred - mag_ref if mag_pred is not None and mag_ref is not None else None
    )

    energy_metrics = []
    energy_outliers = []
    if e_err is not None and epa_ref is not None:
        energy_metrics = [
            _metric("MAE/atom", _mae(e_err), energy_atom_unit),
            _metric("RMSE/atom", _rmse(e_err), energy_atom_unit),
            _metric("MBE mean(P-R)", _mbe(e_err), energy_atom_unit),
            *(
                [
                    _metric(
                        "% |err| > delta",
                        _huber_saturation(e_err, epa_ref, energy_huber_delta)
                        if meta_loss.get("normalize", True)
                        else _huber_saturation(
                            e_pred - e_ref, e_ref, energy_huber_delta
                        ),
                        "%",
                    )
                ]
                if energy_huber_delta is not None
                else []
            ),
        ]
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

    angle = None
    force_metrics = []
    force_note = None
    note = None
    force_outliers = []
    if err is not None and f_ref is not None and f_pred is not None:
        fr_hat = f_ref / mag_ref.clamp_min(eps).unsqueeze(-1)
        cos = (f_pred * fr_hat).sum(-1) / mag_pred.clamp_min(eps)
        angle = torch.rad2deg(torch.arccos(cos.clamp(-1, 1)))
        sig = mag_ref > 0.1
        force_metrics = [
            _metric("per-component MAE", _mae(err), force_unit),
            _metric("per-component RMSE", _rmse(err), force_unit),
            _metric("magnitude MBE mean(|Fp|-|Fr|)", _mbe(mag_diff), force_unit),
            _metric("magnitude MAE mean(||Fp|-|Fr||)", _mae(mag_diff), force_unit),
            _metric(
                "mean angle, |F_ref|>0.1",
                float(angle[sig].mean()) if int(sig.sum()) else None,
                "deg",
            ),
        ]
        if force_huber_delta is not None:
            force_metrics.insert(
                -1,
                _metric(
                    "% components |err| > delta",
                    _huber_saturation(err, f_ref, force_huber_delta),
                    "%",
                ),
            )

        # The breakdown buckets are computed client-side in the dashboard; here we only
        # need the smallest- and largest-|F_ref| bucket means for the auto-note.
        bucket_masks = [m for _, _, m in quantile_buckets(mag_ref, DIAGNOSTIC_BUCKETS)]
        b0 = float(mag_diff[bucket_masks[0]].mean()) if bucket_masks else 0.0
        b1 = float(mag_diff[bucket_masks[-1]].mean()) if bucket_masks else 0.0
        note = (
            "magnitude **shrinkage** (overshoots small forces, undershoots large)"
            if b0 > 0 > b1
            else "systematic undershoot"
            if b1 < 0
            else "systematic overshoot"
        )
        force_note = (
            f"magnitude bias runs {b0:+.6f} -> {b1:+.6f} {force_unit} from "
            f"smallest to largest |F_ref| -> {note}."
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
                    **(
                        {"energy_mae_per_atom": _mae(e_err[sm])}
                        if e_err is not None
                        else {}
                    ),
                    **({"force_mae": _mae(err[am])} if err is not None else {}),
                }
            )
        subsets = {
            "description": "Per-subset rows when the dataset has a subset column.",
            "rows": subset_rows,
        }

    has_stress = "stress" in df.columns
    has_stress_predictions = has_stress and "pred_stress" in df.columns
    stress = {
        "available": False,
        "reference_count": 0,
        "total_structures": structure_count,
    }
    if has_stress:
        s_ref_all = torch.tensor(
            np.stack([_stress9(x) for x in df["stress"]]), dtype=torch.float64
        )
        s_pred_all = (
            torch.tensor(
                np.stack([_stress9(x) for x in df["pred_stress"]]),
                dtype=torch.float64,
            )
            if has_stress_predictions
            else None
        )
        finite = torch.isfinite(s_ref_all).all(1)
        if s_pred_all is not None:
            finite = finite & torch.isfinite(s_pred_all).all(1)
        s_ref = s_ref_all[finite]
        if int(finite.sum()) > 0:
            finite_structures = torch.arange(len(df))[finite]
            stress_structures = torch.repeat_interleave(finite_structures, 9)
            stress_components = STRESS_COMPONENTS * int(finite.sum())
            stress = {
                "available": True,
                "reference_count": int(finite.sum()),
                "total_structures": structure_count,
                "plots": {
                    "ref_components": _jsonify(s_ref.reshape(-1)),
                    "structures": _jsonify(stress_structures),
                    "components": stress_components,
                },
            }
            if s_pred_all is not None:
                s_pred = s_pred_all[finite]
                serr = (s_pred - s_ref).reshape(-1)
                stress_metrics = [
                    _metric("per-component MAE", _mae(serr), stress_unit),
                    _metric("per-component RMSE", _rmse(serr), stress_unit),
                    _metric("MBE mean(P-R)", _mbe(serr), stress_unit),
                ]
                if stress_huber_delta is not None:
                    stress_metrics.append(
                        _metric(
                            "% |err| > delta",
                            _huber_saturation(
                                serr, s_ref.reshape(-1), stress_huber_delta
                            ),
                            "%",
                        )
                    )
                stress_order = serr.abs().argsort(descending=True)[: args.top_outliers]
                stress["metrics"] = stress_metrics
                stress["outliers"] = [
                    {
                        "structure": int(stress_structures[i]),
                        "component": stress_components[int(i)],
                        "reference": float(s_ref.reshape(-1)[i]),
                        "prediction": float(s_pred.reshape(-1)[i]),
                        "residual": float(serr[i]),
                    }
                    for i in stress_order
                ]
                stress["plots"].update(
                    {
                        "pred_components": _jsonify(s_pred.reshape(-1)),
                        "residual_components": _jsonify(serr),
                    }
                )

    # Magnetic forces (-dE/dmagmom) are an optional per-atom vector field. Reference
    # arrays are useful for data audits even before predictions exist; metrics and
    # outliers are added only when `pred_magnetic_forces` is present.
    has_magnetic_forces = "magnetic_forces" in df.columns
    has_magnetic_predictions = (
        has_magnetic_forces and "pred_magnetic_forces" in df.columns
    )
    magnetic_forces: dict[str, Any] = {"available": False}
    if has_magnetic_forces:
        mf_ref = _atomic_magnetic_values(df["magnetic_forces"], atom_counts)
        mf_mag_ref = mf_ref.norm(dim=-1)
        magnetic_forces = {
            "available": True,
            "metrics": [],
            "outliers": [],
            "plots": {
                "ref": _jsonify(mf_ref),
                "ref_magnitude": _jsonify(mf_mag_ref),
                **atom_plot_metadata,
            },
        }
        if has_magnetic_predictions:
            mf_pred = _atomic_magnetic_values(df["pred_magnetic_forces"], atom_counts)
            if mf_pred.shape != mf_ref.shape:
                raise ValueError(
                    "Predicted and reference magnetic forces must have the same number of components."
                )
            mf_err = mf_pred - mf_ref
            mf_atom_err = mf_err.norm(dim=-1)
            mf_mag_pred = mf_pred.norm(dim=-1)
            mf_mag_diff = mf_mag_pred - mf_mag_ref
            magnetic_metrics = [
                _metric("per-component MAE", _mae(mf_err), magnetic_force_unit),
                _metric("per-component RMSE", _rmse(mf_err), magnetic_force_unit),
                _metric(
                    "magnitude MBE mean(|Mp|-|Mr|)",
                    _mbe(mf_mag_diff),
                    magnetic_force_unit,
                ),
                _metric(
                    "magnitude MAE mean(||Mp|-|Mr||)",
                    _mae(mf_mag_diff),
                    magnetic_force_unit,
                ),
            ]
            if mf_ref.shape[1] == 3:
                mf_hat = mf_ref / mf_mag_ref.clamp_min(eps).unsqueeze(-1)
                mf_cos = (mf_pred * mf_hat).sum(-1) / mf_mag_pred.clamp_min(eps)
                mf_angle = torch.rad2deg(torch.arccos(mf_cos.clamp(-1, 1)))
                mf_sig = mf_mag_ref > 1e-3
                magnetic_metrics.append(
                    _metric(
                        "mean angle, |M_ref|>1e-3",
                        float(mf_angle[mf_sig].mean()) if int(mf_sig.sum()) else None,
                        "deg",
                    )
                )
            mf_order = mf_atom_err.argsort(descending=True)[: args.top_outliers]
            magnetic_outliers = [
                {
                    "structure": int(struct[i]),
                    "atom": int(atom_index[i]),
                    "atomic_number": int(z[i]),
                    "symbol": symbol_of(int(z[i])),
                    "ref_force_magnitude": float(mf_mag_ref[i]),
                    "force_error_magnitude": float(mf_atom_err[i]),
                    "min_distance": float(mind[i]) if torch.isfinite(mind[i]) else None,
                }
                for i in mf_order
            ]
            magnetic_forces["metrics"] = magnetic_metrics
            magnetic_forces["outliers"] = magnetic_outliers
            magnetic_forces["plots"].update(
                {
                    "pred": _jsonify(mf_pred),
                    "pred_magnitude": _jsonify(mf_mag_pred),
                }
            )

    reference_magmom: dict[str, Any] = {"available": False}
    if "magmom" in df.columns:
        m_ref = _atomic_magnetic_values(df["magmom"], atom_counts)
        m_mag = m_ref.norm(dim=-1)
        if bool((m_mag > 0).any()) or m_ref.shape[1] == 1:
            reference_magmom = {
                "available": True,
                "plots": {
                    "ref": _jsonify(m_ref),
                    "ref_magnitude": _jsonify(m_mag),
                    **atom_plot_metadata,
                },
            }

    fm = torch.isfinite(mind)
    numerical_buckets = []
    if int(fm.sum()) > 0 and fa_err is not None:
        for lo, hi, m in quantile_buckets(mind[fm], DIAGNOSTIC_BUCKETS):
            numerical_buckets.append(
                _bucket(
                    f"[{lo:.2f},{hi:.2f})",
                    lo,
                    hi,
                    int(m.sum()),
                    {"force_mae": float(fa_err[fm][m].mean() * inv_sqrt3)},
                )
            )

    n_bad_forces = (
        int(torch.isnan(f_pred).sum() + torch.isinf(f_pred).sum())
        if f_pred is not None
        else 0
    )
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
    if force_note is not None and note is not None:
        findings.append(
            _finding(
                "warning" if note != "systematic overshoot" else "info",
                f"Force {note.replace('**', '')}",
                force_note.replace("**", ""),
                "forces",
                {"kind": "force_magnitude"},
            )
        )
    # Worst-species and worst-bucket findings are derived on the fly; the per-species
    # and per-bucket tables themselves are computed client-side in the dashboard.
    species_mae = (
        {
            symbol_of(int(zz)): _mae(err[z == zz])
            for zz in z.unique().tolist()
            if int((z == zz).sum()) >= args.min_species_count
        }
        if err is not None
        else {}
    )
    if species_mae:
        worst_symbol = max(species_mae, key=species_mae.__getitem__)
        findings.append(
            _finding(
                "warning",
                f"{worst_symbol} has the largest force MAE",
                f"Per-component MAE is {species_mae[worst_symbol]:.6f} {force_unit}.",
                "forces",
                {"kind": "species", "value": worst_symbol},
            )
        )
    energy_bucket_mae = (
        [
            (f"[{lo:.4f},{hi:.4f})", _mae(e_err[m]))
            for lo, hi, m in quantile_buckets(epa_ref, DIAGNOSTIC_BUCKETS)
        ]
        if e_err is not None and epa_ref is not None
        else []
    )
    if energy_bucket_mae:
        label, worst = max(energy_bucket_mae, key=lambda item: item[1])
        findings.append(
            _finding(
                "warning",
                "Worst energy reference range",
                f"{label} has MAE {worst:.6f} {energy_atom_unit}.",
                "energy",
                {"kind": "energy_reference_bucket", "value": label},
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

    energy = None
    if epa_ref is not None:
        energy_plots = {
            "ref_per_atom": _jsonify(epa_ref),
            "n_atoms": _jsonify(n_at.long()),
            "structures": list(range(structure_count)),
            "species": structure_species,
            **({"subsets": structure_subsets} if "subset" in df.columns else {}),
        }
        if epa_pred is not None:
            energy_plots["pred_per_atom"] = _jsonify(epa_pred)
        energy = {
            "metrics": energy_metrics,
            "outliers": energy_outliers,
            "plots": energy_plots,
        }

    forces = None
    if f_ref is not None:
        force_plots = {
            "ref": _jsonify(f_ref),
            "ref_magnitude": _jsonify(mag_ref),
            **atom_plot_metadata,
        }
        if f_pred is not None:
            force_plots.update(
                {"pred": _jsonify(f_pred), "pred_magnitude": _jsonify(mag_pred)}
            )
        forces = {
            "metrics": force_metrics,
            "auto_note": force_note,
            "outliers": force_outliers,
            "plots": force_plots,
        }

    payload = {
        "provenance": {
            "predictions": str(pred_path),
            "checkpoint": meta.get("checkpoint"),
            "test_json": meta.get("test_json"),
            "n_sampled": meta.get("n_sampled"),
            "n_total": meta.get("n_total"),
            "n_dropped_unsupported": meta.get("n_dropped_unsupported", 0),
            "structures_analyzed": structure_count,
            "atoms_analyzed": atom_count,
            "prediction_properties": {
                "energy": has_energy_predictions,
                "forces": has_force_predictions,
                "stress": has_stress_predictions,
                "magnetic_forces": has_magnetic_predictions,
            },
        },
        "config": {
            "delta": args.delta,
            "loss_type_requested": args.loss_type,
            "loss_type": loss_type,
            "huber_delta": (
                float(delta)
                if delta is not None and not isinstance(delta, dict)
                else None
            ),
            "huber_deltas": huber_deltas,
            "r_cut": r_cut,
            "top_outliers": args.top_outliers,
            "min_species_count": args.min_species_count,
        },
        "units": {
            "energy": energy_unit,
            "length": length_unit,
            "energy_per_atom": energy_atom_unit,
            "force": force_unit,
            "stress": stress_unit,
            "magnetic_force": magnetic_force_unit,
            "magmom": magmom_unit,
        },
        "metric_guide": METRIC_GUIDE,
        "findings": findings,
        **({"energy": energy} if energy is not None else {}),
        **({"forces": forces} if forces is not None else {}),
        "subsets": subsets,
        "stress": stress,
        "magnetic_forces": magnetic_forces,
        "reference_magmom": reference_magmom,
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
