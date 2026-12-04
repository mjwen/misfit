# Label-Structure Consistency

## Hypothesis

A record may have a mismatch between structure and labels, such as permuted atom
order, nonzero net force, invalid shapes, nonfinite values, or inconsistent
stress representation.

## Method

Use reference data only.

1. Verify finite energy, forces, stress, charges, and moments.
2. Check force shape is `(nsites, 3)` and per-site labels have length `nsites`.
3. Check stress shape and convert Voigt notation consistently.
4. Compute net force and compare against a tight tolerance.
5. Confirm repeated versions of the same structure ID agree across dataset
   releases when possible.
6. For suspicious examples, inspect per-site forces and atom ordering manually.

## Observations From The Test

Typical observations that support this hypothesis:

- Force labels differ between dataset versions for the same structure ID.
- Atom order differs between structure and labels.
- Net force is unexpectedly large for a static reference calculation.
- Stress is not symmetric, has the wrong shape, or uses inconsistent units/sign.
- The record has nonfinite labels or per-site arrays that do not match `nsites`.

Typical observations that argue against corruption:

- Dataset versions agree exactly for the same structure ID.
- Net force is near zero.
- Per-site arrays match the atom order and `nsites`.
- Geometry is plausible, even if the force magnitude is large.

## Actions To Take

If the hypothesis is supported:

- Remove corrupted records from all training and evaluation splits.
- Keep a separate manifest of removed records and the exact reason.
- Prefer hard exclusion for nonfinite values, invalid shapes, and severe
  label-structure mismatch.

If the hypothesis is not supported:

- Treat the record as physically difficult or out-of-distribution rather than
  corrupted.
