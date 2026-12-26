# Interpretable Financial Concept Bottleneck Candidate

This package implements a **lexicon/rule-based multilingual concept bottleneck**
research baseline for finance. It is distinct from Next-Concept Modeling (NCM).
It does not load a neural model, call an LLM, or change FinAI's production router.

## Use

From the repository root:

```bash
python -m research.concepts.benchmark
python -m unittest discover -s research/concepts/tests -v
```

Use it in code:

```python
from research.concepts import analyze

result = analyze(
    "I have debt, high interest costs, and a long investment horizon",
    mode="multilingual",
)
```

Supported concepts include budgeting, cash flow, emergency fund, debt, credit
health, interest costs, investing, diversification, risk tolerance, investment
horizon, liquidity, inflation, fees, tax, insurance, fraud prevention, retirement,
market volatility, savings, and payment security.

Alias coverage currently includes English, selected Tamil phrases, and selected
Hindi phrases. Matching is phrase/word-boundary based; this is not a language
detector or a general semantic parser. English-only mode is an ablation baseline.

## Compositional signals

The extractor can emit transparent co-occurrence signals such as debt + interest
cost review, investing + risk + horizon alignment, emergency reserves + liquidity,
and fraud + payment-safety awareness. These signals are educational and not
personalized financial advice or action instructions.

## Confidence semantics

The `confidence_score` is a heuristic based on alias matches and phrase length.
It is **not a probability**, has not been calibrated, and should not be compared
across languages as if calibration were established.

## Benchmark

The benchmark contains 40 hand-authored prompts (20 English, 10 Tamil, 10 Hindi).
It compares English-only matching with multilingual aliases using top-1 accuracy,
micro precision/recall/F1, and per-language breakdown. It also records runtime
observations.

This is a fixture-coverage ablation, not a representative user corpus, independent
annotation, or generalized multilingual accuracy result. The benchmark threshold
guards the expected fixture coverage only.

## Safety and integration decision

- Research-only namespace: `research/concepts`.
- No production chat/routing integration.
- No external downloads, model weights, API keys, or network required.
- Negation, implied meaning, sarcasm, polysemy, transliteration variants, and
  unlisted regional-language expressions are not reliably handled.
- Before integration, build speaker-reviewed held-out datasets, measure precision
  and recall by language and financial task, test adversarial/negated queries,
  compare against router and retrieval baselines, calibrate scores, and review
  policy/safety implications.

**Decision:** retain as an isolated, transparent baseline for comparison with
concept-bottleneck models and the separate Next-Concept Modeling architecture.

## Fixture results (local mirrored execution)

The 40-prompt benchmark was executed in a local mirror of the source fetched from this branch. The candidate top-1 results were 40/40 (100.0%) across the included aliases; the English-only baseline was 21/40 (52.5%) overall, with 20/20 English, 1/9 Tamil (code-mixed OTP query), and 0/11 Hindi. The mirrored test suite initially reported 17 passing tests; after adding four negation/polarity regressions, the updated mirrored suite reports **21 passing tests**. These are fixture-coverage numbers only, not real-world language accuracy; runner latency was not recorded as a portable metric. The dedicated GitHub workflow also completed successfully on an earlier workflow-enabled commit, but final-head CI after the benchmark-guard addition is not confirmed in this checkpoint.

## Polarity handling

The extractor now marks matched terms as affirmed or negated using a conservative local-scope heuristic for English, Tamil, and Hindi. A concept is `mixed` when both affirmed and negated occurrences appear. Negated-only concepts are excluded from co-occurrence rule inference, preventing a simple denial from triggering a positive rule. This is a small-window heuristic, not full grammatical negation scope; ambiguous constructions can still be misclassified and require human-reviewed evaluation.

Local negation extension validation: **21/21 tests passed** on the mirrored source copy. The updated 40-query fixture benchmark remained at multilingual top-1 **100% (40/40)** and English-only **52.5% (21/40)**. These fixture results do not evaluate negation accuracy—the four negation tests are targeted checks only.

## Alias overlap hardening (Dec 1, 2026)

The concept extractor now deduplicates overlapping matched spans within each
concept and keeps the longest alias at an overlap. For example, `monthly budget`
counts as one evidence mention rather than both `monthly budget` and `budget`.
Distinct repeated mentions at separate positions remain separate evidence. This
reduces a known score-inflation defect in the previous alias-count heuristic.
Two regression tests cover overlapping and repeated non-overlapping aliases. The
heuristic score remains uncalibrated and is not a confidence probability. CI is
required to confirm this change; local execution was unavailable in this run.
