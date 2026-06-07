"""Render the legacy matplotlib report from an analysis payload.

``analyze_errors.py`` writes ``analysis_payload.json`` with all metrics, table data,
and plot-ready raw arrays. This renderer consumes that payload and preserves the
previous Markdown/PDF output for compatibility.

Example::

    python src/misfit/plot_matplotlib.py \
        --payload error_analysis_results/analysis_payload.json \
        --out-dir error_analysis_results
"""

from __future__ import annotations

import argparse
from pathlib import Path


def parse_args():
    """Parse command-line arguments."""
    p = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    p.add_argument(
        "--payload",
        default="error_analysis_results/analysis_payload.json",
        help="analysis_payload.json written by analyze_errors.py",
    )
    p.add_argument(
        "--out-dir",
        default=None,
        help="Output directory for report.md and figures/. Defaults to payload parent.",
    )

    return p.parse_args()


# --------------------------------------------------------------------------------------
# pure helpers (no carnet)
# --------------------------------------------------------------------------------------
# Index by atomic number; index 0 is a placeholder so SYMBOLS[Z] gives the element.
CHEMICAL_SYMBOLS = (
    "X H He Li Be B C N O F Ne Na Mg Al Si P S Cl Ar K Ca Sc Ti V Cr Mn Fe Co Ni "
    "Cu Zn Ga Ge As Se Br Kr Rb Sr Y Zr Nb Mo Tc Ru Rh Pd Ag Cd In Sn Sb Te I Xe "
    "Cs Ba La Ce Pr Nd Pm Sm Eu Gd Tb Dy Ho Er Tm Yb Lu Hf Ta W Re Os Ir Pt Au Hg "
    "Tl Pb Bi Po At Rn Fr Ra Ac Th Pa U Np Pu Am Cm Bk Cf Es Fm Md No Lr"
).split()


def symbol_of(z):
    """Chemical symbol for atomic number ``z`` (falls back to ``str(z)``)."""
    return CHEMICAL_SYMBOLS[z] if 0 < z < len(CHEMICAL_SYMBOLS) else str(z)


def species_force_bar(species_rows, force_unit, path, order_note=""):
    """Horizontal bar chart of per-species force bias and per-component MAE.

    Args:
        species_rows: list of ``(z, symbol, count, mean_diff, mae)`` tuples in the desired
            top-to-bottom order; the y-axis is inverted so the first row is on top.
        force_unit: Unit label for the x axes (e.g. ``eV/Å``).
        path: Output PDF path.
        order_note: Short description of the row ordering, shown under the title.
    """
    import matplotlib.pyplot as plt
    import numpy as np

    y = np.arange(len(species_rows))
    labels = [f"{s} ({z})" for z, s, _, _, _ in species_rows]
    diffs = [d for *_, d, _ in species_rows]
    maes = [m for *_, m in species_rows]
    height = max(2.5, 0.32 * len(species_rows) + 1.0)
    fig, ax = plt.subplots(1, 2, figsize=(12, height), sharey=True)

    ax[0].barh(y, diffs, color=["#d62728" if v >= 0 else "#1f77b4" for v in diffs])
    ax[0].axvline(0, color="0.5", lw=0.8)
    ax[0].set_yticks(y)
    ax[0].set_yticklabels(labels)
    ax[0].invert_yaxis()  # put the first row at the top (sharey applies to both panels)
    ax[0].set_title(f"force bias  mean(F_pred - F_ref)  ({force_unit})", fontsize=10)
    ax[0].margins(x=0.18)
    for yi, v in zip(y, diffs):
        ax[0].text(
            v,
            yi,
            f"{v:+.4f}",
            va="center",
            ha="left" if v >= 0 else "right",
            fontsize=7,
        )

    ax[1].barh(y, maes, color="0.4")
    ax[1].set_title(f"per-component MAE ({force_unit})", fontsize=10)
    ax[1].margins(x=0.18)
    for yi, v in zip(y, maes):
        ax[1].text(v, yi, f"{v:.4f}", va="center", ha="left", fontsize=7)

    title = "Force error by chemical species"
    fig.suptitle(f"{title}\n{order_note}" if order_note else title)
    save_fig(fig, path)


def quantile_buckets(values, n_buckets):
    """Yield ``(lo, hi, mask)`` for ``n_buckets`` equal-count quantile buckets."""
    import torch

    quantiles = torch.linspace(
        0, 1, n_buckets + 1, dtype=values.dtype, device=values.device
    )
    edges = torch.quantile(values, quantiles)
    for i in range(n_buckets):
        lo, hi = edges[i], edges[i + 1]
        mask = (values >= lo) & (values < hi) if i < n_buckets - 1 else (values >= lo)
        if int(mask.sum()) > 0:
            yield float(lo), float(hi), mask


def md_table(headers, rows):
    """Render a markdown table, escaping ``|`` in cells (e.g. ``|F_ref|``)."""

    def esc(x):
        return str(x).replace("|", "\\|")

    h = "| " + " | ".join(esc(c) for c in headers) + " |"
    sep = "| " + " | ".join("---:" for _ in headers) + " |"
    body = "\n".join("| " + " | ".join(esc(c) for c in r) + " |" for r in rows)

    return "\n".join([h, sep, body])


