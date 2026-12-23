# Return the complete requested framework seed

Spec ID: `26p3b-bug resolve-complete-framework-seeds-by-number`
Spec Status: `implemented`
Owner: Engineering
Status: implemented
Last verified: 2026-12-22
Wave: 26p3c reliable-installation-and-contract-identity

## Rationale

An installer asked for seed 030 and received a section of 012 whose heading mentions 030. In `wf_server/server_impl.py:3707–3759`, the first indexed path or heading containing the query wins. Only the disk fallback prefers a numeric filename prefix. The [MCP contract](../../architecture/contracts/mcp-tool-surface.md) promises canonical seed content. A fragment labeled as trusted instructions can omit most of a task.

A controlled upstream probe at `7968ce8c` passed two fixture rows through the real `WaveIndex.get_seed` with the payload reader substituted. Putting 012 first returned 012. Swapping the order returned 030. Removing both rows returned the full installed 030. The live tool got the right path but returned 371 of 22,994 characters, ending at “Tasks:”. A live 211 lookup also stopped in the preamble. See [the upstream review](../../reports/waveforge-3.3.0-upstream-triage.md).

## Product Intent

An installer can obtain every instruction for a numbered seed without guessing whether a result is complete or whether indexing changed which document it selected.

## Requirements

1. Resolve a numeric request against the exact number at the beginning of an installed seed filename. Never substitute a section mention, another number or an unrelated partial match. Report a useful miss or ambiguity. Preserve supported names, full paths, partial slugs and suggestions.
2. Separate identity from content. Use a contained read of the installed seed to return current text in source order, with headings, code blocks and line breaks intact. Treat index matches as candidates. Validate the selected file against the trusted seed directory before assigning framework trust. Preserve refusal behavior and the existing index refresh guard.
3. Prefer the full text for both the tool and corresponding MCP resource. Measure the largest shipped seeds against supported response limits. If a response must be bounded, expose a clear partial result and a tested continuation or complete-file retrieval instruction. Keep existing successful response fields and document any additions.

## Scope

Seed selection and delivery through Wavefoundry MCP. Preserve general search ranking, chunking and install sequencing. No changes to downstream branding or project records.

## Acceptance Criteria

- [x] AC-1: With the same installed files, both input row orders, an incomplete index missing 030 and the empty disk-fallback fixture return the same 030 path and complete text. A mention alone cannot turn an absent number into a success.
- [x] AC-2: Compare the registered tool and resource with installed seeds 012, 030 and 211 and the largest shipped seed. Verify the final section, code fences and exact reconstructed text. A reader can carry out instructions after “Tasks:” using the documented route. This verifies the intended outcome.
- [x] AC-3: Test exact names, paths, unique partial slugs, duplicate numbers, unknown numbers, stale rows, unreadable files and an escaping link. Never label an outside file, blank read failure or ambiguous match as trusted content.
- [x] AC-4: Verify existing response consumers and rebuild guards. Check that a changed installed seed supersedes stale indexed text and that any bounded response tells the caller how to obtain the remainder.

## Tasks

- [x] Add failing tests with realistic seed sections and opposite row orders. Capture the current tool and resource responses and measure payload sizes.
- [x] Implement shared identity resolution and safe source reads. Preserve existing error handling and document the response limits.
- [x] Compare all shipped numbered seeds to the source, exercise a packaged installation and run focused tests, docs lint and the framework suite.

## Agent Execution Graph

| Workstream | Owner | Depends On | Notes |
| --- | --- | --- | --- |
| Fixtures | QA | None | Exercise selection and content independently. |
| Delivery | MCP engineer | Fixtures | Own both endpoints and the contract. |
| Verification | Independent reviewer | Delivery | Check full content and the trusted directory boundary. |

## Serialization Points

One MCP engineer owns shared server and contract edits across this change and 26p3a. QA owns test files. Reviewers examine the integrated changes read-only.

**Review targets (repo-relative paths):**

- `.wavefoundry/framework/scripts/wf_server/server_impl.py`
- `.wavefoundry/framework/scripts/tests/test_server_tools_retrieval.py`, `.wavefoundry/framework/scripts/tests/test_server_tools_lifecycle.py`
- `docs/architecture/contracts/mcp-tool-surface.md`

## Affected Architecture Docs

Clarify numeric matching, completeness and missing results in [the MCP tool contract](../../architecture/contracts/mcp-tool-surface.md) for both entry points.

## AC Priority

| AC | Priority | Rationale |
| --- | --- | --- |
| AC-1 | required | Retrieve the right seed every time. |
| AC-2 | required | Deliver the whole instruction set. |
| AC-3 | required | Protect trust and compatibility. |
| AC-4 | required | Preserve safe operation during changes. |

## Progress Log

| Date | Update | Evidence |
| --- | --- | --- |
| 2026-12-22 | Confirmed order dependence and incomplete results. | Controlled payload rows and live MCP reads described above. |
| 2026-12-22 | Readback: AC-1–4. Resolve complete seeds through the public tool and resource in server_impl.py. A reference to 030 in seed 012 must lose to installed 030. Reject escaping paths and preserve index rebuild safety. | Reviewed plan in 26p3c. |
| 2026-12-22 | The registered client compared 73 checkout and 72 fixture seed files with both endpoints. The largest source was 244,166 bytes. Before repair, the 030 lookup could return seven characters from 012. The retrieval worker reported 55 checks passed. | Focused checks in 26p3c. |

## Decision Log

| Date | Decision | Reason | Alternatives |
| --- | --- | --- | --- |
| 2026-12-22 | Planner prefers reading the selected installed file. | Changing rank alone still returns one chunk. Joining indexed chunks can duplicate overlapping text. | Use explicit continuation only if measured transport limits require it. |

## Risks

| Risk | Mitigation |
| --- | --- |
| Large results are cut off by a host. | Compare the text received by a client with the complete file. |
| A stale index points outside the installed seeds. | Resolve against the trusted installed directory and test refusal. |

## Session Handoff

Planned only. Coordinate shared edits with 26p3a. Investigator installation can use the complete installed seed independently.
