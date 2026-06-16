"""Generate predictions from a non-collinear magnetic CarNet checkpoint.

This example loads ``InteratomicPotentialMagnetic`` and evaluates a dataset containing
per-atom ``magmom`` vectors. It writes a copy of the dataset with ``pred_energy``,
``pred_forces``, and ``pred_stress`` / ``pred_magnetic_forces`` when the dataset carries
the corresponding reference column (``stress`` / ``magnetic_forces``), where
``pred_magnetic_forces = -dE/dmagmom``.

Because the dump is just the dataset schema plus ``pred_*`` columns, it is human
readable, portable, and carries no carnet objects; the analysis step reloads it with no
carnet dependency and can be re-run freely. A small ``*_meta.json`` sidecar records the
checkpoint loss configuration for optional loss-aware diagnostics.

Example::

    python examples/get_predictions_magnetic.py \\
        --checkpoint ckpt.ckpt --test-json test.json \\
        --device cpu \\
        --out error_analysis_results/magnetic_predictions.json

Key knobs: ``--n-sample`` (optionally sample structures), ``--device``, ``--no-stress``
(skip stress evaluation).
"""

from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path

import carnet
import pandas as pd
import torch
from carnet.data.data import get_edge_vec_batch
from carnet.data.dataset import DatasetIP
from carnet.data.transform import ConsecutiveAtomType
from carnet.model.force_stress import (
    apply_strain,
    compute_forces_magnetic_forces,
    compute_forces_stress_magnetic_forces,
)
from carnet.model.ip import InteratomicPotentialMagnetic
from carnet.model.pl.pl_ip import InteratomicPotentialLitModule
from carnet.model.pl.utils import load_model
from torch_geometric.loader.dataloader import DataLoader
from tqdm import tqdm


def parse_args():
    """Parse command-line arguments."""
    p = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    p.add_argument("--checkpoint", required=True)
    p.add_argument("--test-json", required=True)
    p.add_argument(
        "--n-sample",
        type=int,
        help="Randomly sample this many structures (default: use all structures).",
    )
    p.add_argument("--seed", type=int, default=35)
    p.add_argument("--batch-size", type=int, default=20)
    p.add_argument("--device", default="cpu")
    p.add_argument("--out", default="error_analysis_results/predictions.json")
    p.add_argument("--no-stress", action="store_true")
    p.add_argument(
        "--skip-unsupported-species",
        action="store_true",
        help="Drop structures with elements outside the model's training set instead of "
        "erroring (default: error out).",
    )

    return p.parse_args()


