# STAIR-style table-of-contents schema (research scaffold)

This package is a **small, dependency-free schema utility** for tree-structured
document headings and flattening their leaf sections with hierarchical paths.

## Paper reference and method

STAIR: *Structure Aware Information Retriever*, Kumar et al., arXiv:2609.03874
(2026): https://arxiv.org/abs/2609.03874

The paper describes a model-based retriever that:
1. Extracts a document's Table of Contents (ToC) and its leaf sections.
2. Generates synthetic questions for document paragraphs and links them to the
   corresponding section targets.
3. Fine-tunes an LLM with the query and complete ToC as input to generate the
   correct leaf section title.
4. Constrains inference output to valid leaf targets from the supplied ToC.
5. Evaluates on SearchTome, a benchmark of 18 books across six domains.

The reported paper numbers (including Recall@1) are **not FinAI results** and
have not been reproduced in this repository.

## What this package implements

- Immutable `TocNode` and `LeafSection` records
- Structural validation (node types, non-empty IDs/titles, unique IDs, tuple
  children, string excerpts, cycle detection)
- Flattening to leaf sections while retaining the ancestor-title path

## Explicit limitations / next steps

This is **not a paper-faithful STAIR retrieval implementation**. It does not
implement document ingestion/ToC extraction, synthetic-query generation,
fine-tuning, tokenizer-aware constrained decoding, query-to-ToC prediction,
section-content assembly, or retrieval benchmarks. A complete reproduction would
require a documented dataset, training/evaluation splits, a suitable model,
resource measurements and a comparison with BM25/DSI/dense retrieval. Until those
are available, STAIR remains isolated research and is not integrated into
production FinAI routing.

## Test

Run the dependency-free schema checks:

```bash
python -m unittest discover -s research/stair/tests -v
```

The schema is isolated from production FinAI routing and retrieval.
