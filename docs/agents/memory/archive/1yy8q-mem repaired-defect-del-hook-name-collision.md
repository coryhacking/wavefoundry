# Repaired defect DEL-HOOK-NAME-COLLISION

Owner: Engineering
Status: archived
Last verified: 2026-11-26

Memory ID: `1yy8q-mem repaired-defect-del-hook-name-collision`
Superseded by: `26n11-mem a-rendered-hook-name-claims-the-target-s-hook-files`
Kind: `failed_attempt`
Confidence: 0.6
Created: 2026-09-24
Updated: 2026-12-21
Source exploration cost: 165164
Source event: `finding:1yzcz:DEL-HOOK-NAME-COLLISION`
Validation: promote
Validated by: agent
Action delta: Name every new rendered host hook in the wf- namespace and test a render over operator files with the common unprefixed name; a hook registry name is an ownership claim over those target files.
Validation rationale: Delivery red-team reproduced operator hook deletion and overwrite through the real renderer; the rename plus a regression test that fails against the old name was independently reverified by two lanes.
Evidence verified: true
Current target verified: true
Canonical overlap: none
Checked at: 2026-11-26T06:32:40Z
Check note: The session hook regression uses an operator-owned name as a control. Future hook additions need the same ownership check. Reviewed .wavefoundry/framework/scripts/tests/test_session_start_hook.py:83.
Check flags: target_churn
Archived: 2026-12-21
Archive reason: Superseded by 26n11-mem: render_claude_settings now matches complete launcher commands, so the original's settings claim was outdated.
Archive path: `docs/agents/memory/archive/1yy8q-mem repaired-defect-del-hook-name-collision.md`

## Summary

A rendered host hook's registry name is also an ownership claim over target files. `write_hook_bundle` deletes `<name>`, `<name>.sh` and `<name>.cmd` and overwrites `<name>.py`, and `render_claude_settings` drops any settings command containing `.claude/hooks/<name>.py`. A new Claude hook named `session-start` (wave 1yzcz) would therefore have deleted or overwritten an operator's own common `session-start` hook in every target on `wf setup` or upgrade; every readiness and implementation lane missed it, and the delivery red-team found it by rendering over operator files. Name new rendered hooks in the framework-owned `wf-` namespace, never add a common operator name to stale-file cleanup, and pin it with a render-over-operator-files test.

## Evidence

- `DEL-HOOK-NAME-COLLISION`
- `ev-del-hook-name-collision-3`
- `1yzcz`

## Targets

- `.wavefoundry/framework/scripts/tests/test_session_start_hook.py`
- `.wavefoundry/framework/scripts/render_platform_surfaces.py`
