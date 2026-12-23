# Align upgrade preview and recovery after rendering fails

Spec ID: `26sw2-bug align-upgrade-preview-and-render-recovery`
Spec Status: `implemented`
Owner: Engineering
Status: implemented
Last verified: 2026-12-23
Wave: 26sw6 upgrade-and-installation-reliability

## Rationale

A downstream operator saw a passing preview, a render failure and two different retry instructions. At 1.66.3 phase_dry_run already calls _check_investigator_upgrade. Our four-column Guru fixture stopped there. The alias-only fixture passed and retained the old entry. The exact downstream sequence remains unverified. An injected failure reproduced inconsistent continuation wording.

## Product Intent

Owners can reach the new standard without editing a command table, even when the installed runner refuses the table before it looks at the new release. Keep ordinary upgrades simple. Explain the one-time exception where affected users can find it before installing the fix. AC-1 and AC-5 cover entry. AC-2 through AC-4 cover interruptions and safety. AC-6 checks what the executable ZIP actually tells the operator.

## Requirements

1. Use the same read-only managed-row and destination checks for preview and application on identical inputs. Check the selected incoming rules through an existing trusted preview path where supported. If incoming rules or actual write access cannot be tested, make that limitation explicit in CLI and MCP results. Recheck at apply. No probe writes to target surfaces, execution of untrusted pack code or new approval path.
2. Use the durable failed phase, original MANIFEST snapshot, retained archive identity and applicable storage, checkpoint and index-guard state to choose one supported next action. Reuse the existing pending-upgrade resolver and precedence for CLI failure, subsequent status and MCP replies. Include the original sanitized cause when known, the affected path and the exact platform-quoted continuation. Older incomplete state must give safe guidance without inventing a cause or selecting another pack.
3. Keep existing host-stop requirements and confirmation flags for retained retries. Explain why the current continuation requires stopped hosts, even when storage migration is absent. The runner may replace code loaded by attached hosts. Use existing storage, live-host, private-pack and index protections. Never claim automatic shutdown, set a confirmation on behalf of the operator, auto-resume from status or accept a different archive.
4. Handle ContainedFileRefused and its cause before mapping raw OSError codes. A refused path can carry EPERM. Never recommend granting access or bypassing containment for it. For a genuine EPERM or EACCES, name the operation and safe relative path, explain possible host or sandbox restrictions and give one scoped remedy. Distinguish disk exhaustion. Keep secrets and raw exception paths out of output and subprocess output off MCP stdout.
5. Keep Upgrade Wavefoundry as the default. In the published release instructions and upgrade prompt, describe one exception for an installed runner that rejects a recognizable managed row before checking the incoming pack. Verify the target ZIP against the release checksums first. Exclude pending upgrades, ambiguous ownership and unrelated failures. Follow the existing stopped-host procedure, including for preview. From the target root, preview with `python3 -I "<verified-pack.zip>" --root . --confirm-hosts-stopped --dry-run`. After approval and rechecking the same inputs, use the same command without `--dry-run`. Use the actual platform interpreter and quoted path. Follow the returned continuation through verification and restart. No new command, table edits or intermediate release. The next ordinary upgrade uses the corrected installed runner.
6. Use the same recovery decision at the executable ZIP boundary. Report a preview as a preview even on success. A failed preview must explain the refusal without offering an apply, cleanup or temporary command. No preview implies an installed change or a post-apply restart. Verify the approved checksum again before apply. After an interrupted apply, the durable project checkpoint and retained identity govern the next step. Surface only a runnable continuation supported by that state. If evidence is missing or inconsistent, preserve it and report the blocker. Never replay an entire ZIP over an open checkpoint.

## Scope

**Problem statement:** A downstream operator saw a passing preview, a render failure and two different retry instructions.

**In scope:**

- Engineering owns preflight, recovery resolution, CLI and MCP projection and contained-write diagnostics. QA owns temporary upgrade rehearsals. Docs owns matching recovery guidance in the published install block, seed 160, local upgrade prompt and contract. Integrate the command table cases from `26sw1-bug preserve-investigate-shortcut-tables`.

**Out of scope:**

