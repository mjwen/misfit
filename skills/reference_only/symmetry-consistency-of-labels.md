# Symmetry Consistency Of Equivariant Labels

## Hypothesis

Reference labels must transform correctly under the symmetry group of the
configuration. Sites (or components) related by a symmetry operation carry
labels related by the same operation; a label that violates this is either a
numerical/labeling artifact or evidence that the true symmetry is lower than
assumed. This is a general equivariance check, not specific to magnetic moments:
forces, stress, magnetic moments, and — when present — magnetic forces are all
constrained, each according to its tensor character. The check is only as
meaningful as the group it is run against, so **the symmetry group used must be
chosen deliberately and reported explicitly**; the wrong group produces both
false positives and false negatives.

## Method

Use reference data only.

### Step 0 — Choose and report the symmetry group

The correct group depends on the quantity's tensor/time-reversal character and on
whether spin-orbit coupling (SOC) was in the reference calculation.

Transformation laws under an operation `g = {R | t}` (point part `R`, possibly
improper) and time reversal `θ`:

| Quantity | Tensor character | Transforms as | Time reversal |
| --- | --- | --- | --- |
| Energy | scalar | invariant | even |
| Force `F` | polar (true) vector | `F(g·i) = R F(i)` | even |
| Stress `σ` | rank-2 symmetric tensor | `σ → R σ Rᵀ` | even |
| Magnetic moment `m` | **axial** (pseudo) vector | `m(g·i) = det(R) · R m(i)` | **odd** (`m → −m`) |
| Magnetic force `−dE/dm` | axial vector | same as `m` | **odd** |

Candidate groups, from largest to smallest:

| Group | Determined from | Correct for | Notes |
| --- | --- | --- | --- |
| Crystallographic (nonmagnetic) space group `G0` | positions + species only (e.g. spglib) | polar/tensor labels (`F`, `σ`) **iff** the magnetic order does not lower symmetry | upper bound; magnetism generally lowers it |
| Magnetic (Shubnikov) space group `M ⊆ G0 × {1, θ}` | positions + species + moment vectors, spin-aware engine | `m`, magnetic force, `F`, `σ` when **SOC is present** (spins locked to lattice) | antiunitary operations map up-spin to down-spin sublattices |
| Spin space group | lattice ops decoupled from spin rotations, spin-aware engine | the **SOC-free / nonrelativistic** limit (collinear or non-collinear without SOC) | larger than `M`; the right group for most MTP-style / collinear MLIP data |

Guidance:

- **Do not test magnetic moments (or magnetic forces) against the bare
  nonmagnetic `G0`.** Because `m` is axial and time-odd, a `G0` operation can
  relate two sites that legitimately carry *opposite* moments — e.g. the two
  sublattices of a collinear antiferromagnet are related by a `G0` translation
  or rotation, yet must have `m` of opposite sign. A naive `G0` orbit check
  flags this correct order as an inconsistency. Use `M` (where that operation is
  combined with `θ`), or, in the collinear SOC-free case, test only the moment
  *magnitude* `|m|` over spatial orbits and let the spin group handle the sign.
- **For `F` and `σ`, `G0` is the natural scaffold group, but a violation may be
  real physics, not a bad label.** If the magnetic configuration breaks a `G0`
  operation (magnetostriction, a symmetry-lowering spin arrangement), two
  `G0`-equivalent atoms can legitimately feel different forces. Treat force/stress
  symmetry violations as candidate symmetry-breaking to inspect, and confirm
  against `M` before calling them label errors.
- **Match the group to the reference physics.** If the DFT was collinear without
  SOC (common for MTP and many MLIP datasets), the spin space group / `|m|`-over-
  spatial-orbits picture applies. If SOC was on and moment directions are
  physical, use the magnetic space group.
- **Report, for every run:** which group (nonmagnetic `G0` / magnetic `M` / spin
  space group), the engine and version (e.g. spglib for `G0` and magnetic
  symmetry; a spin-space-group-aware tool for the SOC-free case), the tolerances
  (`symprec`, `angle_tolerance`, and any magnetic-moment tolerance), and whether
  SOC was in the reference calculation.

### Step 1 — Run the equivariance check per quantity

1. Build symmetry orbits (sites related by the chosen group's operations) and,
   for each operation, its point part `R` and `det(R)`.
2. For each orbit and each quantity, apply the correct transform from the table
   and measure the residual spread after transforming labels into a common
   frame:
   - forces: spread of `R⁻¹ F(g·i)` across the orbit;
   - stress: spread of `Rᵀ σ R` (a single-site tensor if per-atom, else the
     global stress under the full group);
   - moments / magnetic forces: spread of `det(R) · R⁻¹ m(g·i)` (with the time-
     reversal / spin-flip bookkeeping the chosen group prescribes), or of `|m|`
     in the collinear SOC-free case.
   - **energy is a global scalar invariant, so it has no intra-configuration
     orbit** — the per-site residual test above does not apply. Its symmetry
     statement is *cross-configuration*: whole configurations related by a group
     operation must have identical total energy. Check it by grouping
     configurations that are symmetry-related, duplicate, or near-duplicate
     (rigid rotation/reflection/inversion of the cell, a lattice-preserving
     permutation of identical atoms, or — **only when SOC is off** — a global
     spin flip `m → −m`) and measuring the spread of total energy within each
     such class. With SOC on, a global spin flip need not preserve energy, so the
     group declared in Step 0 governs this test as well. This overlaps with the
     duplicate-structure check in
     [Label-Structure Consistency](label-structure-consistency.md); use that
     playbook when the equivalence classes come from duplicate/near-duplicate
     structures rather than exact group operations.
3. Check independent label sources separately; do not use one partitioning or
   symmetry scheme to validate another.
4. Use separate category IDs for each quantity, each label source, and strict
   versus loose symmetry checks.
5. Compare strict symmetry against a looser, FYI-only tolerance for distorted MD
   structures (an MD snapshot is rarely at exact symmetry; a strict check on it
   will over-report).
6. Summarize violations by quantity, element, source structure, provenance, and
   split.

## Observations From The Test

Typical observations that support this hypothesis:

- Within a symmetry orbit, a quantity's transformed labels disagree beyond the
  reference's own numerical noise floor.
- Two label schemes, or two symmetry tolerances, disagree on which records are
  problematic.
- Moment orbits show large within-orbit spread of `|m|` under one scheme while
  another is nearly clean.
- Force or stress orbit violations coincide with a magnetic arrangement that
  lowers `G0` — the "violation" is real symmetry breaking, and re-checking
  against the magnetic space group `M` removes it.
- Strict-symmetry checks catch highly symmetric records; loose-symmetry checks
  mostly provide FYI diagnostics for distorted MD frames.
- Violations cluster in specific elements, oxidation states, partitioning
  schemes, or provenance.

## Actions To Take

If the hypothesis is supported (genuine label/symmetry inconsistency):

- Remove or downweight affected records for training on the affected quantity.
- Keep a record for other targets if their labels are clean and the pipeline can
  mask the bad one (e.g. keep energy/force training, mask magnetic labels).
- Analyze each quantity and each label source separately; do not merge different
  causes into one category.

If a force/stress violation turns out to be real symmetry breaking (not a label
error):

- Do not remove the record. Re-run the check against the magnetic space group so
  the group matches the physics, and treat the record as a legitimate
  lower-symmetry configuration.

If the hypothesis is not supported:

- Keep the records and focus on force/stress/energy magnitude quality,
  distributional or trajectory-relative outliers, or model calibration.
