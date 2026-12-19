# Private medical source intake — draft.4 authoring handoff

This stage is a reproducible **noncanonical**, private source inventory and relation index. It is not a second Kristal semantic engine, a registered graph, a dictionary producer or a clinical application. Keep the SQLite database outside the public collection and workspace. Only the native Authoring Kit may register canonical artifacts. No KQ, KP, KA or KS identities are allocated in this stage. The v11 external-crosswalk contract is Wikidata-only; ORPHA, MONDO, HPO and ICD mappings are therefore kept as source candidates rather than inserted into that contract.

## Rebuild locally

Python 3.10+ (standard library). The input can be the original `Sources.zip` (with its `Sources/` prefix) or the `C:\mycode\Klinik\Sources` directory. Supply the existing MediKristal public terminology SQLite index, not a patient database. The script verifies the 45 downloaded files against the exact acquisition audit; it reads the legacy index read-only and retains the source-file receipts and full index SHA-256. It does not reconstitute missing original MMS files from receipts. The 51 source entries include two verified but nonimported downloads: MONDO OBO (alternate serialization) and WHO MSI (installer, not a Foundation export). Medication files are outside this disease-focused intake.

```powershell
$Sources = 'C:\mycode\Klinik\Sources'
$Legacy = 'C:\mycode\Kristal\MediKristal\MediKristal-Donnees\index-public\5cb776776b58b7ca56019862e4bbf10ffc9291acae1185c7b71c76904456e247.sqlite3'
$Output = Join-Path $Sources 'pathos-private-intake.sqlite3'
py -3 tools/pathos_intake.py --sources $Sources --medical-index $Legacy --output $Output
py -3 tools/review_pathos_intake.py $Output
```

The legacy path is the documented path in the supplied capture; adjust if relocated. No network, installer execution or Git operation. The output is not overwritten if it exists. The `.part` database is temporary and rebuildable; do not resume an interrupted run by treating it as complete. Allow several GB of available storage. All outputs are local and private. The original raw files remain authoritative; XML snippets in the derived index are parsed/reserialized, not byte-for-byte raw file extracts.

## Model

- `intake_source`: exact source paths, file hashes and provenance. Legacy raw source receipts are distinguished from directly hash-verified downloads.
- `source_record`: source-local occurrence locator, external ID, source label and payload. Locale is the file context, not a verified translation. MONDO JSON nodes and axioms, Orphanet disorder rows (including epidemiology and natural history XML), HPO terms/annotations and MMS rows are retained. Repeated FR/EN records are separate occurrences, not additional diseases. Source `locator` is only stable for exact source bytes.
- `relation`: source-specific relationship occurrences; MONDO predicates, HPO `is_a`, HPO positive/negative annotation, Orphanet classification parent/root, mapping, linearisation and gene/phenotype association. The classification relation is not silently relabeled `is_a`; negative phenotype evidence is not a formal exclusion. The parent record and ordinal retain source evidence. Orphanet linearisation uses RootDisorder → TargetDisorder, resolving cycle-marked internal references only when their source-local code is unique.
- `unresolved_relation`: incomplete endpoints preserved separately; never manufactured.
- `icd_row`, `icd_parent_candidate`, `icd_parent_status`: source-specific MMS rows, original parent references, possible target rows and resolution counts. Unique candidate is not independent clinical validation. No guessing ambiguous parents. The MMS is not the full Foundation.

The raw mapping strings are source-native; read-only review can match MONDO references to exact MONDO URI syntax but cannot accept semantic equivalence. Cross-source identity admission, active disease versus grouping categories, ontology provenance, and semantic property definitions require authorized namespace allocation and review. Source-level counts are not a count of unique human diseases; no automatic inference, diagnostic rules, priors or calibrated likelihood ratios are generated.

## Authoring transition

The supplied Kit 4.0.0-draft.4 matches all 13 pinned Framework files; the actual Framework/Integration Pack qualified the Kit's official example. This says nothing about the medical graph. The embedded `kristal.py`, `kristal_v11_core.py`, qualifier and pin are copied from the supplied Kit, without modification. The workspace remains neutral, strict v11 disabled, canonical index empty. Use the full owner checkout for other Kit commands and the required independent tools. After authorized identity allocation and editorial decisions, create the four native v11 roles, register using the Kit, explicitly enable and qualify, then build. Never publish this private intake database. Review source rights and the exact public collection gates separately.
