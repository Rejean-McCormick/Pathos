# Pathos deterministic compiler — English-first, Wikidata-aligned

## Scope and pipeline

The owner has selected Wikidata as the ecosystem identity standard and English as the initial working language. The current diK ADR of 2026-11-28 reserves numerical KQ/KP alignment as a target decision, pending normative Framework/Kit adoption. Existing namespaces and crosswalks cannot be silently migrated. No new medical identity namespace is proposed here. Full `(namespace_id, semantic_id)` keys remain mandatory.

1. `pathos_intake.py`: hash-check the exact source files, import into the private SQLite source index. Retain source occurrence locators, original payloads and provenance. Separate bilingual occurrences and classification concepts from diseases; preserve all parent candidates.
2. `pathos_compile.py`: stream the private index into an alignment candidate database. Normalize only known identifier syntaxes. Create distinct lookup keys for Wikidata external-ID properties P5270 (MONDO), P1550 (Orphanet), P3841 (HPO), P7807 (ICD-11 Foundation), P7329 (ICD-11 MMS), P492 (OMIM), P699 (DOID). A key may be an entity, category, phenotype, external reference or relation endpoint; it is not necessarily a distinct disease or an active concept. Keep original source locators; do not infer equivalence from labels, xrefs, source category membership or ICD coding. Preserve explicitly typed exact/broad/narrow mappings as candidates, not admission. The full intake remains the authoritative derived evidence store; unsupported mappings and typed clinical contexts remain there. ICD MMS parent candidates remain separate in the intake, not auto-converted to subclass statements.
3. Optionally scan the **existing** local Wikidata JSON dump once for relevant property claims. No download and no network. A cheap literal-property prefilter reduces JSON decoding; a separate compressed-byte SHA-256 pass records the dump. Keep claim identifiers, rank, item revision and English labels. A deprecated claim does not count toward a match. Multiple QIDs remain ambiguous. Absence of a matching claim is not proof that the concept does not exist. The scanner expects the official line-oriented JSON array dump or its bzip2 serialization; it does not accept diK lexical SQLite as a claim index. If EncyKlopedia already has a suitable exact-ID claim index, prefer an adapter to that verified index over rescanning the large dump. That adapter is not implemented here because its actual data schema and availability have not been verified.
4. `pathos_native_draft.py`: export reviewed positive subclass (`P279`) candidates to native v11 registry, graph, crosswalk and English catalog JSON in an explicitly new directory, plus private review provenance. Requires the actual candidate DB hash, completed claim scan and exact dump digest, owner-ratified existing namespace, explicit per-key reviews, shared-QID merge decision, source and assertion allocations, and per-edge approvals. The source review ledger is supplied by the owner, not manufactured by the compiler. No negative phenotype, symptom likelihood, prevalence inference, medication logic, formal exclusion or other unsupported relation is emitted. The currently pinned schemas and independent Framework reference validator are applied. The empty English catalog declares the initial language; lexical resolution is a later diK phase, not falsely marked complete. Native authoring Kit registration, qualification, rights gates and publication remain separate explicit operations. This exporter supports the first hierarchy slice only; additional relation semantics and qualified value representations must be added explicitly.

## Local execution (PowerShell 7)

Extract the package to a working directory outside Git. From the `pathos` directory:

```powershell
$Sources = 'C:\mycode\Klinik\Sources'
$Legacy = 'C:\mycode\Kristal\MediKristal\MediKristal-Donnees\index-public\5cb776776b58b7ca56019862e4bbf10ffc9291acae1185c7b71c76904456e247.sqlite3'
$Intake = Join-Path $Sources 'pathos-private-intake.sqlite3'
if (-not (Test-Path -LiteralPath $Intake)) {
    py -3 tools/pathos_intake.py --sources $Sources --medical-index $Legacy --output $Intake
    if ($LASTEXITCODE -ne 0) { throw 'Intake failed' }
}
$Output = Join-Path $Sources ('compile-' + (Get-Date -Format 'yyyyMMdd-HHmmss-fff'))
py -3 tools/pathos_compile.py --intake $Intake --output $Output
if ($LASTEXITCODE -ne 0) { throw 'Compile failed' }
```

For identity extraction add `--wikidata-dump $Dump` to the compiler command, using a new output folder. The diK inventory records `D:\EncyKlopedia\10_sources\wikidata\dumps\current\wikidata-20260922-all.json.bz2` (103 GB compressed) but its existence on the current machine must be confirmed. Do not redownload or recompile diK. Use the existing claim index if available instead. A full dump scan can be resource-intensive; it has not been timed or run here. The private candidate index is reconstructible and must not be published. Python 3.10+ standard library for intake/compiler; jsonschema and pinned Framework checkout for native export.

## Actual measured result

See `validation/compiler-report.json`. The complete source intake was rebuilt from the supplied ZIP and legacy SQLite index in this session. The alignment stage compiled 155,864 distinct lookup keys and 735,443 relation candidates in 30.17 seconds, excluding the earlier intake and final TSV export. The source data includes 104,912 Orphanet mapping occurrences; supported normalized source/mapping candidates are stored separately (85,699 total including MONDO mapping/xref occurrences). Full original evidence is still in the intake. 77,803 positive hierarchy edge candidates are syntactically eligible for P279 after identity/semantic review; 733 negative HPO annotations cannot be formal exclusions. 656,907 other relation candidates require separate semantic rules (not one manual review per row). 332 ambiguous ICD parent rows remain quarantined. No Wikidata coverage is yet measured. No KQ/KP/KA/KS canon registered. Medication sources and full WHO Foundation are outside this disease-focused conversion.

Nine tests passed (four original, five new). The native export was validated with the pinned Framework reference validator on a fictional reviewed fixture, not clinical data. The real candidate database passed SQLite integrity and foreign-key checks. The full native medical export is blocked by missing Wikidata claims and approval/allocation decisions. English source label examples are not preferred dictionary terms or translations. Use `diK` after identity and graph construction to obtain multilingual lexical coverage. All outputs are private; no Git operation or publication.
