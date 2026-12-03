# P04 — Evidence audit, 4 December 2026

## What, why, who, where, when and how

- **What:** Payment ledger rollback, replay, recovery and synthetic financial checks.
- **Why:** let technical reviewers verify the data-engineering behavior rather than relying on a skill list.
- **Who:** evidence collected and documented with AI assistance at the repository owner's request. No independent candidate assessment is asserted.
- **Where:** existing GitHub-hosted CI; screenshots captured from a clean browser session on the owner's Windows workstation.
- **When:** source run and timestamps are linked below; evidence collection UTC: 2026-12-03T17:28:37+00:00.
- **How:** opened the original public Actions run page, captured its actual UI, verified run ID and source commit in the page, and selected relevant actual job-log excerpts. No fresh runtime or cloud deployment was triggered by the collection itself.

## Result

14 synthetic tests passed. The separate ledger logs include an injected-after-write failure and a subsequent successful run linked to that failure by recovery_of. The earlier original full-refresh pipeline remains distinct.

- [Original workflow run 46867041290](https://github.com/bodinkc30-Pete/marketing-campaign-data-platform/actions/runs/46867041290)
- [Original job 143411028757](https://github.com/bodinkc30-Pete/marketing-campaign-data-platform/actions/runs/46867041290/job/143411028757)
- Tested source commit: 7eec21fc9c4ee9a540ff86d68d47cd0b1b72b2a8.
- Repository HEAD at evidence collection: 7eec21fc9c4ee9a540ff86d68d47cd0b1b72b2a8. A subsequent evidence-only commit is not the source commit of the pictured run.

## Direct screenshot — actual GitHub Actions UI

![Direct GitHub Actions run screenshot](ci-direct.png)

The capture shows the actual public workflow overview, not a reconstructed UI. Workflow success is not proof that every possible production failure was tested.

## Selected execution output — browser log viewer

![Browser capture of selected actual execution output](execution-log-view.png)

[Selected timestamped execution log](selected-execution-log.txt). Only relevant public-safe log excerpts were retained; the complete log remains on the original CI job. P02's long E2E JSON is parsed to selected fields for readability. This is not a direct application or terminal screenshot.

## Scope and remaining evidence gaps

Hosted synthetic regression and separate payment ledger exercise; no real payment or settlement certification.

**Next evidence:** Direct SQL/ledger UI evidence; original full-refresh pipeline and separate incremental ledger must not be conflated; external alert delivery unverified.

Existing architecture diagrams and historical evidence remain unchanged. This audit does not certify production readiness or the candidate's independent competence. No private business data, raw customer files, credentials or new cloud resources were used.

## Integrity

| File | SHA-256 |
|---|---|
| ci-direct.png | b9e3c0784c7ee378cc5302019b8ecfaa7ef768be580ea8e9154fff85a56fbfbd |
| execution-log-view.png | 00be3638a1a9ef7948a71866262e5cb15c2457d0c12010385639fe2bc9c7a868 |
| selected-execution-log.txt | c69b2ccacdb3ce572ce70a4e4067633cee349e27108e1ecef53691acdade648a |
