# Native model and international alignment

## Decision candidate

Use the WHO ICD-11 Foundation as the intended classification reference for multiple-parent concepts; derive the main navigable view from the unchanged ICD-11 MMS hierarchy. The local index contains MMS, not a complete Foundation graph. Use ARK-01 Semantic Reference as the main Arketype, composed with ARK-17 Taxonomy / Natural Classification for hierarchical views. These Arketypes are design candidates, not normative contracts.

The supplied Kristal Framework v11 supports a language-neutral semantic graph, stable KQ/KP identities, external crosswalks and lexical dictionaries. Adopt these existing contracts once the identity allocation and crosswalk policy of the public collection is known. Do not mint or reuse conflicting KQ/KP identifiers. The v9 logical artifact boundary is polymorphic; large physical indexes and projections remain derived.

## Candidate domain categories

| Entity / assertion | Authority or meaning |
|---|---|
| Condition, disorder, syndrome | WHO Foundation, Orphanet, reviewed disease ontology |
| Classification category, chapter, block, residual code | MMS navigation, not an independent clinical hypothesis |
| Phenotypic abnormality, sign or symptom | HPO; separately typed from disorders |
| Investigation / measurement | Future LOINC/pCLOCD link; identity does not imply diagnostic accuracy |
| Disease-phenotype assertion | HPO and Orphadata, preserving polarity, references, frequency and context |
| Source-to-source crosswalk | Versioned mapping with explicit exact/broad/narrow/related semantics and provenance |
| Formal exclusion / statistical evidence | Only independently reviewed contextual evidence; never generated from taxonomy |

Retain original source identifiers, titles, relations and version. A bilingual label is not a new condition. Never merge on label or string similarity alone. Distinguish `is-a` from `part-of`, category membership, association and exclusion. A phenotype may occur in many conditions. A coding category may encompass multiple conditions; some categories are external causes, signs, encounter reasons or extension codes.

## Ingestion sequence

1. Reuse the local SQLite index read-only. Audit receipt, row, key and parent resolution.
2. Establish separate source record identities and document mapping policy. Fetch Foundation and authoritative mapping datasets if needed. Use MONDO as a mapping/coverage candidate, not a replacement for WHO authority.
3. Validate duplicates and orphans, resolve ambiguous parents without guessing, detect cycles, distinguish residuals and non-disease categories, retain French/English alignment and gaps.
4. Register only admitted logical artifacts with native Kristal tooling; derive materializations and Konstellation views afterward.
5. Run independent framework/KristalDiag and rights gates before local public collection synchronization.

No clinical inference is a consequence of classification alone. No canonical artifact schema or identity registry has been populated in this design workspace.
