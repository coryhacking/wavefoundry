# Keep SQL recovery working on freshly provisioned installations

Spec ID: `25doh-bug qualify-sql-grammar-for-graph-recovery`
Spec Status: `planned`
Owner: Engineering
Status: planned
Last verified: 2026-12-06
Wave: 25dol runtime-and-install-compatibility

## Rationale

A downstream review of v1.59.0 reported missing SQL procedure and partial-body extraction. Both dependency declarations allow the incompatible grammar. On this checkout a package-only comparison reproduced the regression on macOS arm64 with Python 3.14.8 and tree-sitter 0.25.2.

## Product Intent

People indexing SQL should get the tested recovery behavior after either a fresh install or an upgrade. AC-1 and AC-2 demonstrate the dependency selection and the graph behavior together, supporting Horizon 1 of the project vision.

## Requirements

1. Constrain tree-sitter-sql to <0.3.12 in the project manifest and setup import registry. Keep the module name tree_sitter_sql.
2. The normal setup check must recognize incompatible installed versions and resolve a supported grammar through the existing installer.

## Scope

Dependency declarations, their existing parity and setup tests, SQL recovery verification and changelog. Adapting the extractor to newer trees is a separate follow-up if a later grammar demonstrates parity.

## Acceptance Criteria

- [ ] AC-1: In isolated tool environments a fresh install resolves a compatible release, and normal setup replaces an installed 0.3.13. A second setup check accepts the installed version. The manifest parity test passes.
- [ ] AC-2: Run the complete graph indexer test file on the resolved grammar. Confirm the partial-body loop recovers DML and the procedure carries its extraction and reattached body. Preserve the observed failing comparison on 0.3.12 or 0.3.13.

## Tasks

- [ ] Update pyproject.toml, setup_requirements.py, the import-key assertions and the changelog.
- [ ] Exercise clean and pre-existing environments, run manifest parity and graph recovery tests, and record versions and counts.

## Agent Execution Graph

Implementation updates both declarations together. QA verifies provisioning independently of graph extraction and then runs the graph suite on the resulting environment.

## Serialization Points

- `.wavefoundry/framework/scripts/setup_requirements.py`
- `.wavefoundry/framework/scripts/tests/test_setup_index.py`
- `.wavefoundry/framework/scripts/tests/test_graph_indexer.py`

## Affected Architecture Docs

Review the dependency and graph-indexing references for versioned claims. The graph schema stays the same.

## AC Priority

| AC | Priority | Rationale |
| --- | --- | --- |
| AC-1 | required | Both provisioning paths can select the bad grammar. |
| AC-2 | required | Package version alone cannot establish SQL recovery. |

## Progress Log

| Date | Update | Evidence |
| --- | --- | --- |
| 2026-12-06 | Incoming report against v1.59.0 (1150935f) checked on 4f565966. | The test_graph_indexer.py unittest selection -k test_sql passed 50/50 on 0.3.11. Changing only the grammar to 0.3.12 or 0.3.13 produced seven failures and one error on each. With the proposed constraint _missing_in_venv accepted 0.3.11 and flagged 0.3.13. Installation repair and the complete graph suite remain delivery checks. |

## Decision Log

| Date | Decision | Reason | Alternatives |
| --- | --- | --- | --- |
| 2026-12-06 | Use the reported upper bound. | Planner selection follows the first locally observed failing version. | Leaving the dependency unconstrained reproduced data loss in extraction. Supporting newer parse trees requires a separate compatibility change. |

## Risks

The upper bound also allows older releases. Local comparison qualified 0.3.11 only. Revisit the bound when a later grammar passes the recovery fixtures and complete graph suite.

## Session Handoff

Admitted to this wave. See the [session handoff](../../agents/session-handoff.md) for current wave work.
