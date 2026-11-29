# Select the current delivery verdict at close

Spec ID: `24ma7-bug select-current-delivery-verdict`
Spec Status: `implemented`
Owner: Engineering
Status: implemented
Last verified: 2026-11-28
Wave: 24onj current-verdict-and-approval-attribution

## Rationale

On v1.56.1, replaying the summary generator on wave 22bs0 selected the November 2 assessment of the original scope. The November 3 assessment of the expanded delivery appears earlier in the same section. The stored final summary describes the expanded delivery. The replay exposed a selection error.

## Product Intent

A maintainer opening a closed wave can identify the final reviewed outcome, its evidence and its limitations, even after same-day corrections or a scope expansion. AC-1 and AC-2 exercise that outcome through Close.

## Requirements

1. Give the reviewed assessment an explicit, unique designation within the existing Review Checkpoints section. Use one visible third-level heading, `### Current delivery assessment`, under `## Review Checkpoints`. Its body contains one authored `Intent outcome:` verdict and its supporting paragraphs through the next heading of equal or higher level. Keep its evidence references and limitations together with its text.
2. On correction or scope expansion, designate the replacement assessment and retain the earlier narrative as history. Close preview and publication must agree on the selected assessment.
3. Preserve readable historical waves and existing closed summaries. For unmarked records with one eligible verdict, use that verdict. For competing unmarked verdicts or multiple current designations, surface the ambiguity and the author action. Never select a disputed verdict by position or timestamp. Preserve legacy no-verdict compatibility without inventing success. An empty or duplicate designation, or a designation containing competing verdicts, is ambiguous. For an already-closed wave with a populated stored summary, preserve that summary and disclose any disagreement between the historical candidates; no historical edit is required.

## Scope

Cover the authoring guidance, close summary and its tests across supported wave vocabularies. Historical backfill, automated proof of narrative truth and changes to signoff authority are outside this change.

## Acceptance Criteria

- [x] AC-1: Close selects the explicitly current expanded assessment in a fixture derived from 22bs0 with either paragraph order. Two same-day assessments with opposing conclusions yield the designated one and its complete limitations.
- [x] AC-2: Close preview identifies conflicting current designations and ambiguous unmarked assessments. Publication cannot overwrite an existing historical summary with a guessed verdict. An author can resolve an active record and retry successfully.
- [x] AC-3: A single unmarked verdict retains its evidence and qualification. A legacy wave with no verdict still uses the legacy summary. Headings and example verdicts in fenced code or Markdown comments cannot designate a current verdict.

## Tasks

- [x] Identify the canonical designation and update Review and Close instructions and corresponding shipped surfaces.
- [x] Implement shared selection for preview and close with actionable ambiguity handling.
- [x] Exercise the public close path with ordering, malformed and compatibility controls. Reintroduce positional selection and record the failing test.

## Serialization Points

- `.wavefoundry/framework/scripts/wf_server/server_impl.py`
- `.wavefoundry/framework/scripts/tests/test_server_tools_lifecycle.py`
- `.wavefoundry/framework/install/lifecycle-prompts/`
- `.wavefoundry/framework/seeds/`
- `docs/prompts/close-wave.prompt.md`, `docs/prompts/review-wave.prompt.md`

## Agent Execution Graph

Settle the marker and legacy contract, implement its reader and writer guidance, then verify Close on isolated wave records.

## Affected Architecture Docs

Update the close and review contract in `docs/architecture/contracts/mcp-tool-surface.md`.

## AC Priority

| AC | Priority | Rationale |
| --- | --- | --- |
| AC-1 | required | Reproduces the incorrect verdict. |
| AC-2 | required | Prevents ambiguous evidence from entering the summary. |
| AC-3 | required | Protects existing records. |

## Decision Log

Planner selected an explicit current designation on the authored assessment. A date sort cannot distinguish same-day corrections. A file-order convention repeats the historical failure. Replaying the expanded-scope fixture tests selection, while independent delivery review still owns whether the authored claim is true.

## Progress Log

Readback: Close must select the designated assessment and its qualifications in either order; ambiguity must preserve historical summaries. Implementation touches the close composer, authoring prompts and lifecycle tests.

2026-11-28: The internal review executed the v1.56.1 summary composer on the retained 22bs0 wave. The result cited the earlier scope.

2026-11-28: Public close preview and publication selected the qualified assessment in either order. Restoring the former positional composer in memory failed the expanded-scope assertion. Independent reviewers found hidden verdicts after an unterminated fence or comment and writes into a fenced summary example. Cycle 1 repaired both. The focused close and checklist tests exercised selection, on-disk publication, visible completion timestamp and archived summary reads.

## Risks

Historical re-close can overwrite valuable qualifications. Exercise existing summaries before permitting a write.
