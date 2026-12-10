# Readiness round 5, scope narrowing (2026-12-06)

Owner: Engineering
Status: active
Last verified: 2026-12-06

Scripted run wf_04815e48-be0: five lanes (low effort) checked only the Antigravity removal, then council-chair.

## red-team: FINDINGS; intent fit establishes

- RT-N1 (non-blocking): AC-6 still carries a leftover from the removed Antigravity clause. Evidence: spec line 81: "the Codex Stop and session-start entries with `commandWindows`, ; foreign entries..." The stray ", ;" should become ";".
- Executed: grep -n -i for antigravity|workspacePaths|.agents/hooks|three hosts|dialect|merge|6.x across the spec and wave.md; sed -n over Requirements 36-52 and ACs/Tasks 74-93

I found one non-blocking problem and nothing that blocks readiness. The removal is complete: there are no remaining references to workspacePaths, .agents/hooks.json, "three hosts" or a third input dialect. Antigravity still appears in lines 23, 31, 52 and 68, but only to say it was removed or is out of scope, plus the historical Progress Log and Decision Log rows. The renumbering is consistent: the Codex launcher is 6.3, the merge helper is 6.4, and 6.4 names only .codex/hooks.json. Requirement 8 lists a single merge target, and AC-5 now has three cases. The Progress Log line 149 still says "four cases" and "6.4", but that is a historical record. The remaining requirements and ACs hold for Claude Code and Codex. AC-1, AC-3 (lint), AC-4, AC-5 and AC-6 fail with the fix absent because the hook, the launcher and the merge helper do not exist yet. The one problem: AC-6 has a stray ", ;" left from the deleted clause (line 81).

## code-reviewer: FINDINGS; intent fit establishes

- N1 (non-blocking): AC-6 has a leftover punctuation fragment where the Antigravity clause was cut out Evidence: 259kb-enh honest-account-stop-hook.md:81 reads 'the Codex Stop and session-start entries with `commandWindows`, ; foreign entries...'. The meaning is intact. Remove ', ' before ';'.
- Executed: grep -n -i -E "antigravity|workspacePaths|\.agents/hooks|three hosts|6\.[0-9]" on the spec and wave.md; grep for Requirement 6 items, AC-5, AC-6 and merge targets

The removal is complete and consistent. I found no `workspacePaths`, `.agents/hooks.json` or 'three hosts' anywhere. Outside the historical Decision Log and Progress Log rows (lines 146, 147, 149, 158), 'Antigravity' appears only in explicit 'unchanged' or out-of-scope boundary statements (lines 23, 31, 52, 68). Requirement 6 now runs 6.1 to 6.4: Codex launcher at 6.3, merge helper at 6.4. Install and reconcile (Requirement 8) name only `.codex/hooks.json`. AC-5 has three Codex cases, consistent with 6.3 and its root-only residual. wave.md Objective and Summary name only Claude Code and Codex. Every remaining requirement and AC is host-specific to Claude Code or Codex. Each would still fail with the fix absent: no Stop entry, launcher or merge helper exists. Line 149 says 'four cases'; that is a historical round-3 row, so it is fine. One non-blocking nit: AC-6 (line 81) has a stray ', ;' left from the cut.

## qa-reviewer: FINDINGS; intent fit establishes

- N-1 (non-blocking): AC-6 still carries a stray fragment where the Antigravity render entry was cut out. Evidence: 259kb-enh honest-account-stop-hook.md line 81: "the Codex Stop and session-start entries with `commandWindows`, ; foreign entries in `.codex/hooks.json`...". The meaning is intact, but ", ;" should read ";".
- Executed: grep -niE "antigravity|workspacePaths|\.agents/hooks|three hosts" on the spec and wave.md; sed reads of Requirements, Scope, ACs, Tasks, Graph, Serialization, Platform, Decision Log and Risks

Antigravity is fully removed, with one leftover in the punctuation. Nothing in the spec or wave.md mentions workspacePaths, .agents/hooks.json or "three hosts". Antigravity now appears only in scope exclusions (Product Intent, Req 9, Out of scope) and in the historical Progress Log and Decision Log rows. One historical Decision Log alternative still says "three formats". Requirement 6 is numbered 6.1 to 6.4: the Codex launcher is 6.3 and the merge helper is 6.4. AC-5 now has three cases, consistent with 6.3. AC-1 to AC-9 hold for Claude Code and Codex and would fail without the fix, because the hook, launcher, lint check and render entries do not exist yet. The one leftover is the stray ", ;" in AC-6 (non-blocking).

## architecture-reviewer: FINDINGS; intent fit establishes