- Adding a shutdown exemption, relaxing trust checks, changing storage formats, granting permissions, redesigning all upgrade phases or promising a write will succeed. Catalog parsing belongs to `26sw1-bug preserve-investigate-shortcut-tables`.

## Acceptance Criteria

- [x] AC-1: On a fixed customized fixture, dry-run and apply agree on deterministic conflicts before extraction. Only the documented preview logs may change. CLI and MCP state untested incoming or permission checks. An intervening content or path change is caught at apply.
- [x] AC-2: Interrupt immediately before and after a surface write in a disposable upgrade with a customized table. Verify the persisted state, initial error and later CLI and MCP responses agree on phase, cause when available, pack and next action. Execute the retained retry, confirm correct pruning, one intended catalog edit, preserved local data and no redundant extraction at target. Repeating observation cannot mutate state.
- [x] AC-3: Retained render retries keep the current stop instructions and confirmation flag. Test refusal without required confirmation and preserve storage, live-host, partial extraction, uncertain state and index protections. Reject changed bytes at the same path and stale continuations. Compare POSIX and Windows arguments including paths with spaces.
- [x] AC-4: Exercise a ContainedFileRefused carrying EPERM beside raw EPERM, EACCES and ENOSPC through the writer. Verify distinct sanitized remedies, failure status and unchanged protected files. No permission escalation suggestion for a refused path. The advertised command fits the phase and preserves required arguments.
- [x] AC-5: Rehearse a real protocol-2 project with an unmodified 1.66.3 runner and the four-column Guru fixture from 26sw1. Prove installed preview and apply refuse before opening the pack. Using the published instructions and a built candidate ZIP, verify stopped-host enforcement, incoming preview without project edits beyond documented logs, approval, apply, any required continuation, cleanup and final audit. Check one Investigate row, preserved metadata and aliases, correct version and no pending state. Run a normal follow-on upgrade with the corrected runner. Compare with a stock upgrade and an older runner that gets past the table. No extra intervention for unaffected cases. Reject a changed archive or ambiguous row without overwriting local data.
- [x] AC-6: Exercise the candidate ZIP as a process. Check successful and failed preview results after scratch cleanup, including exit status, structured fields and human guidance. Neither advertises completion, cleanup or a deleted runner. Replace the approved ZIP before apply and verify refusal. Interrupt the actual incoming apply on both sides of a render write. Compare the wrapper with subsequent CLI and MCP advice. Execute each advertised continuation on its originating fixture and verify recovery through final audit. A refusal must explain any missing proof without suggesting an unusable command.

## Tasks

- [x] Trace phase_dry_run, phase_preflight, _finalize_failed_upgrade, _pending_upgrade and restart_command with the same inputs. Verify the existing stop boundary and explain it consistently.
- [x] Share the preview checks and continuation decision. Carry sanitized cause through retained state compatibly and align CLI, MCP and seed instructions.
- [x] Run the interrupted upgrade matrix with the migrated catalog and record observable replies, archive identity, writes, cleanup and limits.
- [x] Publish the bounded first-upgrade instructions in the release template and test them from a pre-fix installation with the real candidate package. Retain evidence of the final state, normal follow-on and negative controls.
- [x] Check preview meaning and run the recovery instructions from the executable ZIP against their own interrupted checkpoints.

## Agent Execution Graph

1. QA reproduces the motivating case and a valid control on the baseline.
2. Engineering implements the bounded change after the fixture establishes the failure. Docs aligns the named instructions with the settled behavior.
3. QA verifies the changed consumer and its controls before independent delivery review.

## Serialization Points

The coordinator serializes edits to shared files. Independent reviewers have read-only access. Preserve unrelated local prose, historical records, hooks and generated regions. Record any newly discovered write target and reassess coverage before editing it.

**Review targets (repo-relative paths):**

