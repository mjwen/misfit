"""Export CarNet EMA predictions for analysis with `misfit analyze --pred`.

The checkpoint selects the model, species, cutoff, input columns, and moment format.
Outputs retain the sampled structures in order and add Misfit's reference and
prediction columns plus a metadata sidecar.
"""

import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import pandas as pd
import torch
from carnet.training.run import build_dataloader, get_dataset
from carnet.training.utils import load_potential_checkpoint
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
    p.add_argument("--prediction-head", type=int, default=0)
    p.add_argument(
        "--execution-preset",
        help="Override the checkpoint backend (CPU defaults to torch).",
    )
    p.add_argument(
        "--magnetic-forces-format",
        choices=("scalar", "s", "x", "y", "z"),
        help="Layout of the evaluation set's collinear magnetic-force labels. Defaults to the checkpoint setting.",
    )
    p.add_argument("--no-stress", action="store_true")
    p.add_argument(
        "--skip-unsupported-species",
        action="store_true",
        help="Drop structures with elements outside the model's training set instead of "
        "erroring (default: error out).",
    )

    return p.parse_args()


def run_eval(model, loader, prediction_head):
    """Collect EMA predictions in input order, splitting atomic outputs by structure."""
    predictions = {"pred_energy": [], "pred_forces": []}
    if model.need_stress:
        predictions["pred_stress"] = []
    if model.need_magnetic_forces:
        predictions["pred_magnetic_forces"] = []
    for batch in tqdm(loader, desc="Predicting", unit="batch"):
        counts = batch.num_atoms.tolist()
        batch = batch.to(model.device)
        batch.prediction_head = torch.full(
            (batch.num_graphs,), prediction_head, device=model.device
        )
        energy, forces, stress, magnetic = model.forward_ema(batch)
        predictions["pred_energy"].extend(energy.detach().cpu().tolist())
        predictions["pred_forces"].extend(
            f.tolist() for f in forces.detach().cpu().split(counts)
        )
        if stress is not None:
            predictions["pred_stress"].extend(
                s.tolist() if valid else None
                for s, valid in zip(
                    stress.detach().cpu(), batch.has_input_volume.tolist(), strict=True
                )
            )
        if magnetic is not None:
            predictions["pred_magnetic_forces"].extend(
                f.reshape(n, -1).tolist()
                for f, n in zip(
                    magnetic.detach().cpu().split(counts), counts, strict=True
                )
            )

    return predictions


def main():
    """Write a sampled dataset with predictions and the checkpoint's loss metadata."""
    args = parse_args()
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    preset = args.execution_preset or (
        "torch" if torch.device(args.device).type == "cpu" else None
    )
    model = (
        load_potential_checkpoint(args.checkpoint, "cpu", execution_preset=preset)
        .to(args.device)
        .eval()
    )
    model.requires_grad_(False)
    data_cfg = model.hparams["other_hparams"]["data"]
    atomic_number, r_cut = data_cfg["atomic_number"], data_cfg["r_cut"]
    loss_cfg = model.hparams["loss_hparams"]
    loss_type = loss_cfg["type"]
    mode = model.model.mode

    df = pd.read_json(args.test_json, dtype={"pbc": object})
    # Misfit reads canonical field names; preserve the source columns as well.
    for name, source in (data_cfg.get("column_names") or {}).items():
        if source in df and name != source:
            df[name] = df[source]
    df = df.drop(
        columns=["pred_energy", "pred_forces", "pred_stress", "pred_magnetic_forces"],
        errors="ignore",
    )
    n_total = len(df)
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
    model.need_forces = True
    model.need_stress = "stress" in df_s and not args.no_stress
    model.need_magnetic_forces = model.requires_moments and "magnetic_forces" in df_s
    # Use CarNet's collinear projection for both prediction and the scored reference.
    targets = ["magnetic_forces"] if model.need_magnetic_forces else []
    previous_dtype = torch.get_default_dtype()
    try:
        torch.set_default_dtype(model.model.backbone.atom_embedding.weight.dtype)
        with TemporaryDirectory() as directory:
            sample = Path(directory) / "sample.json"
            df_s.to_json(sample, double_precision=15)
            dataset = get_dataset(
                sample,
                targets,
                atomic_number,
                r_cut,
                mode,
                reciprocal=model.model.backbone.radial_sharing == "reciprocal",
                magmom_format=data_cfg.get("magmom_format"),
                magnetic_forces_format=args.magnetic_forces_format
                or data_cfg.get("magnetic_forces_format"),
            )
        loader = build_dataloader(dataset, batch_size=args.batch_size)
        predictions = run_eval(model, loader, args.prediction_head)
        if mode == "collinear":
            df_s["magmom"] = [g.magmom.flatten().tolist() for g in dataset]
        if mode == "collinear" and model.need_magnetic_forces:
            df_s["magnetic_forces"] = [
                g.y["magnetic_forces"].reshape(-1, 1).tolist() for g in dataset
            ]
    finally:
        torch.set_default_dtype(previous_dtype)
    for name, values in predictions.items():
        df_s[name] = values
    df_s.to_json(out, double_precision=15)
    meta = {
        "checkpoint": str(args.checkpoint),
        "test_json": str(args.test_json),
        "r_cut": r_cut,
        "model": mode,
        "prediction_head": args.prediction_head,
        "n_total": n_total,
        "n_dropped_unsupported": n_bad,
        "n_sampled": n,
        "loss": {
            "type": loss_type,
            "normalize": loss_cfg.get("normalize", True),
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
