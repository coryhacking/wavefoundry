# A rendered hook name claims the target's hook files

Owner: Engineering
Status: active
Last verified: 2026-12-21

Memory ID: `26n11-mem a-rendered-hook-name-claims-the-target-s-hook-files`
Kind: `failed_attempt`
Confidence: 0.8
Created: 2026-12-21
Updated: 2026-12-21
Source exploration cost: 165164
Action delta: When adding a rendered host hook, give it a wf- name and add a test that renders over operator files using the same name without the prefix.
Validation rationale: write_hook_bundle still overwrites and deletes by name; render_claude_settings now compares complete launcher commands through owned_commands, so the old substring claim was outdated.
Supersedes: `1yy8q-mem repaired-defect-del-hook-name-collision`

## Summary

The registry name of a rendered host hook claims files in every target repository. In render_platform_surfaces.py, write_hook_bundle overwrites `<name>.py` and by default deletes `<name>`, `<name>.sh` and `<name>.cmd`. In wave 1yzcz a new Claude hook named `session-start` would have overwritten or deleted an operator's own hook of that common name on setup or upgrade (DEL-HOOK-NAME-COLLISION); only a delivery red-team that rendered over operator files found it. Name new rendered hooks with the `wf-` prefix and never add a common operator name to stale-file cleanup. render_claude_settings now removes only commands that match a complete managed launcher, so operator settings entries are safer than operator files.

## Evidence

- `DEL-HOOK-NAME-COLLISION`
- `ev-del-hook-name-collision-3`
- `1yzcz`
- `test_session_start_hook.test_operator_session_start_hooks_survive_the_render`

## Targets

- `.wavefoundry/framework/scripts/render_platform_surfaces.py`
- `.wavefoundry/framework/scripts/tests/test_session_start_hook.py`
