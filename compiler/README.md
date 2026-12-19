# Pathos

Public knowledge Kristal for human diseases, disorders, phenotypes and related evidence, intended as a read-only reference for Klinik.

**Status:** private Wikidata-alignment compilation stage, Arketype v11-ready workspace, Kit 4.0.0-draft.4. Strict v11 is not enabled and no canonical semantic identities or artifacts are registered. This supersedes Pathos-v11-Authoring under the same intended state identity.

Start with [private source intake](docs/10_PRIVATE_INTAKE.md), [ecosystem authoring](docs/09_ECOSYSTEM_AUTHORING.md) and [native model](docs/02_NATIVE_MODEL.md). The private SQLite intake is external, derived and not for redistribution as public canon.

```bash
python tools/kristal.py check .
python -m unittest discover -s tests
```

No Git operation, remote write, publication, activation or clinical use. Structural and source integrity checks do not establish semantic truth.

See [deterministic compiler](docs/11_COMPILER.md) and `validation/compiler-report.json`. English-first; Wikidata alignment is the ecosystem identity target, no independent medical numbering.