- `.wavefoundry/framework/scripts/upgrade_wavefoundry.py`
- `.wavefoundry/framework/scripts/sqlite_storage_migration.py` (existing restart contract)
- `.wavefoundry/framework/scripts/upgrade_bundle.py` (preview results and checkpoint guidance)
- `.wavefoundry/framework/install/install-block.md`
- `.wavefoundry/framework/scripts/tests/test_upgrade_protocol.py`
- `.wavefoundry/framework/scripts/tests/test_upgrade_recovery_guidance.py`
- `.wavefoundry/framework/scripts/tests/test_build_pack.py`
- `.wavefoundry/framework/scripts/render_platform_surfaces.py`
- `.wavefoundry/framework/scripts/render_agent_surfaces.py`
- `.wavefoundry/framework/scripts/wf_server/upgrade_handlers.py`
- `.wavefoundry/framework/scripts/upgrade_lib.py`
- `.wavefoundry/framework/scripts/tests/test_upgrade_wavefoundry.py`
- `.wavefoundry/framework/scripts/tests/test_upgrade_docs_preflight.py`
- `.wavefoundry/framework/scripts/tests/test_upgrade_failure_surfacing.py`
- `.wavefoundry/framework/scripts/tests/test_render_platform_surfaces.py`
- `.wavefoundry/framework/scripts/tests/test_storage_upgrade_resume.py`
- `.wavefoundry/framework/seeds/160-upgrade-wavefoundry.prompt.md`
- `docs/prompts/upgrade-wavefoundry.prompt.md`
- `docs/architecture/contracts/mcp-tool-surface.md`

## Affected Architecture Docs

Update the pending-upgrade and preview promises in docs/architecture/contracts/mcp-tool-surface.md. Apply docs/principles/engineering-safe-retry.md to both interruption points.

## AC Priority

| AC | Priority | Rationale |
| --- | --- | --- |
| AC-1 | required | Preview must distinguish checked conditions from unknowns. |
| AC-2 | required | Operators must recover without guessing or losing work. |
| AC-3 | required | Stop instructions must match the host protections already enforced. |
| AC-4 | required | A permission remedy must never bypass containment. |
| AC-5 | required | A fix that the installed runner cannot reach leaves affected operators blocked. |
| AC-6 | required | A correct child process cannot compensate for misleading instructions from the ZIP. |

## Progress Log