def run_eval(
    model,
    loader,
    device,
    get_edge_vec_batch,
    with_stress,
):
    """Run the model and return per-structure predictions (in loader order).

    Args:
        model: Raw ``InteratomicPotentialMagnetic`` with EMA weights, in eval mode.
        loader: PyG ``DataLoader`` over the sampled test set (``shuffle=False``).
        device: Torch device.
        get_edge_vec_batch: ``carnet.data.data.get_edge_vec_batch``.
        with_stress: Whether to compute stress via the strain trick.
    Returns:
        ``(energy, forces, stress, magnetic_forces)``. Energy contains one float per
        structure; forces and magnetic forces contain one ``(n_i, 3)`` list per
        structure; stress contains one ``(3, 3)`` list per structure or is ``None``.
    """
    e_out, f_out, s_out, mf_out = [], [], [], []
    for batch in tqdm(loader, desc="Predicting", unit="batch"):
        batch = batch.to(device)
        pos = batch.pos.detach().clone().requires_grad_(True)
        magmom = batch.y["magmom"].detach().clone().requires_grad_(True)

        cell = None
        if getattr(batch, "cell", None) is not None:
            cell = batch.cell.reshape(-1, 3, 3)

        if with_stress and cell is not None:
            strain, pos_s, cell_s = apply_strain(pos, cell, batch.batch)
        else:
            strain, pos_s, cell_s = None, pos, cell

        edge_vec = get_edge_vec_batch(
            pos_s, batch.shift_vector, cell_s, batch.edge_index, batch.batch
        )
        call_kwargs = dict(
            edge_vector=edge_vec,
            edge_idx=batch.edge_index,
            atom_type=batch.atom_type,
            num_atoms=batch.num_atoms,
            atomic_number=batch.atomic_number,
            batch=batch.batch,
        )
        call_kwargs["magmom"] = magmom
        energy, _ = model(**call_kwargs)

        if with_stress and strain is not None:
            forces, stress, magnetic_forces = compute_forces_stress_magnetic_forces(
                energy, pos_s, magmom, cell_s, strain
            )
            # The model emits a stress for every structure, including clusters and
            # partially-periodic systems where it is meaningless. We dump all of them
            # as-is; analyze_errors.py drops the rows whose reference stress is None.
            for s in stress.detach().cpu():
                s_out.append(s.tolist())
        else:
            forces, magnetic_forces = compute_forces_magnetic_forces(
                energy, pos_s, magmom
            )

        e_out.extend(energy.detach().cpu().tolist())
        for fi in torch.split(forces.detach().cpu(), batch.num_atoms.tolist()):
            f_out.append(fi.tolist())
        for mfi in torch.split(
            magnetic_forces.detach().cpu(), batch.num_atoms.tolist()
        ):
            mf_out.append(mfi.tolist())

    return (
        e_out,
        f_out,
        s_out if with_stress else None,
        mf_out,
    )


