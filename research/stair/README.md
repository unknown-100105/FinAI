# STAIR-style table-of-contents schema (research scaffold)

This package is a **small, dependency-free schema utility** for tree-structured
document headings and flattening their leaf sections with hierarchical paths.

## Scope

- Immutable `TocNode` and `LeafSection` records
- Structural validation (node types, non-empty IDs/titles, unique IDs, tuple
  children, string excerpts, cycle detection)
- Flattening to leaf sections while retaining the ancestor-title path

## Explicit limitation

This is **not a paper-faithful STAIR retrieval implementation**. It does not
implement document segmentation policy, indexing, query-to-ToC matching,
multi-stage retrieval, context assembly, ranking, or citation evaluation. The
actual STAIR paper and its details must be identified and reviewed before that
method is implemented or claimed.

## Test

Run the dependency-free schema checks:

```bash
python -m unittest discover -s research/stair/tests -v
```

The schema is isolated from production FinAI routing and retrieval. It is not
integrated into the user-facing pipeline.
