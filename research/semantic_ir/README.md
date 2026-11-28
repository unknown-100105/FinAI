# Financial Semantic IR (FSFR) Prototype

A small, dependency-free, structural representation for financial semantic frames. This prototype is deliberately **not** an NLP parser and does not claim to understand natural-language queries. It establishes a typed schema and reference validator so language frontends can be evaluated independently.

## Roles
The initial role vocabulary is task-oriented and includes agent, experiencer, object, instrument, recipient, source, destination, location, time, condition, purpose, beneficiary, amount, currency, rate, duration, account, asset and liability. This vocabulary is provisional; the role ontology needs a literature-grounded design and benchmark.

## Usage
```python
from research.semantic_ir.parse_structured import frame_from_mapping
frame = frame_from_mapping({"entities": [], "events": []})
```

Run keyless tests:
`python -m unittest discover -s research/semantic_ir/tests -v`

## Limitations
- No natural-language parsing or translation.
- No role inference, ambiguity resolution, entity linking, or multilingual equivalence yet.
- No financial decision or execution behavior.
- Structural validation is not semantic validation.
- No benchmark result is claimed until tests are executed in CI/local runtime.

## Next
Add a versioned JSON schema, multilingual annotated benchmark, parser adapters, baseline comparison, and an architecture decision record after paper review.