def main():
    """Load a checkpoint, evaluate on a sampled test set, and write a prediction JSON."""
    args = parse_args()

    print(f"[info] carnet imported from: {carnet.__file__}")
    device = torch.device(args.device)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)

    # --- checkpoint config (species list, r_cut, and loss metadata) ---
    ckpt = torch.load(args.checkpoint, map_location="cpu", weights_only=False)
    hp = ckpt["hyper_parameters"]
    data_cfg = hp["other_hparams"]["data"]
    atomic_number, r_cut = data_cfg["atomic_number"], data_cfg["r_cut"]
    loss_cfg = hp.get("loss_hparams", {}) or {}
    loss_type = str(loss_cfg.get("type", "unknown")).lower()

    df = pd.read_json(args.test_json)
    n_total = len(df)
    has_stress_ref = "stress" in df.columns
    do_stress = has_stress_ref and not args.no_stress
    # Only dump predicted magnetic forces when the dataset carries a reference
    # `magnetic_forces` column to compare against; without a reference the prediction has
    # nothing to be scored against and the analysis would ignore it anyway.
    dump_magnetic = "magnetic_forces" in df.columns
    if "magmom" not in df.columns:
        raise ValueError(
            "InteratomicPotentialMagnetic requires a per-atom 'magmom' column in the "
            "input."
        )
    print(
        f"[info] r_cut={r_cut} n_species={len(atomic_number)} "
        f"model=InteratomicPotentialMagnetic loss={loss_type} "
        f"stress_reference={has_stress_ref} dump_stress={do_stress} "
        f"dump_magnetic_forces={dump_magnetic}"
    )

    # --- require every structure's elements to be in the model's training set ---
    # A pretrained model is only defined on its training element set. By default, fail
    # loudly on any out-of-domain structure rather than silently changing what is
    # evaluated; pass --skip-unsupported-species to drop those structures and continue.
    supported = set(atomic_number)
    in_domain = df["atomic_number"].apply(lambda zs: set(zs).issubset(supported))
    n_bad = int((~in_domain).sum())
    if n_bad:
        unsupported = sorted(
            {z for zs in df.loc[~in_domain, "atomic_number"] for z in zs} - supported
        )
        if not args.skip_unsupported_species:
            raise ValueError(
                f"{n_bad}/{len(df)} structures contain elements the model was not "
                f"trained on (unsupported Z: {unsupported}). Filter the dataset to the "
                f"model's supported element set, or pass --skip-unsupported-species."
            )
        print(
            f"[warn] dropping {n_bad}/{len(df)} structures with unsupported elements "
            f"(Z: {unsupported})"
        )
        df = df[in_domain].reset_index(drop=True)

    # Write a clean copy for DatasetIP to process, optionally sampling large datasets.
    if args.n_sample is None:
        df_s = df.reset_index(drop=True)
    else:
        if args.n_sample < 1:
            raise ValueError("--n-sample must be a positive integer.")
        df_s = df.sample(
            n=min(args.n_sample, len(df)), random_state=args.seed
        ).reset_index(drop=True)
    n = len(df_s)
    tmp_json = (out.parent / "_sample.json").resolve()
    df_s.to_json(tmp_json)
    action = "using all" if args.n_sample is None else "sampled"
    print(f"[info] {action} {n}/{len(df)} structures -> {tmp_json}")

    # Always start from a clean cache so a re-run never reuses stale processed graphs
    # (DatasetIP caches by filename and skips reprocessing if the cache exists, which
    # would silently serve a previous run's structures after the inputs change).
    pyg_root = (out.parent / "pyg_root").resolve()
    shutil.rmtree(pyg_root, ignore_errors=True)
    targets = ["energy", "forces"] + (["stress"] if "stress" in df.columns else [])
    targets.append("magmom")
    ds = DatasetIP(
        filename=str(tmp_json),
        target_names=targets,
        r_cut=r_cut,
        transform=ConsecutiveAtomType(atomic_number),
        root=str(pyg_root),
        log=False,
        collinear=False,
    )
    loader = DataLoader(ds, batch_size=args.batch_size, shuffle=False)

    # --- model with EMA weights ---
    lit = load_model(
        InteratomicPotentialLitModule,
        InteratomicPotentialMagnetic,
        args.checkpoint,
        map_location=args.device,
        params_load_mode="ema",
    )
    model = lit.model.to(device)
    model.eval()
    for param in model.parameters():
        param.requires_grad_(False)

    try:
        e_pred, f_pred, s_pred, mf_pred = run_eval(
            model,
            loader,
            device,
            get_edge_vec_batch,
            do_stress,
        )
    except Exception as exc:  # noqa: BLE001
        # Only the stress path adds risk over plain energy+forces; if stress was off,
        # this is a genuine failure -- re-raise rather than mislabel it.
        if not do_stress:
            raise
        print(
            f"[warn] stress path failed ({type(exc).__name__}: {exc}); "
            "retrying energy+forces only."
        )
        do_stress = False
        e_pred, f_pred, s_pred, mf_pred = run_eval(
            model,
            loader,
            device,
            get_edge_vec_batch,
            False,
        )

    # --- insert raw predictions as pred_* columns (loader order == df_s order) ---
    df_s["pred_energy"] = e_pred
    df_s["pred_forces"] = f_pred
    if s_pred is not None:
        df_s["pred_stress"] = s_pred
    if dump_magnetic:
        df_s["pred_magnetic_forces"] = mf_pred
    df_s.to_json(out)
    meta = {
        "checkpoint": str(args.checkpoint),
        "test_json": str(args.test_json),
        "r_cut": r_cut,
        "model_class": "InteratomicPotentialMagnetic",
        "n_total": n_total,
        "n_dropped_unsupported": n_bad,
        "n_sampled": n,
        "loss": {
            "type": loss_type,
            "delta": loss_cfg.get("delta") if loss_type == "huber" else None,
        },
    }
    meta_path = out.with_name(f"{out.stem}_meta.json")
    meta_path.write_text(json.dumps(meta, indent=2) + "\n")
    cols = [c for c in df_s.columns if c.startswith("pred_")]
    print(f"[info] wrote {n} structures with columns {cols} -> {out}")
    print(f"[info] wrote checkpoint metadata -> {meta_path}")


if __name__ == "__main__":
    main()
