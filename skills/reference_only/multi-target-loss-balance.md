# Multi-Target Loss Balance

## Hypothesis

Energy, force, stress, and auxiliary labels have different scales and counts, so
one target can dominate training before any model-specific issue appears.

## Method

Use reference data only.

1. Count target terms per structure, such as one energy, `3N` force components,
   six or nine stress components, and optional auxiliary labels.
2. Estimate typical target magnitudes and intended metric scales for each target.
3. Choose initial loss weights so each target contributes deliberately rather
   than by accidental target count or unit scale.
4. Record which targets are unavailable or masked for some records.
5. Define per-target metrics and missing-label reporting before training starts.

## Observations From The Test

Typical observations that support this hypothesis:

- Force terms vastly outnumber energy and stress terms.
- Auxiliary labels are missing for a nontrivial fraction of structures.
- One target has much heavier tails than the others.
- A target's units or sign convention are uncertain.

## Actions To Take

If the hypothesis is supported:

- Normalize or weight targets explicitly.
- Mask missing auxiliary labels rather than filling them silently when the model
  should not learn from missing values.
- Report per-target metrics separately and avoid judging unavailable targets as
  zero error.

If the hypothesis is not supported:

- Use simpler target weights, but document the assumed units and term counts.
