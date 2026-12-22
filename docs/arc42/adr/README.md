# Architecture Decision Records

Decisions about Haflinger. The architecture they shape is in the [arc42 overview](../README.md).

| ADR | Title | Status | Last changed |
| :- | :- | :- | :- |
| [ADR-001](ADR-001-library-and-app.md) | Library and app | Accepted | 2026-12-22 |
| [ADR-002](ADR-002-toolchain.md) | Toolchain | Accepted | 2026-12-22 |
| [ADR-003](ADR-003-integrate-dont-implement.md) | Integrate, don't implement | Accepted | 2026-12-22 |
| [ADR-004](ADR-004-specs-by-direction.md) | Specs by direction | Accepted | 2026-12-22 |
| [ADR-005](ADR-005-own-mapping-kosit-as-check.md) | Own mapping, KoSIT as check | Accepted | 2026-12-22 |
| [ADR-006](ADR-006-validation-with-official-rules.md) | Validation with official rules | Accepted | 2026-12-22 |
| [ADR-007](ADR-007-model-scope-and-editions.md) | Model scope and editions | Accepted | 2026-12-22 |
| [ADR-008](ADR-008-vendoring-official-files.md) | Vendoring official files | Accepted | 2026-12-22 |
| [ADR-009](ADR-009-licences-and-name.md) | Licences and name | Accepted | 2026-12-22 |
| [ADR-010](ADR-010-saxon-in-a-worker-process.md) | Saxon in a worker process | Accepted | 2026-12-22 |
| [ADR-011](ADR-011-attached-documents.md) | Attached documents | Accepted | 2026-12-22 |
| [ADR-012](ADR-012-public-api.md) | Public API | Accepted | 2026-12-22 |
| [ADR-013](ADR-013-releases.md) | Releases | Accepted | 2026-12-22 |
| [ADR-014](ADR-014-german-vat-checks.md) | German VAT checks | Accepted | 2026-12-22 |

New ADRs take the highest number + 1 and start as Proposed. An ADR is Accepted when the maintainer accepts it; ADR-001 to ADR-013 were accepted on 2026-11-11, ADR-014 on 2026-11-26. Until Haflinger 1.0.0, Proposed and Accepted ADRs alike are edited in place. From the merge of the 1.0.0 release pull request on ([ADR-013](ADR-013-releases.md)), an Accepted ADR is no longer rewritten, a typo or a link aside: a change is a new ADR that supersedes it. An ADR's `Date` is the date of its last change; an edit updates it in the ADR and in its row above, which a test checks. Agent-drafted ADRs say so under Author.
