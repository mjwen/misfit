"""Render the legacy matplotlib report from an analysis payload.

``analyze_errors.py`` writes ``analysis_payload.json`` with all metrics, table data,
and plot-ready raw arrays. This renderer consumes that payload and preserves the
previous Markdown/PDF output for compatibility.

Example::

    misfit plot \
        --payload error_analysis_results/analysis_payload.json \
        --out-dir error_analysis_results
"""

from __future__ import annotations

from pathlib import Path

from .analyze_errors import symbol_of


# --------------------------------------------------------------------------------------
# pure helpers (no carnet)
# --------------------------------------------------------------------------------------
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


def _format_metric(metric):
    """Format a payload metric dict ``{name, value, unit}`` as a display string.

    Signed metrics (MBE / bias) get an explicit sign; percentage and angle units are
    formatted without a trailing unit token. ``None`` values render as ``n/a``.
    """
    value, unit, name = metric.get("value"), metric.get("unit"), metric["name"]
    if value is None:
        return "n/a"
    if unit == "%":
        return f"{value:.2f}%"
    if unit == "deg":
        return f"{value:.2f}"
    signed = "mbe" in name.lower() or "bias" in name.lower()
    num = f"{value:+.6f}" if signed else f"{value:.6f}"

    return f"{num} {unit}" if unit else num


def metrics_table(metrics):
    """Render a payload ``metrics`` list as a two-column ``metric | value`` table."""
    return md_table(
        ["metric", "value"], [[m["name"], _format_metric(m)] for m in metrics]
    )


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


