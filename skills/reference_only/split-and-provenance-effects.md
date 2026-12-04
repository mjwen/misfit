# Split And Provenance Effects

## Hypothesis

Problematic records cluster by provenance, trajectory step, source identifier, or
train/validation/test split. This can make a split unrepresentative or make
training less stable in specific regimes.

## Method

Use reference data only.

1. Parse source IDs and provenance fields that distinguish static structures,
   MD frames, relaxations, generated structures, or other data sources.
2. Use explicit provenance fields as the actual MD or relaxation step when
   available; do not assume a filename or ID suffix has that meaning.
3. Count reference-data problem categories by split and by provenance fields.
4. For each original structure or trajectory family, compare suspicious frames
   to neighboring sampled frames.
5. Summarize whether high-force, symmetry, nonfinite, or shape problems are
   concentrated in a small number of provenance groups.

## Observations From The Test

Typical observations that support this hypothesis:

- Problem categories cluster in a specific split or provenance source.
- High reference force magnitudes cluster at early MD steps, late MD steps, or
  failed relaxation regions.
- A suffix or filename index is not the same as the true trajectory step.
- A small number of original structures contribute many outlier frames.

## Actions To Take

If the hypothesis is supported:

- Stratify downstream evaluation by provenance and problem category.
- Avoid drawing dataset-quality conclusions from a small number of unusual
  trajectory frames.
- Consider excluding specific high-risk provenance groups from standard splits
  while keeping them for stress tests.

If the hypothesis is not supported:

- Treat problematic records as broadly distributed and handle them through global
  filters or robust training.
