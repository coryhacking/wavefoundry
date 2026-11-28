# Inspect retained upgrades offline and align pack selection

Spec ID: `24kw2-enh inspect-retained-upgrades-without-server`
Spec Status: `implemented`
Owner: Engineering
Status: implemented
Last verified: 2026-11-28
Wave: `24l52 setup-and-upgrade-diagnostics`

## Rationale

The ambiguous upgrade refusal refers to the MCP-only status tool. The launcher help exposes detection, listing and a primary-phase summary. Seed 100 describes lexicographic selection while seed 160 and the CLI use semantic versions.

## Product Intent

An operator whose MCP server cannot start can inspect retained upgrade evidence locally and select the same pack that the supported upgrade workflow would select.

## Requirements

1. Expose shared read-only upgrade status in the CLI.
2. Make ambiguous checkpoints recoverable through an accurate inspection instruction.
3. Unify public pack-selection guidance with the actual selector.

## Scope

Provide a plain CLI route and machine-readable result compatible with existing MCP status semantics. Correct the canonical bootstrap seed and its affected self-hosted guidance.

Outside this change are automatically clearing checkpoints, accepting a matching pack digest as retry authority, and changes to the external 3.1.1 runner.

## Acceptance Criteria

- [x] AC-1: From a supported Python installation without a running MCP server or healthy shared tool environment, invoke wf upgrade --status for absent, retained, malformed and inaccessible state. Report absent only on positive evidence. Compare shared result fields with wf_upgrade_status for the same fixtures. Preserve existing MCP result fields and do not change checkpoint, lock or manifest bytes or dispatch a mutating action.
- [x] AC-2: Trigger upgrade_checkpoint_ambiguous. The refusal keeps its existing guard, gives the platform-correct status command and explains what can be inspected. Existing lock evidence alone never asserts a live process or authority to resume. Existing detect/list/summary behaviors continue to work.
- [x] AC-3: Given packs whose lexical and semantic ordering differ, verify seed 100 and affected derived instructions direct agents to --detect-zip and --list-zips and agree with seed 160 and actual CLI choice. Reconciliation preserves intentional project-local prompt content.

## Tasks

- [x] Factor the status projection behind server and CLI entry points, preserving pre-activation access.
- [x] Align canonical and local guidance and include status in the refusal.
- [x] Exercise isolation and recovery cases, plus numeric ordering using the existing public selection commands.

## Agent Execution Graph

1. Framework implementer traces the existing producers and consumers and updates the contracts and implementation.
2. QA exercises the acceptance matrix through the public entry points. The technical writer reconciles public guidance with the verified outputs.

## Serialization Points

- `.wavefoundry/framework/scripts/upgrade_wavefoundry.py`
- `.wavefoundry/framework/scripts/wf_cli.py`
- `.wavefoundry/framework/scripts/wf_server/upgrade_handlers.py`
- `.wavefoundry/framework/seeds/100-project-prompt-surface-bootstrap.prompt.md`
- `.wavefoundry/framework/seeds/160-upgrade-wavefoundry.prompt.md`
- `docs/prompts/upgrade-wavefoundry.prompt.md`

## Affected Architecture Docs

Update `docs/architecture/contracts/mcp-tool-surface.md` for parity with the offline CLI and the public upgrade prompt as needed.

## AC Priority

| AC | Priority | Rationale |
| --- | --- | --- |
| AC-1 | required | Expose shared read-only upgrade status in the CLI. |
| AC-2 | required | Make ambiguous checkpoints recoverable through an accurate inspection instruction. |
| AC-3 | required | Unify public pack-selection guidance with the actual selector. |

## Progress Log

| Date | Update | Evidence |
| --- | --- | --- |
| 2026-11-28 | Readback: expose the existing lock projection through the system-Python CLI, distinguish confirmed absence from malformed or inaccessible state, and give an executable recovery command. A disconnected operator currently sees only MCP guidance. Inspection must preserve the retained lock and original package. | AC-1 through AC-3 cover the dispatcher, upgrade reader, public surfaces and pack-selection guidance. |
| 2026-11-28 | Validated the report and reviewed the proposed boundaries. | The ambiguous upgrade refusal refers to the MCP-only status tool. The launcher help exposes detection, listing and a primary-phase summary. Seed 100 describes lexicographic selection while seed 160 and the CLI use semantic versions. |
| 2026-11-28 | Implemented offline checkpoint inspection, the ambiguity remedy and numeric pack guidance. | Nine public status tests passed. Eight retained/absent/malformed/unreadable cases matched the MCP data under an incompatible tool environment, and an actual checkout launcher returned JSON under that environment. Handler ownership, exact wrapper digest and dispatcher controls passed (59 tests). Both ZIP selectors chose 910.10.0 before 910.9.0. |
| 2026-11-28 | Guard checks used isolated source mutations. | Removing the status exception from environment activation failed all eight cases of test_offline_dispatcher_matches_mcp_status_without_activating_or_mutating. Removing the checkout-local command failed test_ambiguous_checkpoint_names_shell_correct_read_only_inspection. |

## Decision Log

| Date | Decision | Reason | Alternatives |
| --- | --- | --- | --- |
| 2026-11-28 | Use the existing status projection on both entry points. | The recovery channel must work before MCP and retain one interpretation of checkpoint evidence. | The primary-phase summary does not inspect the retained state. |

## Risks

| Risk | Mitigation |
| --- | --- |
| Uncertain checkpoint evidence might prompt an unsafe retry. | Keep refusal and operator recovery intact and explicitly represent unreadable or malformed evidence. |

## Session Handoff

See `docs/agents/session-handoff.md` for current session state.