# --------------------------------------------------------------------------------------
def render_report(
    payload_file: str = "error_analysis_results/analysis_payload.json",
    out_dir: str | None = None,
    n_buckets: int = 10,
    max_scatter: int | None = None,
) -> None:
    """Build ``report.md`` and ``figures/`` from an analysis payload.

    Args:
        payload_file: Path to ``analysis_payload.json`` written by ``misfit analyze``.
        out_dir: Output directory; defaults to the payload file's parent.
        n_buckets: Number of quantile buckets for the breakdown figures. This is a
            rendering choice, so it lives here rather than in the analysis payload.
        max_scatter: Maximum points per scatter plot; ``None`` plots all points. Like
            ``n_buckets``, this is a rendering choice rather than analysis input.
    """
    import json

    import matplotlib
    import numpy as np
    import torch

    matplotlib.use("Agg")

    payload_path = Path(payload_file)
    payload = json.loads(payload_path.read_text())
    config = payload.get("config", {})
    units = payload.get("units", {})
    provenance = payload.get("provenance", {})
    energy = payload["energy"]
    forces = payload["forces"]
    stress = payload.get("stress", {})
    numerical = payload.get("numerical_health", {})

    loss_type = config.get("loss_type", "unknown")
    huber_delta = config.get("huber_delta")
    huber_deltas = config.get("huber_deltas", {})
    energy_huber_delta = huber_deltas.get("energy", huber_delta)
    min_species_count = config.get("min_species_count", 1)
    out = Path(out_dir or payload_path.parent)
    figs = out / "figures"
    figs.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(0)
    ms = max_scatter
    energy_unit = units.get("energy", "eV")
    length_unit = units.get("length", "Å")
    energy_atom_unit = units.get("energy_per_atom", f"{energy_unit}/atom")
    force_unit = units.get("force", f"{energy_unit}/{length_unit}")
    stress_unit = units.get("stress", f"{energy_unit}/{length_unit}³")

    # Every array below is read from the analysis payload; this renderer never recomputes
    # the analysis. The quantile buckets, scatter/density figures, and per-species/subset
    # aggregations further down are rendering choices derived from these same arrays.
    eplots, fplots = energy["plots"], forces["plots"]
    epa_ref = torch.tensor(eplots["ref_per_atom"], dtype=torch.float64)
    epa_pred = torch.tensor(eplots["pred_per_atom"], dtype=torch.float64)
    n_at = torch.tensor(eplots["n_atoms"], dtype=torch.float64)
    struct_subset = eplots.get("subsets")

    f_ref = torch.tensor(fplots["ref"], dtype=torch.float64)
    f_pred = torch.tensor(fplots["pred"], dtype=torch.float64)
    mag_ref = torch.tensor(fplots["ref_magnitude"], dtype=torch.float64)
    mag_pred = torch.tensor(fplots["pred_magnitude"], dtype=torch.float64)
    z = torch.tensor(fplots["atomic_numbers"], dtype=torch.long)
    atom_subset = fplots.get("subsets")
    # min_distances ship in the payload only when analysis was run with an r_cut;
    # non-finite values are serialized as null, so map them back to inf.
    md_list = fplots.get("min_distances")
    has_min_dist = md_list is not None
    mind = torch.tensor(
        [float("inf") if v is None else v for v in md_list]
        if has_min_dist
        else [float("inf")] * int(f_ref.shape[0]),
        dtype=torch.float64,
    )
    if not has_min_dist:
        print(
            "[warn] no min-neighbor distances in payload; run "
            "'misfit analyze --r-cut ...' to include that diagnostic."
        )

    has_stress = bool(stress.get("available"))
    n_struct = provenance.get("structures_analyzed", int(epa_ref.numel()))
    n_atoms_total = provenance.get("atoms_analyzed", int(z.numel()))

    md = ["# Error-analysis report\n"]
    prov_rows = [["predictions", f"`{provenance.get('predictions', '')}`"]]
    if provenance.get("checkpoint"):
        prov_rows.append(["checkpoint", f"`{provenance['checkpoint']}`"])
    if provenance.get("test_json"):
        prov_rows.append(["test set", f"`{provenance['test_json']}`"])
    if provenance.get("n_sampled") is not None:
        sampled = (
            f"{provenance['n_sampled']} of {provenance.get('n_total', '?')} "
            f"(dropped {provenance.get('n_dropped_unsupported', 0)} "
            "with unsupported species)"
        )
        prov_rows.append(["structures sampled", sampled])
    prov_rows += [
        ["loss type", loss_type],
        [
            "Huber delta",
            huber_deltas or (huber_delta if huber_delta is not None else "n/a"),
        ],
        ["structures / atoms analyzed", f"{n_struct} / {n_atoms_total}"],
        ["stress analyzed", has_stress],
        ["buckets", n_buckets],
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
        "- **MBE mean(P-R)** (mean bias error): $\\frac{1}{N}\\sum_i e_i$. A positive "
        "value means systematic overprediction; a negative value means systematic "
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
    if huber_deltas or huber_delta is not None:
        md.append(
            "- **% |err| > delta**: "
            "$100\\times\\frac{1}{N}\\sum_i \\mathbf{1}(|e_i|>\\delta)$. Beyond the "
            "Huber transition $\\delta$, loss grows linearly rather than "
            "quadratically.\n"
        )

    # ================================ ENERGY ================================
    # Headline metrics come straight from the payload; e_err is only used below for the
    # render-time bucket aggregations and figures.
    e_err = epa_pred - epa_ref  # signed, in the dataset's energy unit per atom
    md.append("\n## Energy (per atom)\n")
    md.append(metrics_table(energy["metrics"]) + "\n")
    rows = []
    for lo, hi, m in quantile_buckets(n_at, n_buckets):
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
    ebuckets = list(quantile_buckets(epa_ref, n_buckets))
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
        if energy_huber_delta is not None:
            rows[-1].append(
                f"{100 * (e_err[m].abs() > energy_huber_delta).float().mean():.2f}%"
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
                *(["% |err| > delta"] if energy_huber_delta is not None else []),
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
    if energy_huber_delta is not None:
        for s in (1, -1):
            ax[2].axvline(s * energy_huber_delta, color="r", ls="--")
    ax[2].set(
        xlabel=f"E/atom error ({energy_atom_unit})",
        ylabel="count",
        title="error distribution"
        if energy_huber_delta is None
        else f"error vs ±delta={energy_huber_delta:g}",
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

    # top energy outliers (precomputed in the payload)
    rows = [
        [
            o["structure"],
            o["n_atoms"],
            f"{o['ref_energy_per_atom']:.3f}",
            f"{o['error_per_atom']:+.6f}",
        ]
        for o in energy["outliers"]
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
    # Headline metrics come from the payload; the vector decompositions below are
    # render-time derivations used only for the breakdown buckets and figures.
    err = f_pred - f_ref
    fa_err = err.norm(dim=-1)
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
    md.append(metrics_table(forces["metrics"]) + "\n")
    fbuckets = list(quantile_buckets(mag_ref, n_buckets))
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
    # auto-note on magnitude shrinkage (precomputed in the payload)
    if forces.get("auto_note"):
        md.append(f"\n*Auto-note:* {forces['auto_note']}\n")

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

    # top force outliers (precomputed in the payload)
    rows = [
        [
            o["structure"],
            o["atomic_number"],
            f"{o['ref_force_magnitude']:.2f}",
            f"{o['force_error_magnitude']:.6f}",
            f"{o['min_distance']:.2f}" if o.get("min_distance") is not None else "n/a",
        ]
        for o in forces["outliers"]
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
        if cnt < min_species_count:
            continue
        species_rows.append(
            (zz, symbol_of(zz), cnt, float(err[m].mean()), float(err[m].abs().mean()))
        )
    species_rows.sort(key=lambda r: r[0])  # by atomic number, ascending
    min_note = f" (min {min_species_count} atoms)" if min_species_count > 1 else ""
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
    if struct_subset is not None and atom_subset is not None:
        struct_sub = np.array(struct_subset, dtype=object)
        atom_sub = np.array(atom_subset, dtype=object)
        rows = []
        for sub in sorted(set(struct_sub.tolist())):
            sm = torch.tensor(struct_sub == sub)
            am = torch.tensor(atom_sub == sub)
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
    if has_stress:
        splots = stress["plots"]
        s_ref = torch.tensor(splots["ref_components"], dtype=torch.float64)
        s_pred = torch.tensor(splots["pred_components"], dtype=torch.float64)
        ref_count = stress.get("reference_count", 0)
        total = stress.get("total_structures", n_struct)
        md.append(f"\n## Stress ({stress_unit})\n")
        md.append(
            f"\nReference stress available for **{ref_count} / {total}** "
            "structures (the rest -- clusters and partially-periodic systems -- carry "
            "no reference stress and are excluded).\n"
        )
        md.append(metrics_table(stress["metrics"]) + "\n")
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
    n_bad = numerical.get("nan_inf_predicted_forces", 0)
    fm = torch.isfinite(mind)
    rows = []
    if int(fm.sum()) > 0:
        rows = [
            [
                f"[{lo:.2f},{hi:.2f})",
                int(m.sum()),
                f"{fa_err[fm][m].mean() * inv_sqrt3:.6f}",
            ]
            for lo, hi, m in quantile_buckets(mind[fm], n_buckets)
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
