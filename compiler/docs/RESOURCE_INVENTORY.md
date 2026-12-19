# Pathos — source inventory

Audit date: 2026-12-02. Input: `SmartDump_20261201_205134.zip` (MediKristal-Donnees and MediKristal-2.4). Kristal design references: `SmartDump_20261201_211456.zip` (Arketype, Kristal-Framework and Kristal-Manager).

## Observed local index

SQLite `5cb776776b58b7ca56019862e4bbf10ffc9291acae1185c7b71c76904456e247.sqlite3`: 2,397,794,304 bytes; 6,971,724 rows. All 11 source receipts are present in the index. These counts are not disease counts.

| Source | File | Version in receipt | Index rows | Raw-file status in snapshot |
| --- | --- | --- | ---: | --- |
| dpd | `allfiles.zip` | courante | 82,308 | raw_absent_from_snapshot |
| dpd | `allfiles_ap.zip` | courante | 15,211 | raw_absent_from_snapshot |
| dpd | `allfiles_ia.zip` | courante | 239,988 | raw_absent_from_snapshot |
| dpd | `allfiles_dr.zip` | courante | 17,131 | raw_absent_from_snapshot |
| hpo | `hp.obo` | v2026-09-01 | 20,482 | present_hash_verified |
| hpo | `phenotype.hpoa` | v2026-09-01 | 286,651 | present_hash_verified |
| cim-11 | `SimpleTabulation-ICD-11-MMS-fr.zip` | 2026-01 | 37,130 | raw_absent_from_snapshot |
| cim-11 | `SimpleTabulation-ICD-11-MMS-en.zip` | 2026-01 | 37,118 | raw_absent_from_snapshot |
| orphadata | `fr_product4.xml` | courante | 4,357 | present_hash_verified |
| orphadata | `en_product4.xml` | courante | 4,357 | present_hash_verified |
| rxnorm | `RxNorm_full_prescribe_11022026.zip` | 2026-11-02 | 6,226,991 | raw_absent_from_snapshot |

## Source scope and gaps

The downloader uses a sibling `MediKristal-Donnees` directory, content-addressed files and provenance receipts. The importer preserves original fields in `record.data` and exposes a local SQLite/FTS lookup. `backend/medikristal/episode_catalog.py` has an explicit read-only index lookup; it is not a qualified diagnostic knowledge adapter.

Controlled-access sources named in the documentation but not observed in this index: LOINC 2.83, CCDD, pCLOCD, SNOMED CT CA and full RxNorm. DPD and RxNorm are medication terminology resources, not the core disease taxonomy.

## Measured classification details

| MMS audit | French | English |
| --- | ---: | ---: |
| Rows | 37,130 | 37,118 |
| Distinct nonempty linearization URIs | 37,081 | 37,067 |
| Rows without linearization URI | 14 | 17 |
| Extra repeated URI rows | 35 | 34 |
| Distinct nonempty Foundation URIs | 31,705 | 31,703 |
| Residual rows | 5,374 | 5,374 |
| Parent: unique candidate | 36,729 | 36,874 |
| Parent: ambiguous candidate | 231 | 101 |
| Parent: root or no parent | 170 | 143 |

Both languages contain 28 chapter/section rows, 1,360 blocks and 35,664 category rows, plus other rows. 37,065 distinct nonempty linearization URIs occur in both; 16 occur only in the French extraction and 2 only in English. A candidate parent is resolved by exact Foundation or linearization URI; ambiguity must be reviewed before building the tree. No complete Foundation graph is in the index.

## HPO and Orphadata

HPO has 20,482 term records (including 588 obsolete terms), 286,651 annotation records, 12,880 distinct external condition identifiers across OMIM, ORPHA and DECIPHER, 733 NOT rows and 223,255 populated frequency fields. Not all annotations are phenotype observations; the machine-readable audit preserves aspect counts.

Orphadata includes 4,357 distinct ORPHAcodes in each language, exactly matching sets, with 116,664 association records per language. The same source associations translated into two languages are not independent observations. These files are phenotype associations, not the complete rare disease nomenclature or hierarchy.

## Online references and missing acquisitions

- WHO official classification: https://www.who.int/standards/classifications/classification-of-diseases/ — Foundation and MMS distinction; official API: https://icd.who.int/docs/icd-api/APIDoc-Version2/ ; license: https://icd.who.int/docs/icd-api/license/ .
- Orphadata: https://sciences.orphadata.com/orphanet-scientific-knowledge-files/ — acquire nomenclature, classifications, ICD-11 crosswalks and epidemiology: https://sciences.orphadata.com/epidemiology/ .
- MONDO: https://mondo.monarchinitiative.org/pages/download/ — candidate harmonization and mapping source; verify version, coverage and mapping relation.
- HPO: https://obophenotype.github.io/human-phenotype-ontology/annotations/phenotype_hpoa/ ; license: https://human-phenotype-ontology.github.io/license.html .
- UNESCO disease thesaurus: https://vocabularies.unesco.org/unesco/en/page/concept8188 — not a substitute for the WHO clinical classification.

## Documentary basis

MediKristal-2.4: `docs/TELECHARGER_SOURCES_MEDICALES.md`, `docs/IMPORTER_REFERENTIELS_PUBLICS.md`, `docs/ETAT_2026-11-27.md`, `docs/05-sources.md`, `docs/06-knowledge.md`, `docs/27-connectors.md`, `scripts/import_medical_sources.py`, `backend/medikristal/episode_catalog.py`. The measured SQLite totals agree with the documented November 27 import. Framework: `spec/v9/Logical-Artifacts.md`, `schemas/v11/README.md`, `profiles/github/examples/github-collection-index.example.json`. Arketype: `arketype/archetypes/referentiel-semantique.json`, `taxonomie-classification.json`. Manager: `kristal_manager/public_local_sync.py`.

The raw data remain local. Exact hashes and receipt URLs are in `sources/resource-inventory.json`. The audit does not establish medical validity, publisher authorization or complete disease coverage.