| Date | Update | Evidence |
| --- | --- | --- |
| 2026-12-23 | Planning probe against upstream 1.66.3 in disposable fixtures. | Assume the original pack can repair a rendering failure on a fully extracted tree. Prefer explicit retained identity over discovery unless the same verified pack requires a second extraction or the altered archive proceeds. |
| 2026-12-23 | Tested installed preview and apply preflight against a deliberately missing ZIP in temporary copies of 14 upstream tags. | The three-column Guru control reached pack lookup throughout. Four columns reached lookup on 1.60.0 through 1.64.3 and triggered the row refusal on 1.65.0 through 1.66.3. The 1.66.3 executable ZIP required stopped hosts and reproduced its own row failure against 1.64.3. Candidate success remains unproven. |
| 2026-12-23 | Red-team review of executable preview and interrupted apply. | Baseline wrapper could report completion on preview, offer a deleted runner or retry the ZIP against an open checkpoint. AC-6 checks the externally visible instructions. |
| 2026-12-23 | Readback: AC-1 to AC-6. Align preview and retained recovery across runner, executable ZIP, CLI, MCP and release instructions. A blocked 1.66.3 install can use the verified candidate with stopped hosts. Never relax confirmation or recommend overriding containment. | Wave 26sw6 |
| 2026-12-23 | Gapfill: Checked the current working diff and test fixtures on disk alongside targeted MCP reads because concurrent edits are not indexed immediately. The resolver now uses original package evidence and retains confirmation. Two baseline tests, 40 recovery tests and three focused writer and retry tests passed. | Wave 26sw6 |
| 2026-12-23 | 17 retained-checkpoint tests passed, including matching initial, CLI, status and MCP guidance, original archive proof, same-path replacement, observed live hosts and confirmation. Compared POSIX round-trip and generated PowerShell arguments with a spaced apostrophe path, without a Windows host. In temporary copies AllowReplacement, OmitHostConfirmation and ConfuseContainment each broke the expected refusal. Retained render cause uses a validated project-relative path and fixed remedies. | Wave 26sw6 |
| 2026-12-23 | The ZIP worker reported 67 passing focused tests and detected the deleted stale-decision guard. The wider 881-test run included four failures and two skips during concurrent edits. All five selected checks passed on rerun after updating the obsolete instruction test. Candidate 59c98fc6 recovered before the catalog write through audit. This exposed misleading cleanup advice for an already removed embedded ZIP. Routed cleanup to its owner and reran three checks successfully, including both interruption cases, refusal after catalog drift and distinct archive preservation. No permission or ownership guard relaxed. | Wave 26sw6 |
| 2026-12-23 | Both real render interruptions passed on the unmodified installed 1.66.3 fixture using candidate 59c98fc6. The checks in rehearsal/results-5vod0vfh covered wrapper, CLI, MCP and checkpoint agreement, replay refusal, verified retained retry, no re-extraction, pruning, local data, catalog and final audit. That archive predates the duplicate cleanup advice fix, independently covered by the focused executable ZIP test. | Wave 26sw6 |
| 2026-12-23 | The successful ordinary next-preview.json from the corrected runner was passed unchanged as subprocess output to wf_upgrade_response in dry_run mode. It returned ok and preserved the CLI render_preview field naming untested write access and other renderers. The executable ZIP test changed the role path between preview and apply and verified refusal with the original version and no checkpoint. | Wave 26sw6 |
| 2026-12-23 | Verification follow-up while the separate vocabulary delivery is active. Update the caller inventory in tests/fixtures/line-ending-census.json for phase_surface_rendering and the existing test_upgrade_docs_preflight.py fixture for the confirmed MANIFEST retry. These tests exercise the admitted checkpoint and stop rules. The full run during development failed and cannot qualify the delivery. | Wave 26sw6 |
| 2026-12-23 | Eight serial real-package scenarios passed in results-5vod0vfh. The 1.66.3 custom case succeeded with the verified candidate then upgraded normally. Stock 1.66.3 and customized 1.64.3 upgraded ordinarily. Both interruption points recovered. The remaining controls established the original refusal, ambiguity, host confirmation and archive substitution defenses. The preflight and generated caller tests passed after aligning their fixtures. Rehearsal used disposable macOS projects with offline caches, direct MCP handlers and a local checksum list, without downloads or live host shutdown. | Wave 26sw6 |
| 2026-12-23 | RT-01 and RT-02. The shared recovery check verifies the installed runner against the retained ZIP before advertising its command. Tests cover disappearance, a stale marker, empty and truncated scripts, a same-size replacement and restoration. Moved the extra runner fixture into the one manifest test that needs it after two duplicate-directory setup errors. All 66 targeted recovery and link tests passed together. | Wave 26sw6 |
| 2026-12-23 | The older stale-marker positive fixture now installs and archives the real runner, instead of creating an empty placeholder. Its original setup failed with KeyError after RT-02. All 10 recovery-guidance checks pass after the test-only change. Rehearsal candidate a1ec0998 excludes tests. | Wave 26sw6 |
| 2026-12-23 | Final packaged rehearsal results-2bfr7zip. Candidate SHA-256 a1ec0998c01ea21f40fd7257726f64f0d67ad7f95a5828f33a78593ec7daa347 passed the 1.66.3 first upgrade, ordinary follow-on 59f9d9ae, and interruptions immediately before and after the catalog write. Both interruptions passed CLI and MCP status, rejection without confirmation, retained retry, final audit and repeat render. Local test archives only. | Wave 26sw6 |

## Decision Log

| Date | Decision | Reason | Alternatives |
| --- | --- | --- | --- |
| 2026-12-23 | Keep existing stops and reuse the executable ZIP for the first blocked upgrade. | The installed runner can fail before reading the fix. Direct launch runs the incoming code. One additional stop for affected projects preserves their edits. | A manual table rewrite risks losing project content. A render-only shutdown exception lacks host-safety evidence. Requiring the ZIP route for everyone adds needless work. |

## Risks

| Risk | Mitigation |
| --- | --- |
| An already-stamped VERSION can hide partial work or a loaded older process | Require affirmative state and identity evidence in addition to version equality. Preserve stricter continuations on conflicts. |

## Session Handoff

See `docs/agents/session-handoff.md` for current session state.