def _r2(ref, pred):
    """Coefficient of determination R^2 of a parity fit."""
    ss_tot = (ref - ref.mean()).pow(2).sum()

    return float(1 - (pred - ref).pow(2).sum() / ss_tot) if ss_tot > 0 else float("nan")


def _scatter_selection(ref, pred, max_scatter, rng):
    """Flatten parity values and choose a reproducible scatter subset."""
    ref, pred = ref.flatten(), pred.flatten()
    n = ref.numel()
    sel = (
        slice(None)
        if max_scatter is None or n <= max_scatter
        else rng.choice(n, max_scatter, replace=False)
    )

    return ref, pred, sel


def scatter_panel(
    ax, ref, pred, title, unit, max_scatter, rng, show_r2=True, marginals=True
):
    """Scatter parity panel with optional top/right marginal distributions."""
    ref, pred, sel = _scatter_selection(ref, pred, max_scatter, rng)
    lo, hi = float(min(ref.min(), pred.min())), float(max(ref.max(), pred.max()))
    ax.plot([lo, hi], [lo, hi], color="0.55", ls="--", lw=0.9, zorder=1)
    ax.scatter(
        ref[sel].numpy(),
        pred[sel].numpy(),
        s=10,
        alpha=0.35,
        edgecolors="none",
        zorder=2,
    )
    label = f"{title}\nMAE={(pred - ref).abs().mean().item():.4f} {unit}"
    if show_r2:
        label += f"  R²={_r2(ref, pred):.4f}"
    ax.set_xlim(lo, hi)
    ax.set_ylim(lo, hi)
    ax.set_box_aspect(1)
    ax.set_xlabel(f"ref ({unit})")
    ax.set_ylabel(f"pred ({unit})")
    if marginals:
        top = ax.inset_axes([0, 1.01, 1, 0.16])
        right = ax.inset_axes([1.01, 0, 0.16, 1])
        top.hist(ref.numpy(), bins=50, range=(lo, hi), color="0.35", alpha=0.75)
        right.hist(
            pred.numpy(),
            bins=50,
            range=(lo, hi),
            orientation="horizontal",
            color="0.35",
            alpha=0.75,
        )
        top.set_xlim(lo, hi)
        right.set_ylim(lo, hi)
        top.autoscale(False)
        right.autoscale(False)
        top.set_title(label, fontsize=9, pad=1)
        top.axis("off")
        right.axis("off")
    else:
        ax.set_title(label, fontsize=9)


def residual_panel(ax, ref, pred, title, unit, max_scatter, rng):
    """Scatter residual panel beside its parity panel."""
    ref, pred, sel = _scatter_selection(ref, pred, max_scatter, rng)
    residual = pred - ref
    ax.axhline(0, color="0.55", ls="--", lw=0.9, zorder=1)
    ax.scatter(
        ref[sel].numpy(),
        residual[sel].numpy(),
        s=10,
        alpha=0.35,
        edgecolors="none",
        zorder=2,
    )
    ax.set_title(f"{title} residual", fontsize=9)
    ax.set_box_aspect(1)
    ax.set_xlabel(f"ref ({unit})")
    ax.set_ylabel(f"pred - ref ({unit})")


