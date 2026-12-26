# Financial Semantic IR (FSFR) Prototype

A small, dependency-free, structural representation for financial semantic frames. This prototype is deliberately **not** an NLP parser and does not claim to understand natural-language queries. It establishes a typed schema and reference validator so language frontends can be evaluated independently.

## Roles
The initial role vocabulary is task-oriented and includes agent, experiencer, object, instrument, recipient, source, destination, location, time, condition, purpose, beneficiary, amount, currency, rate, duration, account, asset and liability. This vocabulary is provisional; the role ontology needs a literature-grounded design and benchmark.

## Paninian-inspired structured role adapter

`paninian_roles.py` maps explicit karaka-like labels (karta, karma, karana, sampradana, apadana, adhikarana) to Semantic IR slots. It accepts transliterated and Devanagari labels, rejects unknown labels and duplicate aliases, and preserves supplied values. It **does not parse natural language, infer roles, translate Tamil/Kannada/Telugu/Malayalam, or implement the complete Paninian grammar**. The adapter is research-only and is tested with equivalent structured role inputs.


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
