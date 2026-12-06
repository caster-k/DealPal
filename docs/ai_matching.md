# Product understanding and evaluation

This is an explainable knowledge-based system: deterministic NLP, structured
identity matching and weighted content recommendations. It is not a trained neural
model, and the project does not claim measured GPU/CPU performance or an LLM call.

## Query interpretation

Regular expressions recognize known brands, selected laptop/phone families, a
small set of model-number patterns, RTX/GTX names, Intel/Ryzen processor tokens,
RAM/storage capacity, display size/refresh, budgets and condition. One TB is treated
as 1,024 GB for configuration matching. Missing or conflicting facts remain null.
Unrecognized model terms must appear in matching titles instead of being ignored.
Ambiguities and unsupported “or better” reasoning appear as warnings.

The parser is intentionally conservative and English-oriented. More manufacturers,
Nepali-language parsing, named color/region variants and unusual model formats need
additional fixtures before expansion. It does not understand every natural sentence.

## Canonical identity and matching

Grouping requires a model number, known condition and every critical attribute for
the category. For laptops this includes processor, GPU, RAM, memory layout, storage
capacity/type and display size/resolution/refresh. All known specifications enter
the normalized identity hash. Incomplete records include the source URL in their
identity so unknown attributes cannot create cross-store exact matches.

`verified_exact` requires a complete reference and candidate with no conflict.
`likely` means every stated requirement matches a complete candidate, but some
reference details are unspecified. `possible` means a requested or identity
attribute is missing. Any known critical conflict yields `incompatible`.
The UI calls likely results “Matches stated specs” to distinguish search requirements
from complete identity verification. Grouping does not validate a retailer's honesty.

## Alternative ranking

Candidates must belong to the same category. Condition, when requested, is fixed.
Search alternatives must meet budget and minimum RAM/storage/refresh constraints,
have an in-stock NPR price, and come from another family/brand when a family is known.
“GPU or better” only accepts the exact GPU until a defensible benchmark source exists.

Weights: GPU 4, processor 3, RAM/storage 2 each, display attributes 1 each. Phones
use processor, RAM, storage, display, battery and camera. Headphones use connection,
ANC and battery duration; power banks use capacity/output/ports; accessories use
type/connection. Exact values score their full weight. Numeric differences score
`min(value, candidate) / max(value, candidate)`. Different categorical values score
only a small lexical contribution and are explicitly described as different.
Missing candidate attributes contribute zero while staying in the denominator.

The weighted average becomes a 0–100 attribute similarity score. A 30% floor avoids
extremely weak matches. Price priority, with an explicit budget, contributes 15%
of the ranking. Warranty and source availability are displayed rather than treated
as independently verified trust or quality scores. Equal megapixels, battery size
or GPU names do not establish equal real-world performance.

Search uses the cheapest complete matching record (or a possible record when no
complete one exists) to fill unspecified reference attributes for alternatives.
The API and UI identify that reference explicitly. Changing display sort does not
change the reference. A product detail page always uses that product as reference.

## Reproducible evidence

Run `python -m app.evaluate` from `backend/`. Its actual output is saved in
`docs/evaluation.json`. Ten authored cases cover one complete identity, eight
critical mismatches and one missing GPU. The recorded run classified all ten as
expected, with exact precision 1.0 on **one predicted-positive example**.
This is regression evidence, not a general accuracy claim or market benchmark.

The script also records alternative scores and factual differences for two fixture
laptops, excluding a smartphone. There is no independently labeled relevance set,
human-rated top-k relevance metric, or real-retailer validation. Add these before
claiming that the approach generalizes. Backend tests separately exercise ambiguous
queries, budgets, missing prices, different categories and incomplete source data.
