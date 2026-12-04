# Distributional Outlier Records

## Hypothesis

A record can sit in the extreme tail of a reference quantity's distribution.
This applies to any target the dataset carries, at two granularities:

- **Per-structure, global baseline** — energy per atom, `max_i ||F_i||`, stress
  norm, or (when present) per-structure magnetic-force magnitude, compared
  against the whole dataset.
- **Per-atom, per-element baseline** — a single atom whose magnetic moment
  (`magmom`) is far outside the distribution of *its element*: an unusually
  high-spin site, a flipped spin, or a rare arrangement. The host structure can
  be geometrically and energetically ordinary while one atom is the lone moment
  extreme.

These tail records may be legitimate high-energy frames or rare configurations,
but they can dominate training gradients, distort the loss scale, or expose
regions not representative of the intended application. The check is one method —
"is this value in the tail of its reference distribution" — applied with the
appropriate baseline. It uses a *global* baseline; the
[Trajectory-Relative Outlier Records](trajectory-relative-outlier-records.md)
check uses a per-trajectory baseline instead, and can catch spikes this one
misses. The per-element moment case here is a distributional *extreme*, distinct
from
[Symmetry Consistency Of Equivariant Labels](symmetry-consistency-of-labels.md)
(disagreement among symmetry-equivalent sites, not a rare value).

## Method

Use reference data only. Run the same tail scan on each target, choosing the
scalar and baseline from the table.

| Target | Scalar | Baseline | Tail |
| --- | --- | --- | --- |
| Energy | energy per atom, `E / n_atoms` | dataset-global | both |
| Force | `max_i ||F_i||` per structure | dataset-global | upper |
| Stress | stress-tensor norm (Frobenius or max\|eigenvalue\|) | dataset-global | upper |
| Magnetic force | `max_i ||G_i||` per structure, **only if a reference magnetic force is stored** | dataset-global | upper |
| Magnetic moment | per-atom moment (signed projection for collinear, norm for non-collinear) | per element | both |

1. Compute the scalar(s) above. Energy and moment are two-tailed (both extremes
   are suspect); force, stress, and magnetic force are one-tailed. Site
   force/magnetic-force norms come from the per-atom arrays; for the moment case
   use `_moment_component` / `moment_error_table` in
   [`../scripts/error_diagnostics.py`](../scripts/error_diagnostics.py), which
   returns per atom the moment and a per-element `moment_z`.
2. Plot each target's distribution on linear and log scales. For moments, plot
   per element separately.
3. Report counts beyond fixed, physically meaningful thresholds (force e.g. `5`,
   `10`, `20`, `30 eV/A`; stress and magnetic-force cuts from the dataset scale;
   moment beyond a value physically implausible for the element).
4. Report robust statistical outliers — median/MAD bounds or high quantiles
   (99%, 99.5%, 99.9%; both tails for energy and moment). For moments, read
   `moment_z` together with the absolute moment: an element with tiny, tightly
   clustered moments can post a large `moment_z` from a physically trivial
   deviation, so require the atom to also be extreme in absolute magnitude for
   its element.
5. Build a per-structure table with one column per target scalar and its rank,
   so a single record's standing across all targets is visible at once. Flag
   records extreme in several targets simultaneously: that points to one shared
   cause (a rare, high-energy configuration) rather than independent label
   errors. Cross-check flagged structures against the energy-per-atom
   distribution — an out-of-distribution moment often coincides with a
   high-energy, metastable frame.
6. Inspect top outliers by structure ID, composition, provenance, minimum
   interatomic distance, net force, and related trajectory or relaxation frames.
   Confirm a flag is not a geometry artifact: check that the minimum interatomic
   distance is normal and the other target labels are not themselves outliers.
7. Compare each suspicious frame against neighboring frames from the same
   trajectory, relaxation, or source structure when provenance allows it.

## Observations From The Test

Typical observations that support this hypothesis:

- One or more target distributions have a long tail relative to the median.
- A small fraction of structures accounts for most of the largest magnitudes in
  a given target.
- Some tail records are internally consistent: net force near zero, stable atom
  ordering, no severe short contact.
- A single record recurs across several targets' tails — often a rare,
  high-energy state that is simultaneously a high-force and high-magnetic-force
  outlier.
- One atom carries a moment that is the dataset extreme for its element (for
  example, the only atom above a physically meaningful threshold) while every
  other atom of that element clusters tightly, and its host structure is
  otherwise unremarkable and sits in the high-energy tail.
- The moment extreme is a discrete tail event (one or a few atoms), not a broad
  shoulder of the distribution.

Example pattern: a structure can have force-balanced labels and reasonable
nearest-neighbor distances, but still contain one or two atoms with forces above
`10 eV/A`, or one atom whose moment is the sole dataset extreme for its element.
Such records are not necessarily corrupted, but they are stress cases for
training and evaluation.

## Actions To Take

If the hypothesis is supported:

- Tag tail records explicitly in the dataset manifest, per target, so downstream
  code knows which target (and, for moments, which atom) each record is extreme
  in.
- For an extreme magnetic moment at ordinary coordination, verify the reference
  label before trusting it: it can be a DFT calculation that converged to a
  spurious or metastable spin state rather than the ground state. Escalate for
  manual inspection.
- Remove extreme records above a hard threshold (e.g. force `20`-`30 eV/A`, or
  the analogous stress/magnetic-force cut) for ordinary near-equilibrium
  training.
- Define a stress-test subset per target — or a shared one for records extreme
  across targets — for specialized training or evaluation. Treat a valid-but-rare
  high-spin record as evidence of an undersampled magnetic regime when planning
  additional data.
- Keep tail records only if they are in-domain for the intended model use; if
  keeping them, pass their tags to the training pipeline so weighting or loss
  choices can handle them deliberately (see the training-planning playbooks on
  loss scale and rare-regime sampling). Once a model exists, hand flagged records
  to
  [Error Concentrates At Reference-Value Extremes](../with_predictions/error-concentrates-at-reference-value-extremes.md)
  to test whether the extreme actually drives the prediction error.

If the hypothesis is not supported:

- Keep the records and look for other causes, such as symmetry-label artifacts,
  chemistry coverage, structure-label mismatch, or target imbalance.
