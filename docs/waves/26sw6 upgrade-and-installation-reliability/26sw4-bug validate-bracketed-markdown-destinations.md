# Validate angle-bracket Markdown link destinations

Spec ID: `26sw4-bug validate-bracketed-markdown-destinations`
Spec Status: `implemented`
Owner: Engineering
Status: implemented
Last verified: 2026-12-23
Wave: 26sw6 upgrade-and-installation-reliability

## Rationale

The link validator reported an existing document as missing when a contributor used a bracketed path with spaces. The path retained the opening delimiter after fragment splitting. ADR and contract names with spaces make this easy to hit.

## Product Intent

Contributors can link to an existing ADR or contract using either a bracketed destination or percent escapes. AC-1 and AC-2 show that missing destinations remain visible.

## Requirements

1. Recognize well-formed angle-delimited destinations in the inline Markdown links that docs lint already inspects. Parse the pair before scheme, anchor, fragment, decoding and path checks. Preserve literal spaces, balanced parentheses inside the delimiters and optional link titles. Keep the existing percent-encoded spelling supported.
2. Keep lexical containment, directory, scheme, anchor, image, code and deduplication rules. Avoid arbitrary delimiter stripping, overmatching neighboring links or treating malformed pairs as a valid destination. Preserve existing ordinary link handling.

## Scope

**Problem statement:** The link validator reported an existing document as missing when a contributor used a bracketed path with spaces.

**In scope:**

- Engineering owns wave_lint_lib/link_validators.py. QA owns link validation cases. Docs owns the destination examples in seed 040 in coordination with `26sw3-bug keep-install-guidance-reconciliation-clean`.

**Out of scope:**

- A new Markdown dependency, full CommonMark parser, external link fetching, filename changes or enforcement of anchor existence.

## Acceptance Criteria

- [x] AC-1: Check equivalent bracketed and percent-encoded links to real temporary ADR and contract files through check_markdown_links and docs lint. Include spaces, fragments, parentheses and a title. Both forms resolve with no broken-link report.
- [x] AC-2: Missing targets still report the right file. Adjacent, malformed and escaped inputs do not hide a subsequent broken link. Check the existing scheme, image, code, containment, deduplication and directory controls plus a long unterminated input.

## Tasks

- [x] Reproduce the false positive with valid and missing files.
- [x] Recognize the delimited target before href processing. Add paired examples in seed 040.
- [x] Check validator and public lint results including malformed input controls.

## Agent Execution Graph

1. QA reproduces the motivating case and a valid control on the baseline.
2. Engineering implements the bounded change after the fixture establishes the failure. Docs aligns the named instructions with the settled behavior.
3. QA verifies the changed consumer and its controls before independent delivery review.

## Serialization Points

The coordinator serializes edits to shared files. Independent reviewers have read-only access. Preserve unrelated local prose, historical records, hooks and generated regions. Record any newly discovered write target and reassess coverage before editing it.

**Review targets (repo-relative paths):**

- `.wavefoundry/framework/scripts/wave_lint_lib/link_validators.py`
- `.wavefoundry/framework/scripts/tests/test_docs_lint.py`
- `.wavefoundry/framework/seeds/040-docs-structure-bootstrap.prompt.md`

## Affected Architecture Docs

N/A. Keep the local link-check boundary and existing diagnostic format. Use CommonMark 0.31.2 section 6.3 as the syntax reference for this subset.

## AC Priority

| AC | Priority | Rationale |
| --- | --- | --- |
| AC-1 | required | A contributor can use either supported spelling. |
| AC-2 | required | Broader recognition must preserve diagnostics and bounded execution. |

## Progress Log

| Date | Update | Evidence |
| --- | --- | --- |
| 2026-12-23 | Planning probe against upstream 1.66.3 in disposable fixtures. | Prefer paired delimiters over requiring authors to encode spaces if the ordinary checker resolves the enclosed path and still rejects a missing neighbor. |
| 2026-12-23 | Readback: AC-1/2. Fix the Markdown link validator and tests to resolve bracketed spaced paths while retaining adjacent missing-file reports. Preserve containment and existing exclusions. | Wave 26sw6 |
| 2026-12-23 | The link worker ran 30 targeted tests. test_malformed_or_escaped_links_leave_adjacent_diagnostics_intact and related link checks rejected mutations dropping the next-label bound, allowing nested openers or accepting escaped closing delimiters. Median times for 170K, 340K and 680K malformed characters were 9, 18 and 36 ms. | Wave 26sw6 |
| 2026-12-23 | LINK-01. Consume quoted titles that contain a literal link example before looking for the next destination. Single- and double-quote regression cases report both missing files and ignore the example. All 20 link unit tests passed in the 66-test focused run. | Wave 26sw6 |

## Decision Log

| Date | Decision | Reason | Alternatives |
| --- | --- | --- | --- |
| 2026-12-23 | Normalize the paired destination before link checks. | Planner default. The validator accepted real%20link.md, rejected the bracketed path with a fragment and accepted the same inner path with its fragment. A missing path still failed. Recheck both spellings on the next document set. | Mandating percent escapes preserves the false positive. An unrestricted regular expression risks consuming neighboring links. |

## Risks

| Risk | Mitigation |
| --- | --- |
| Delimiter ambiguity and excessive matching time | Use bounded parsing and adjacent-link controls. |

## Session Handoff

See `docs/agents/session-handoff.md` for current session state.
