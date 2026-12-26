# Five-language deterministic chat baseline

FinAI's offline chat supports a **bounded deterministic finance workflow** in English,
Tamil, Telugu, Kannada and Malayalam.

## Supported behavior in this release slice

- Explicit response-language selection or script-based Auto-detect.
- EMI, SIP and compound-interest calculations when the intent, amount, rate and duration
  are recognized.
- Localized missing-parameter and invalid-input prompts for those calculation tasks.
- Curated localized offline explanations for diversification, inflation, mutual funds,
  budgeting and portfolios.
- Unicode decimal-digit normalization and a limited set of language-specific amount units.

All numeric calculation results come from the existing deterministic `FinanceEngine`.
The language layer extracts inputs and formats explanations; it does not generate or
change the financial calculation.

## API example

```json
{
  "text": "₹10 லட்சம் கடன் EMI 8.5% வட்டி 20 ஆண்டுகள்",
  "language": "Auto-detect",
  "persona": "neutral"
}
```

Send this to `POST /api/v1/chat`. The response includes `response_language`
(`en`, `ta`, `te`, `kn`, or `ml`) and the normal deterministic calculation result.

## What this does not claim

This is **not** general-purpose translation, unrestricted five-language conversation,
or a trained multilingual language model. Its intent vocabulary, localized prompts,
topic explanations, units and romanized variants are finite and explicit. Code-mixed
sentences, spelling variants, dialects, complex grammar, ambiguous number phrases and
unlisted finance topics can still be missed. When the deterministic layer cannot safely
recognize a task, it falls back rather than guessing the numbers.

The optional local-model/RAG path remains separate. Its output quality must be benchmarked
per language before any broad multilingual quality claim. The existing benchmark manifest
is a test fixture set, not proof of model accuracy.

## Validation gates

- Unit tests for language detection and Unicode digit normalization.
- EMI and SIP result parity against the existing FinanceEngine in all five languages.
- SIP number-order regression (e.g. "SIP for 10 years at 12% with 5000").
- Chat API tests for Auto-detect and language metadata.
- Held-out, human-reviewed examples per language, intent and code-mixed form before
  expanding the supported vocabulary.