def density_panel(ax, ref, pred, title, unit, cbar=True, gridsize=None):
    """Hexbin density parity panel (good for seeing where the mass is)."""
    from matplotlib.colors import LogNorm

    r, p = ref.flatten().numpy(), pred.flatten().numpy()
    lo, hi = float(min(r.min(), p.min())), float(max(r.max(), p.max()))
    pad = 0.02 * (hi - lo) + 1e-9
    lo, hi = lo - pad, hi + pad
    if gridsize is None:
        gridsize = int(min(120, max(20, (len(r) ** 0.5) // 2)))
    ax.plot([lo, hi], [lo, hi], color="0.55", ls="--", lw=0.9, zorder=1)
    hb = ax.hexbin(
        r,
        p,
        gridsize=gridsize,
        extent=(lo, hi, lo, hi),
        mincnt=1,
        norm=LogNorm(),
        cmap="viridis",
        zorder=2,
    )
    if cbar:
        from mpl_toolkits.axes_grid1 import make_axes_locatable

        divider = make_axes_locatable(ax)
        cax = divider.append_axes("right", size="4%", pad=0.08)
        ax.figure.colorbar(hb, cax=cax, label="count")
    ax.set_title(f"{title} (density)", fontsize=9)
    ax.set_xlim(lo, hi)
    ax.set_ylim(lo, hi)
    ax.set_box_aspect(1)
    ax.set_xlabel(f"ref ({unit})")
    ax.set_ylabel(f"pred ({unit})")


def save_fig(fig, path, rect=None):
    """Tight-layout, save as PDF, and close a figure."""
    fig.tight_layout(rect=rect)
    fig.savefig(path)
    import matplotlib.pyplot as plt

    plt.close(fig)


def bucket_grid(buckets, panel_fn, suptitle, path):
    """Lay out one panel per bucket in a grid figure and save it."""
    import matplotlib.pyplot as plt

    n = len(buckets)
    cols = 3
    rows = -(-n // cols)
    fig, axes = plt.subplots(rows, cols, figsize=(4 * cols, 3.8 * rows), squeeze=False)
    for k, (lo, hi, m) in enumerate(buckets):
        panel_fn(axes[k // cols][k % cols], m, f"[{lo:.2f},{hi:.2f})")
    for k in range(n, rows * cols):
        axes[k // cols][k % cols].axis("off")
    fig.suptitle(suptitle)
    save_fig(fig, path)


def bucket_scatter_grid(buckets, values_fn, unit, max_scatter, rng, suptitle, path):
    """Lay out adjacent parity and residual panels for each quantile bucket."""
    import matplotlib.pyplot as plt

    n = len(buckets)
    bucket_cols = 2
    rows = -(-n // bucket_cols)
    fig, axes = plt.subplots(
        rows, 2 * bucket_cols, figsize=(7 * bucket_cols, 5 * rows), squeeze=False
    )
    for k, (lo, hi, mask) in enumerate(buckets):
        ref, pred = values_fn(mask)
        row, col = divmod(k, bucket_cols)
        title = f"[{lo:.2f},{hi:.2f})"
        scatter_panel(
            axes[row][2 * col],
            ref,
            pred,
            title,
            unit,
            max_scatter,
            rng,
            show_r2=False,
        )
        residual_panel(axes[row][2 * col + 1], ref, pred, title, unit, max_scatter, rng)
    for k in range(n, rows * bucket_cols):
        row, col = divmod(k, bucket_cols)
        axes[row][2 * col].axis("off")
        axes[row][2 * col + 1].axis("off")
    fig.suptitle(suptitle, y=0.995)
    save_fig(fig, path, rect=(0, 0, 1, 0.97))


def min_neighbor_distance(coords, cell, pbc, r_cut):
    """Each atom's nearest-neighbor distance (Å) via carnet's matscipy neighbor list.

    Reuses ``carnet.data.neighbor.get_neigh`` so the neighbor list (backend and cutoff)
    matches the one the model was evaluated with. Possibly-NaN ``cell``/``pbc`` (pandas
    fills absent values with float NaN) are coerced to a non-periodic system.

    Args:
        coords: ``(N, 3)`` Cartesian coordinates.
        cell: ``(3, 3)`` lattice vectors, or ``None`` for a non-periodic system.
        pbc: Length-3 booleans for periodicity per lattice direction.
        r_cut: Neighbor cutoff (Å); must be large enough that every atom has a neighbor.

    Returns:
        ``(N,)`` array; ``inf`` for any atom without a neighbor within ``r_cut``.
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
        # get_neigh raises when an atom has no neighbor within r_cut; leave those inf.
        return out
    dist = np.linalg.norm(edge_vec, axis=1)
    np.minimum.at(out, edge_index[0], dist)

    return out


# --------------------------------------------------------------------------------------
def main():
    """Build the report and figures from an analysis payload."""
    cli_args = parse_args()

    import json

    import matplotlib
    import numpy as np
    import pandas as pd
    import torch

    matplotlib.use("Agg")

    payload_path = Path(cli_args.payload)
    payload = json.loads(payload_path.read_text())
    config = payload.get("config", {})
    units = payload.get("units", {})
    raw_data = payload["raw_data"]
    meta = raw_data.get("meta", {})
    df = pd.DataFrame(raw_data["records"])

    args = argparse.Namespace(
        pred=payload.get("provenance", {}).get("predictions", ""),
        out_dir=cli_args.out_dir or payload_path.parent,
        n_buckets=config.get("n_buckets", 10),
        delta=config.get("delta"),
        loss_type=config.get("loss_type_requested", config.get("loss_type", "unknown")),
        r_cut=config.get("r_cut"),
        max_scatter=config.get("max_scatter"),
        top_outliers=config.get("top_outliers", 12),
        min_species_count=config.get("min_species_count", 1),
        energy_unit=units.get("energy", "eV"),
        length_unit=units.get("length", "Å"),
    )
    loss_type = config.get("loss_type", "unknown")
    huber_delta = config.get("huber_delta")
    r_cut = config.get("r_cut")
    if r_cut is None:
        print("[warn] no r_cut in payload; skipping min-neighbor-distance diagnostic.")
    out = Path(args.out_dir)
    figs = out / "figures"
    figs.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(0)
    ms = args.max_scatter
    energy_unit = args.energy_unit
    length_unit = args.length_unit
    energy_atom_unit = units.get("energy_per_atom", f"{energy_unit}/atom")
    force_unit = units.get("force", f"{energy_unit}/{length_unit}")
    stress_unit = units.get("stress", f"{energy_unit}/{length_unit}³")

    # per-structure tensors
    n_at = torch.tensor([len(c) for c in df["coords"]], dtype=torch.float64)
    e_ref = torch.tensor(df["energy"].to_list(), dtype=torch.float64)
    e_pred = torch.tensor(df["pred_energy"].to_list(), dtype=torch.float64)
    # per-atom tensors, concatenated in structure order
    f_ref = torch.cat([torch.tensor(x, dtype=torch.float64) for x in df["forces"]])
    f_pred = torch.cat(
        [torch.tensor(x, dtype=torch.float64) for x in df["pred_forces"]]
    )
    z = torch.cat([torch.tensor(x) for x in df["atomic_number"]])
    struct = torch.repeat_interleave(torch.arange(len(df)), n_at.long())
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
    has_stress = "pred_stress" in df.columns and "stress" in df.columns

    md = ["# Error-analysis report\n"]
    prov_rows = [["predictions", f"`{args.pred}`"]]
    if meta.get("checkpoint"):
        prov_rows.append(["checkpoint", f"`{meta['checkpoint']}`"])
    if meta.get("test_json"):
        prov_rows.append(["test set", f"`{meta['test_json']}`"])
    if meta.get("n_sampled") is not None:
        sampled = (
            f"{meta['n_sampled']} of {meta.get('n_total', '?')} "
            f"(dropped {meta.get('n_dropped_unsupported', 0)} with unsupported species)"
        )
        prov_rows.append(["structures sampled", sampled])
    prov_rows += [
        ["loss type", loss_type],
        ["Huber delta", huber_delta if huber_delta is not None else "n/a"],
        ["structures / atoms analyzed", f"{len(df)} / {len(z)}"],
        ["stress analyzed", has_stress],
        ["buckets", args.n_buckets],
        ["energy / length units", f"{energy_unit} / {length_unit}"],
    ]
    md.append(md_table(["field", "value"], prov_rows) + "\n")
    md.append(
        "\n## Metric guide\n"
        "\nValues are reported in the dataset's native units. No unit conversion is "
        "applied.\n"
        "\nFor reference values $r_i$, predictions $p_i$, and errors "
        "$e_i = p_i-r_i$:\n"
        "\n- **MAE**: $\\frac{1}{N}\\sum_i |e_i|$.\n"
        "- **RMSE**: $\\sqrt{\\frac{1}{N}\\sum_i e_i^2}$.\n"
        "- **bias mean(P-R)**: $\\frac{1}{N}\\sum_i e_i$. A positive value means "
        "systematic overprediction; a negative value means systematic "
        "underprediction.\n"
        "- **R²**: $1 - \\frac{\\sum_i e_i^2}{\\sum_i (r_i-\\bar{r})^2}$. Values "
        "closer to 1 indicate that predictions follow reference variation more "
        "closely. It is intentionally omitted from restricted-range bucket plots.\n"
        "\nFor structure energies $E_{r,s}$ and $E_{p,s}$ with $n_s$ atoms, the "
        "reported per-atom energy error is "
        "$e_s^{(E)}=(E_{p,s}-E_{r,s})/n_s$. Energy MAE, RMSE, and bias apply the "
        "scalar formulas above to $e_s^{(E)}$.\n"
        "\nFor reference force vectors $\\mathbf{F}_{r,i}$, predicted force vectors "
        "$\\mathbf{F}_{p,i}$, and vector errors "
        "$\\mathbf{e}_i = \\mathbf{F}_{p,i}-\\mathbf{F}_{r,i}$:\n"
        "\n- **force per-component MAE**: "
        "$\\frac{1}{3N}\\sum_{i=1}^{N}\\sum_{a=1}^{3}|e_{i,a}|$.\n"
        "- **force per-component RMSE**: "
        "$\\sqrt{\\frac{1}{3N}\\sum_{i=1}^{N}\\sum_{a=1}^{3}e_{i,a}^2}$.\n"
        "\n- **force mag-bias**: "
        "$\\frac{1}{N}\\sum_i (\\lVert\\mathbf{F}_{p,i}\\rVert"
        "-\\lVert\\mathbf{F}_{r,i}\\rVert)$.\n"
        "- **force mag-MAE**: "
        "$\\frac{1}{N}\\sum_i |\\lVert\\mathbf{F}_{p,i}\\rVert"
        "-\\lVert\\mathbf{F}_{r,i}\\rVert|$.\n"
        "- **force angle**: "
        "$\\theta_i = \\cos^{-1}\\!\\left(\\frac{\\mathbf{F}_{p,i}\\cdot "
        "\\mathbf{F}_{r,i}}{\\lVert\\mathbf{F}_{p,i}\\rVert"
        "\\lVert\\mathbf{F}_{r,i}\\rVert}\\right)$. "
        "Reported angle means exclude reference forces with magnitude $\\le 0.1$.\n"
        "- **force |par|**: $|\\mathbf{e}_i\\cdot\\hat{\\mathbf{F}}_{r,i}|$, where "
        "$\\hat{\\mathbf{F}}_{r,i}=\\mathbf{F}_{r,i}/"
        "\\lVert\\mathbf{F}_{r,i}\\rVert$.\n"
        "- **force |perp|**: "
        "$|\\mathbf{e}_i-(\\mathbf{e}_i\\cdot\\hat{\\mathbf{F}}_{r,i})"
        "\\hat{\\mathbf{F}}_{r,i}|$.\n"
        "- **bucket force MAE**: "
        "$\\frac{1}{\\sqrt{3}N}\\sum_i \\lVert\\mathbf{e}_i\\rVert$, used as an "
        "approximate per-component scale for easier comparison with overall "
        "per-component MAE.\n"
        "- **quantile bucket**: a reference-value range chosen so buckets contain "
        "approximately equal numbers of samples. Intervals use the notation `[lo, hi)`: "
        "the lower bound is included and the upper bound is excluded, except that the "
        "last bucket includes its upper bound. For example, an energy bucket "
        "`[-86.28, -38.09)` contains structures whose reference energy per atom is "
        "`>= -86.28` and `< -38.09`. Energy buckets are computed from reference "
        "energy per atom, force buckets from reference force-vector magnitude "
        "`|F_ref|`, structure-size buckets from the number of atoms, and numerical-"
        "health buckets from minimum neighbor distance. This makes trends across "
        "small and large reference values easier to compare.\n"
        "- **min-dist**: each atom's nearest-neighbor distance, computed with carnet's "
        "matscipy neighbor list (`carnet.data.neighbor.get_neigh`) so it matches the "
        "neighbor list the model was evaluated with, honoring each structure's `pbc` "
        "(fully periodic, partially periodic, or non-periodic) and `cell`. Atoms with "
        "no neighbor within the cutoff are reported as infinite and dropped from this "
        "table.\n"
    )
    if huber_delta is not None:
        md.append(
            "- **% |err| > delta**: "
            "$100\\times\\frac{1}{N}\\sum_i \\mathbf{1}(|e_i|>\\delta)$. Beyond the "
            "Huber transition $\\delta$, loss grows linearly rather than "
            "quadratically.\n"
        )

    # ================================ ENERGY ================================
    epa_pred, epa_ref = e_pred / n_at, e_ref / n_at
    e_err = epa_pred - epa_ref  # signed, in the dataset's energy unit per atom
    md.append("\n## Energy (per atom)\n")
    energy_rows = [
        ["MAE/atom", f"{e_err.abs().mean():.6f}"],
        ["RMSE/atom", f"{e_err.pow(2).mean().sqrt():.6f}"],
        ["bias mean(P-R)", f"{e_err.mean():+.6f}"],
    ]
    if huber_delta is not None:
        energy_rows.append(
            [
                "% |err| > delta",
                f"{100 * (e_err.abs() > huber_delta).float().mean():.2f}%",
            ]
        )
    md.append(md_table(["metric", f"value ({energy_atom_unit})"], energy_rows) + "\n")
    rows = []
    for lo, hi, m in quantile_buckets(n_at, args.n_buckets):
        rows.append(
            [
                f"[{lo:.0f},{hi:.0f}]",
                int(m.sum()),
                f"{e_err[m].abs().mean():.6f}",
                f"{e_err[m].mean():+.6f}",
            ]
        )
    md.append(
        "\n**MAE/atom and bias by structure-size bucket (`n_atoms`):** "
        "quantile buckets computed from the number of atoms in each structure.\n"
    )
    md.append(
        md_table(
            [
                "n_atoms",
                "count",
                f"MAE/atom ({energy_atom_unit})",
                f"bias ({energy_atom_unit})",
            ],
            rows,
        )
        + "\n"
    )
    ebuckets = list(quantile_buckets(epa_ref, args.n_buckets))
    rows = []
    for lo, hi, m in ebuckets:
        rows.append(
            [
                f"[{lo:.4f},{hi:.4f})",
                int(m.sum()),
                f"{e_err[m].abs().mean():.6f}",
                f"{e_err[m].mean():+.6f}",
            ]
        )
        if huber_delta is not None:
            rows[-1].append(
                f"{100 * (e_err[m].abs() > huber_delta).float().mean():.2f}%"
            )
    md.append(
        "\n**By reference energy/atom bucket:** quantile buckets computed from each "
        "structure's reference energy divided by its number of atoms. For example, "
        "`[-86.28, -38.09)` means `-86.28 <= ref E/atom < -38.09`.\n"
    )
    md.append(
        md_table(
            [
                f"ref E/atom ({energy_atom_unit})",
                "count",
                f"MAE/atom ({energy_atom_unit})",
                f"bias ({energy_atom_unit})",
                *(["% |err| > delta"] if huber_delta is not None else []),
            ],
            rows,
        )
        + "\n"
    )

    # energy figures
    import matplotlib.pyplot as plt

    e_err_np = e_err.numpy()
    fig, ax = plt.subplots(1, 3, figsize=(17, 4.8))
    scatter_panel(
        ax[0], epa_ref, epa_pred, "Energy/atom", energy_atom_unit, 200000, rng
    )
    residual_panel(
        ax[1], epa_ref, epa_pred, "Energy/atom", energy_atom_unit, 200000, rng
    )
    ax[2].hist(e_err_np, bins=80)
    if huber_delta is not None:
        for s in (1, -1):
            ax[2].axvline(s * huber_delta, color="r", ls="--")
    ax[2].set(
        xlabel=f"E/atom error ({energy_atom_unit})",
        ylabel="count",
        title="error distribution"
        if huber_delta is None
        else f"error vs ±delta={huber_delta:g}",
    )
    save_fig(fig, figs / "energy_scatter.pdf")
    fig, ax = plt.subplots(figsize=(5.5, 5))
    density_panel(ax, epa_ref, epa_pred, "Energy/atom", energy_atom_unit, gridsize=60)
    save_fig(fig, figs / "energy_density.pdf")
    bucket_scatter_grid(
        ebuckets,
        lambda m: (epa_ref[m], epa_pred[m]),
        energy_atom_unit,
        ms,
        rng,
        "Energy/atom by reference E/atom quantile bucket (scatter)\n"
        "Buckets use ref E/atom; [lo, hi) includes lo and excludes hi. "
        "Example: [-86.28, -38.09)",
        figs / "energy_buckets_scatter.pdf",
    )
    bucket_grid(
        ebuckets,
        lambda ax, m, t: density_panel(
            ax, epa_ref[m], epa_pred[m], t, energy_atom_unit, gridsize=25
        ),
        "Energy/atom by reference E/atom quantile bucket (density)\n"
        "Buckets use ref E/atom; [lo, hi) includes lo and excludes hi. "
        "Example: [-86.28, -38.09)",
        figs / "energy_buckets_density.pdf",
    )
    md.append(
        "\nFigures: [scatter](figures/energy_scatter.pdf) · "
        "[density](figures/energy_density.pdf) · "
        "[by-bucket scatter](figures/energy_buckets_scatter.pdf) · "
        "[by-bucket density](figures/energy_buckets_density.pdf)\n"
    )

    # top energy outliers
    order = e_err.abs().argsort(descending=True)[: args.top_outliers]
    rows = [
        [
            i.item(),
            int(n_at[i]),
            f"{epa_ref[i]:.3f}",
            f"{e_err[i]:+.6f}",
        ]
        for i in order
    ]
    md.append("\n**Top energy outliers (by |error/atom|):**\n")
    md.append(
        md_table(
            [
                "struct",
                "n_atoms",
                f"ref E/atom ({energy_atom_unit})",
                f"err/atom ({energy_atom_unit})",
            ],
            rows,
        )
        + "\n"
    )

    # ================================ FORCES ================================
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

    md.append("\n## Forces\n")
    sig = mag_ref > 0.1
    force_rows = [
        [f"per-component MAE ({force_unit})", f"{fc_err.mean():.6f}"],
        [f"per-component RMSE ({force_unit})", f"{fc_err.pow(2).mean().sqrt():.6f}"],
        [
            f"magnitude bias mean(|Fp|-|Fr|) ({force_unit})",
            f"{mag_diff.mean():+.6f}",
        ],
        [
            f"magnitude MAE mean(||Fp|-|Fr||) ({force_unit})",
            f"{mag_diff.abs().mean():.6f}",
        ],
        [
            "mean angle, |F_ref|>0.1 (deg)",
            f"{angle[sig].mean():.2f}" if int(sig.sum()) else "n/a",
        ],
    ]
    if huber_delta is not None:
        force_rows.insert(
            -1,
            [
                "% components |err| > delta",
                f"{100 * (fc_err > huber_delta).float().mean():.2f}%",
            ],
        )
    md.append(md_table(["metric", "value"], force_rows) + "\n")
    fbuckets = list(quantile_buckets(mag_ref, args.n_buckets))
    rows = []
    for lo, hi, m in fbuckets:
        angle_mask = m & sig
        rows.append(
            [
                f"[{lo:.2f},{hi:.2f})",
                int(m.sum()),
                f"{fa_err[m].mean() * inv_sqrt3:.6f}",
                f"{mag_diff[m].mean():+.6f}",
                f"{mag_diff[m].abs().mean():.6f}",
                f"{angle[angle_mask].mean():.1f}" if int(angle_mask.sum()) else "n/a",
                f"{err_par[m].abs().mean():.6f}",
                f"{err_perp[m].mean():.6f}",
            ]
        )
    md.append(
        "\n**By |F_ref| bucket:** quantile buckets computed from each atom's reference "
        "force-vector magnitude, `|F_ref|`. "
        "(MAE per-component; par/perp = magnitude/direction "
        f"error; {force_unit}, deg):\n"
    )
    md.append(
        md_table(
            [
                f"|F_ref| ({force_unit})",
                "count",
                f"MAE ({force_unit})",
                f"mag-bias ({force_unit})",
                f"mag-MAE ({force_unit})",
                "angle",
                f"|par| ({force_unit})",
                f"|perp| ({force_unit})",
            ],
            rows,
        )
        + "\n"
    )
    # auto-note on shrinkage
    b0, b1 = (
        float(mag_diff[fbuckets[0][2]].mean()),
        float(mag_diff[fbuckets[-1][2]].mean()),
    )
    note = (
        "magnitude **shrinkage** (overshoots small forces, undershoots large)"
        if b0 > 0 > b1
        else "systematic undershoot"
        if b1 < 0
        else "systematic overshoot"
    )
    md.append(
        f"\n*Auto-note:* magnitude bias runs {b0:+.6f} → {b1:+.6f} "
        f"{force_unit} from smallest to largest |F_ref| → {note}.\n"
    )

    # force figures: overall scatter + density (6 / 5 panels)
    comps = {
        "|F|": (mag_ref, mag_pred),
        "all pooled": (f_ref.reshape(-1), f_pred.reshape(-1)),
        "Fx": (f_ref[:, 0], f_pred[:, 0]),
        "Fy": (f_ref[:, 1], f_pred[:, 1]),
        "Fz": (f_ref[:, 2], f_pred[:, 2]),
    }
    fig, axes = plt.subplots(len(comps), 2, figsize=(12, 4.2 * len(comps)))
    for row, (name, (r, pdv)) in enumerate(comps.items()):
        scatter_panel(axes[row][0], r, pdv, name, force_unit, ms, rng)
        residual_panel(axes[row][1], r, pdv, name, force_unit, ms, rng)
    save_fig(fig, figs / "forces_scatter.pdf")
    fig, axes = plt.subplots(3, 2, figsize=(11, 14))
    for ax, (name, (r, pdv)) in zip(axes.flat, comps.items()):
        density_panel(ax, r, pdv, name, force_unit)
    axes.flat[5].axis("off")
    save_fig(fig, figs / "forces_density.pdf")

    # force figures: per-bucket grids (pooled components within each |F_ref| bucket)
    bucket_scatter_grid(
        fbuckets,
        lambda m: (f_ref[m].reshape(-1), f_pred[m].reshape(-1)),
        force_unit,
        ms,
        rng,
        "Force components by |F_ref| quantile bucket (scatter)\n"
        "Buckets use each atom's reference force-vector magnitude |F_ref|; "
        "[lo, hi) includes lo and excludes hi",
        figs / "forces_buckets_scatter.pdf",
    )
    bucket_grid(
        fbuckets,
        lambda ax, m, t: density_panel(
            ax, f_ref[m].reshape(-1), f_pred[m].reshape(-1), t, force_unit
        ),
        "Force components by |F_ref| quantile bucket (density)\n"
        "Buckets use each atom's reference force-vector magnitude |F_ref|; "
        "[lo, hi) includes lo and excludes hi",
        figs / "forces_buckets_density.pdf",
    )
    md.append(
        "\nFigures: [scatter](figures/forces_scatter.pdf) · "
        "[density](figures/forces_density.pdf) · "
        "[by-bucket scatter](figures/forces_buckets_scatter.pdf) · "
        "[by-bucket density](figures/forces_buckets_density.pdf)\n"
    )

    # top force outliers + by-element
    order = fa_err.argsort(descending=True)[: args.top_outliers]
    rows = [
        [
            int(struct[i]),
            int(z[i]),
            f"{mag_ref[i]:.2f}",
            f"{fa_err[i]:.6f}",
            f"{mind[i]:.2f}" if torch.isfinite(mind[i]) else "n/a",
        ]
        for i in order
    ]
    md.append("\n**Top force outliers (by |F error|):**\n")
    md.append(
        md_table(
            [
                "struct",
                "Z",
                f"|F_ref| ({force_unit})",
                f"|F_err| ({force_unit})",
                f"min-dist({length_unit})",
            ],
            rows,
        )
        + "\n"
    )
    # per-species force error: signed bias mean(F_pred - F_ref) and per-component MAE
    species_rows = []
    for zz in z.unique().tolist():
        m = z == zz
        cnt = int(m.sum())
        if cnt < args.min_species_count:
            continue
        species_rows.append(
            (zz, symbol_of(zz), cnt, float(err[m].mean()), float(err[m].abs().mean()))
        )
    species_rows.sort(key=lambda r: r[0])  # by atomic number, ascending
    min_note = (
        f" (min {args.min_species_count} atoms)" if args.min_species_count > 1 else ""
    )
    md.append(
        f"\n**Force error by chemical species{min_note}:** ordered by atomic number; "
        "bias is the mean signed component error `mean(F_pred - F_ref)`, MAE the mean "
        "absolute component error.\n"
    )
    md.append(
        md_table(
            [
                "species",
                "Z",
                "count",
                f"bias ({force_unit})",
                f"MAE ({force_unit})",
            ],
            [
                [sym, zz, cnt, f"{diff:+.6f}", f"{mae:.6f}"]
                for zz, sym, cnt, diff, mae in species_rows
            ],
        )
        + "\n"
    )
    if species_rows:
        # Same data, three orderings: by atomic number, by signed bias (overshoot at top
        # grading down to undershoot), and by MAE (worst first). Each shares the bias +
        # MAE two-panel layout.
        species_force_bar(
            species_rows,
            force_unit,
            figs / "forces_by_species.pdf",
            order_note="ordered by atomic number",
        )
        species_force_bar(
            sorted(species_rows, key=lambda r: -r[3]),
            force_unit,
            figs / "forces_by_species_by_bias.pdf",
            order_note="ranked by force bias (positive/overshoot at top, "
            "negative/undershoot at bottom)",
        )
        species_force_bar(
            sorted(species_rows, key=lambda r: -r[4]),
            force_unit,
            figs / "forces_by_species_by_mae.pdf",
            order_note="ranked by per-component MAE (worst first)",
        )
        md.append(
            "\nFigures (per-species bias & MAE): "
            "[by atomic number](figures/forces_by_species.pdf) · "
            "[ranked by |bias|](figures/forces_by_species_by_bias.pdf) · "
            "[ranked by MAE](figures/forces_by_species_by_mae.pdf)\n"
        )

    # ============================= BREAKDOWN BY SUBSET =============================
    # If the dataset carries a `subset` column (e.g. MAD's MC3D / MC2D / clusters /
    # molcrys / molfrags), report energy and force errors per subset; silently skip
    # otherwise. This also subsumes a periodicity-type breakdown when subsets encode it.
    if "subset" in df.columns:
        struct_subset = np.array(df["subset"].astype(str).tolist(), dtype=object)
        atom_subset = struct_subset[struct.numpy()]
        rows = []
        for sub in sorted(set(struct_subset.tolist())):
            sm = torch.tensor(struct_subset == sub)
            am = torch.tensor(atom_subset == sub)
            rows.append(
                [
                    sub,
                    int(sm.sum()),
                    int(am.sum()),
                    f"{e_err[sm].abs().mean():.6f}",
                    f"{e_err[sm].mean():+.6f}",
                    f"{err[am].abs().mean():.6f}",
                    f"{mag_diff[am].mean():+.6f}",
                ]
            )
        md.append("\n## Breakdown by subset\n")
        md.append(
            "\nPer-`subset` errors. Energy is per atom; force MAE is per component and "
            "force mag-bias is `mean(|F_pred| - |F_ref|)`.\n"
        )
        md.append(
            md_table(
                [
                    "subset",
                    "structs",
                    "atoms",
                    f"E/atom MAE ({energy_atom_unit})",
                    f"E/atom bias ({energy_atom_unit})",
                    f"F MAE ({force_unit})",
                    f"F mag-bias ({force_unit})",
                ],
                rows,
            )
            + "\n"
        )

    # ================================ STRESS ================================
    def stress9(x):
        # Coerce each row to a flat 9-vector; null/ragged rows (e.g. stress=null filled
        # with a NaN scalar by pandas for clusters / partially-periodic structures)
        # become all-NaN so they can be masked out below instead of raising on a ragged
        # np.array(...) build.
        a = np.asarray(x, dtype=float).reshape(-1)

        return a if a.size == 9 else np.full(9, np.nan)

    if has_stress:
        s_ref = torch.tensor(
            np.stack([stress9(x) for x in df["stress"]]), dtype=torch.float64
        )
        s_pred = torch.tensor(
            np.stack([stress9(x) for x in df["pred_stress"]]), dtype=torch.float64
        )
        finite = torch.isfinite(s_ref).all(1) & torch.isfinite(s_pred).all(1)
        s_ref, s_pred = s_ref[finite], s_pred[finite]
        # In a mixed dataset, only fully-periodic structures carry reference stress; the
        # rest are masked above. Skip the section entirely if none survive.
        has_stress = int(finite.sum()) > 0

    if has_stress:
        serr = (s_pred - s_ref).reshape(-1)
        md.append(f"\n## Stress ({stress_unit})\n")
        md.append(
            f"\nReference stress available for **{int(finite.sum())} / {len(df)}** "
            "structures (the rest -- clusters and partially-periodic systems -- carry "
            "no reference stress and are excluded).\n"
        )
        stress_rows = [
            ["per-component MAE", f"{serr.abs().mean():.6f}"],
            ["per-component RMSE", f"{serr.pow(2).mean().sqrt():.6f}"],
            ["bias mean(P-R)", f"{serr.mean():+.6f}"],
        ]
        if huber_delta is not None:
            stress_rows.append(
                [
                    "% |err| > delta",
                    f"{100 * (serr.abs() > huber_delta).float().mean():.2f}%",
                ]
            )
        md.append(md_table(["metric", f"value ({stress_unit})"], stress_rows) + "\n")
        fig, axes = plt.subplots(1, 2, figsize=(11, 5))
        scatter_panel(axes[0], s_ref, s_pred, "Stress components", stress_unit, ms, rng)
        residual_panel(
            axes[1], s_ref, s_pred, "Stress components", stress_unit, ms, rng
        )
        save_fig(fig, figs / "stress_scatter.pdf")
        fig, ax = plt.subplots(figsize=(5.5, 5))
        density_panel(ax, s_ref, s_pred, "Stress components", stress_unit)
        save_fig(fig, figs / "stress_density.pdf")
        md.append(
            "\nFigures: [scatter](figures/stress_scatter.pdf) · "
            "[density](figures/stress_density.pdf)\n"
        )

    # ================================ NUMERICAL ================================
    md.append("\n## Numerical health\n")
    n_bad = int(torch.isnan(f_pred).sum() + torch.isinf(f_pred).sum())
    fm = torch.isfinite(mind)
    rows = []
    if int(fm.sum()) > 0:
        rows = [
            [
                f"[{lo:.2f},{hi:.2f})",
                int(m.sum()),
                f"{fa_err[fm][m].mean() * inv_sqrt3:.6f}",
            ]
            for lo, hi, m in quantile_buckets(mind[fm], args.n_buckets)
        ]
    md.append(f"\nNaN/Inf in predicted forces: **{n_bad}**\n")
    md.append(
        "\n**Force MAE vs min-neighbor-distance bucket:** quantile buckets computed "
        "from each atom's minimum neighbor distance, computed with carnet's matscipy "
        "neighbor list honoring each structure's `pbc` and `cell`.\n"
    )
    md.append(
        md_table([f"min-dist({length_unit})", "count", f"MAE ({force_unit})"], rows)
        + "\n"
    )

    (out / "report.md").write_text("\n".join(md))
    print(
        f"[info] wrote {out / 'report.md'} and {len(list(figs.glob('*.pdf')))} PDF figures"
    )


if __name__ == "__main__":
    main()