- AR-1 (non-blocking): The Antigravity removal left a stray punctuation fragment in AC-6. Evidence: AC-6 reads 'the Codex Stop and session-start entries with `commandWindows`, ; foreign entries...'. A list item was deleted but its separator was left behind. Fix: change ', ;' to ';'. The AC's meaning is unaffected.
- Executed: grep -n -i -E 'antigravity|workspacePaths|\.agents/hooks|three hosts|third (input|dialect)|6\.[3-9]|second merge' on the 259kb spec and wave.md; grep for Requirement 6 numbering and AC-5; sed reads of Requirements 1-9, AC-1 to AC-9 and the wave.md Objective.

The removal is complete with one cosmetic slip. The spec and wave.md contain no workspacePaths, no .agents/hooks.json and no 'three hosts'. Antigravity appears only in the operator quote, the explicit exclusions (Outcome, Requirement 9, Out of scope) and the historical Decision Log and Progress Log rows. Requirement 6 now has four items: 6.3 is the Codex launcher and 6.4 the merge helper. Requirement 8 names only .codex/hooks.json. AC-5 has three Codex cases that agree with 6.3. The wave.md Objective names Claude Code and Codex. Every remaining requirement and AC applies to both hosts. Each still fails with the fix absent, because the hook body, launcher and lint rule do not exist yet. The one finding (AR-1) is a leftover ', ;' in AC-6, cosmetic and non-blocking.

## docs-contract-reviewer: FINDINGS; intent fit establishes

- R1 (non-blocking): One dangling Antigravity residue: requirement 5 still lists `executionNum` in the turn locator. Evidence: Spec line 44 (requirement 5) gives the turn locator as `turn_id`, `executionNum` or transcript line count. `executionNum` was the Antigravity field. Claude Code and Codex use `turn_id` and the transcript line count. Drop `executionNum`. This is cosmetic: the locator still works without it.
- R2 (non-blocking): Line 149 cites 'Requirement 6.4', which now names the merge helper, not the AC-5 launcher case. Evidence: This is in the readiness round 3 Progress Log row. Historical rows are exempt, so no action is needed.
- Executed: grep over the spec and wave.md for antigravity, workspacePaths, .agents/hooks, three hosts, executionNum and requirement numbers; sed reads of spec lines 23, 43-46 and 80.

The removal is complete. Outside the Progress Log and Decision Log rows, every Antigravity mention is a deliberate "removed at the operator's direction" note (spec lines 23 and 68). There is no workspacePaths, no `.agents/hooks.json`, no "three hosts", and wave.md has no Antigravity text. Requirement 6 is consistent: 6.1 is Claude, 6.2 is Codex, and requirement 8 names only `.codex/hooks.json`. AC-5 has three cases, AC-6 and AC-8 cover Claude Code and Codex only, and the requirements still map to testable ACs for both hosts. The only leftover is R1, a non-blocking nit.

## council-chair: PASS; intent fit establishes

- CC-1 (non-blocking): AC-6 has a stray ", ;" left where the Antigravity render entry was deleted. All five lanes reported it. Evidence: spec line 81: "the Codex Stop and session-start entries with `commandWindows`, ; foreign entries in `.codex/hooks.json`...". Change ", ;" to ";". The meaning is intact.
- CC-2 (non-blocking): Requirement 5 still lists the Antigravity field `executionNum` in the turn locator (found by docs-contract R1 and confirmed by my grep). Evidence: spec line 44: "a turn locator (`turn_id`, `executionNum` or the transcript line count)". Drop `executionNum`. Claude Code and Codex still resolve a locator without it.
- Executed: grep -n -i -E "antigravity|workspacePaths|\.agents/hooks|three hosts|executionNum|, ;|three formats" on 259kb-enh honest-account-stop-hook.md and wave.md

The verdict is PASS: no blocking finding remains, and the removal is complete. My grep found no workspacePaths, .agents/hooks.json or "three hosts". Antigravity appears only in exclusion notes (lines 23, 31, 52, 68) and in historical log rows (146, 147, 149, 158, 162). Two non-blocking leftovers: the ", ;" in AC-6 (line 81) and `executionNum` in Requirement 5 (line 44). The lanes agree that each requirement and AC still holds for Claude Code and Codex and still fails with the fix absent, since the hook, launcher and merge helper do not exist. I did not recheck this myself. Strongest challenge: `executionNum` is a behaviour residue, not punctuation, and an implementer could build Antigravity parsing from it. Alternative: delete it alongside the ", ;" in one Progress Log-recorded edit before implementation.

