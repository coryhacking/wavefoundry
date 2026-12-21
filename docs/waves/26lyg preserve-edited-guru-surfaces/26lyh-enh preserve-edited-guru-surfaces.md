# Migrate edited Guru roles without losing project instructions

Spec ID: `26lyh-enh preserve-edited-guru-surfaces`
Spec Status: `implemented`
Owner: Engineering
Status: implemented
Last verified: 2026-12-20
Wave: 26lyg preserve-edited-guru-surfaces

## Rationale

A project can still hit a manual migration during a normal upgrade. In temporary checkouts using v1.59.0 files, the current preview accepted a local owner and notes. It refused a reordered metadata block, an extra blank line inside it, a role with a rewritten purpose and one trailing blank line on either a Claude wrapper or a Codex skill. Operators should be able to keep routine edits in place.

## Product Intent

Maintainers upgrading a project should see what will migrate in the ordinary preview and carry local investigation guidance forward automatically. A contract link or example using the word Guru must survive unchanged. The first useful outcome is migrating a clearly identified project role with no matching stock sentence (AC-1). AC-2 through AC-5 cover host artifacts, safe refusal, recovery and the normal package path. This supports dependable delivery and handoffs in VISION.md Horizons 1 and 3.

## Requirements

1. Keep the fast path for shipped files. Accept a uniquely identifiable legacy investigation role even when metadata order, spacing, line endings, ownership, local sections and all body wording differ. Require corroborating top-level identity from the role declaration, title and investigation shortcut bound to code_ask. Validate required fields and reject contradictory or duplicate identities. Ignore examples, code fences, quotes and comments as proof.
2. Translate only identified framework role fields and unambiguous live framework references. Preserve custom paragraphs, names, paths, examples, local rules, order and line endings outside authorized replacements. Report unresolved live references for reconciliation with their locations. Preserve historical records and project terminology. Retire the old command without introducing aliases.
3. For each generated native surface that the migration retires, recognize known shipped variants and harmless presentation changes such as trailing blank lines. Validate the complete structure and content before replacing it. Never infer permission to discard local instructions, tool restrictions, model choices or routing rules from a filename, description or matching subset. For a substantive edit with no lossless managed mapping, leave the originals in place and identify the exact conflict and recovery action.
4. Use the same decision in incoming package preview, apply preflight and rendering. Show affected paths, preserved edits and unresolved items through existing upgrade reporting. Revalidate changed files before mutation and retain containment, file identity, collision and retry protections. A blocked preflight leaves the installation unchanged. A completed retry must converge without duplicating local content.
5. Use the normal upgrade flow, including older installed runners. Explain how to resolve genuinely ambiguous files without deleting user work or requiring a special upgrade for recognized edits.
6. Before retiring a role, verify that the replacement preserves ownership and does not expand access. Apply the same check to an identical existing destination in preview, apply and retry. If ownership differs, permissions or applicable ACLs are weaker, or protection cannot be established, refuse and preserve both files for reconciliation. Checking access never authorizes changing a user's permissions.

## Scope

**In scope:** The migration owner implements recognition and preservation. The upgrade owner integrates the preflight and renderer. The documentation owner updates seed 160 and its local prompt. Reviewers inspect files and scratch results read-only. Cover the native paths from the migration registry, including any separately guarded legacy Codex skill. Retain existing project ownership exclusions.

**Review targets (repo-relative paths):**

- `.wavefoundry/framework/scripts/investigator_migration.py`
- `.wavefoundry/framework/scripts/render_agent_surfaces.py`
- `.wavefoundry/framework/scripts/upgrade_wavefoundry.py`
- `.wavefoundry/framework/scripts/upgrade_extensions.py`
- `.wavefoundry/framework/scripts/tests/test_investigator_migration.py`
- `.wavefoundry/framework/scripts/tests/test_upgrade_wavefoundry.py`
- `.wavefoundry/framework/scripts/tests/test_render_agent_surfaces.py`
- `.wavefoundry/framework/seeds/160-upgrade-wavefoundry.prompt.md`
- `docs/prompts/upgrade-wavefoundry.prompt.md`

**Out of scope:** No edits to downstream projects, project-owned AGENTS.md, unrelated hooks, permissions, live credentials, historical wave records or installed host settings. No blanket replacement, fuzzy ownership guesses, new dependencies, revived Guru aliases or separate upgrade commands.

## Acceptance Criteria

- [x] AC-1: Preview and apply accept reordered and spaced metadata and a rewritten role with no stock body lines. Compare the resulting Investigator role with expected bytes, including project owner, localized guidance, a GuruService contract path, fenced examples and CRLF. A fixture with equally named project text must retain it.
- [x] AC-2: The supported host matrix accepts harmless formatting variants that the baseline refused. A changed tool policy, unrecognized local instruction or ambiguous routing section cannot be silently discarded, activated or broadened. Check generated outputs and effective permissions.
- [x] AC-3: Duplicate or conflicting identities, misleading fenced headers, unsafe paths, unrelated skills and conflicting destinations fail before applying changes. Preview identifies the affected file and remedy. Compare before and after snapshots.
- [x] AC-4: A source or destination changed between preview and apply forces revalidation. An identical destination with different ownership, broader read, write or execute access, weaker ACLs or unverifiable protection blocks retirement and keeps both files. A safe interrupted retry converges once. Compare ownership, effective access, tool restrictions and contents again after a second render.
- [x] AC-5: A temporary project with the legacy installed runner exercises the incoming package through normal preview and upgrade. Verify the resulting role and host wiring, retained local guidance, unresolved reference reporting and absence of obsolete live entry points. Include a clean install and an already migrated project as controls.

## Tasks

- [x] Capture representative legacy variants and refusal controls in synthetic fixtures. Trace the migration registry and independent host guards.
- [x] Implement bounded recognition and narrow edits. Keep source verification and collision checks at publication.
- [x] Align preview, apply, rerender and ordinary upgrade guidance. Exercise a legacy consumer and the current runner on the same examples.
- [x] Verify conflicts and interrupted retries, compare file contents and permissions, and run focused and required checks.

## Agent Execution Graph

1. Establish the fixture matrix and ownership boundaries.
2. Implement role and native recognition under one migration owner. Integrate the incoming runner and guidance against that decision.
3. QA and security independently inspect the completed upgrade and refused controls before delivery.

## Serialization Points

Complete all preflight decisions before publication. Verify destination contents and unchanged source identity before retiring a source. Test interrupted retries before accepting the migration.

## Affected Architecture Docs

Check the upgrade and rendering flow in `docs/architecture/data-and-control-flow.md` and update the description of ownership checks. Retain the upgrade protocol and the existing MCP tool contract.

## AC Priority

| AC | Priority | Rationale |
| --- | --- | --- |
| AC-1 | required | Projects retain their edited role. |
| AC-2 | required | Harmless host differences pass safely. |
| AC-3 | required | False matches cannot destroy local work. |
| AC-4 | required | A retry cannot lose or duplicate instructions. |
| AC-5 | required | Verify the real downstream entry point. |

## Progress Log

| Date | Update | Evidence |
| --- | --- | --- |
| 2026-12-20 | All required delivery reviewers approved after focused independent replay. The repaired tree passed the full default suite on four workers. | wf-run:c2fe9ffed5ad4fb682b1361ee3965c90 ran 14,395 tests across 279 files with 37 skips. See Review Checkpoints for limits and prior failed attempts. |
| 2026-12-20 | Fixed the remaining example-boundary cases identified by independent replay. The scanner tracks list indentation, consumes closing delimiters within their enclosing blocks and excludes multiline code spans from prose rewrites. | 31 migration tests passed, including numbered and nested list callers and a literal containing a stock sentence. The disposable v1.59.0 preview with Role : guru passed with zero indeterminate findings and reported the live caller at line 14. A new release qualification is required for this revision. |
| 2026-12-20 | A second review found that list fences and indented literal comment markers could conceal conflicting declarations. Masked examples before checking live text. Legacy preview now defers only the specific metadata errors the selected package can normalize. | New indented, list and unrelated-lint controls passed in 31 focused tests. Stopped the superseded verification run after these findings. |
| 2026-12-20 | The post-repair suite ran all 14,391 tests but refused the run because I edited the active wave record during verification. Repeat against a fixed tree. | Refused run 123d7ddca1fb41ebbc3fdf168cde4b33 provides no green receipt. |
| 2026-12-20 | Repaired Markdown context handling, normalized malformed role identity spacing and limited POSIX creation modes. Kept the native Windows create mode after the simulated rename test detected a read-only attribute change. | 42 focused tests across both waves passed after repair, including 27 migration tests. Repeated the v1.59.0 preview matrix and private retry probes. A 0600 destination converged. Modes 0640 and 0666 left both files intact. |
| 2026-12-20 | Full docs lint passed. The combined framework run completed with 14,389 tests across 279 files and 37 skips on three workers. Both prior timeouts passed under the existing limit. | wf-run:5dd50025d25841a78a3af418775ce02f. Delivery review follows separately. |
| 2026-12-20 | The no-index v1.59.0 project passed ordinary preview. The old runner returned storage_restart_required. Its retained command for the same root and archive completed with exit 0. All six replacements were present and the legacy files absent. The unresolved wf-guru call remained project text and was reported at line 14. | Disposable v1.59.0.q7yp runner and v1.63.1.qbe8 test ZIP with working-tree framework files. The role kept Local Team, GuruService.md, CRLF and 0600. Fresh and repeat render controls passed separately. No downstream installation changed. |
| 2026-12-20 | Rehearsed the ordinary v1.59.0 runner with an incoming test ZIP. Initial incomplete fixtures failed docs checks. With the installed renderer and required project records the preview passed and surfaced the unresolved caller at investigator.md line 14. Rendering preserved CRLF, owner, path and mode 0600 and replaced all five host files. | A no-index install then hit a cached setup import and a stale index producer. The upgrade extension refreshes the missing setup API and uses the existing storage continuation when conversion encounters stale code. The import regression failed before the change and all 12 PostExtractStaleLeafRefreshTests passed after it. The separate old-index setup trials timed out before reaching the upgrade. |
| 2026-12-20 | The same preview accepted spaced, reordered and rewritten v1.59.0 roles and blank suffixes on stock skills. Modified tools and local skill instructions still blocked. Rerender and interrupted-move controls verified role bytes and access. | 25 migration tests passed, plus two workflow checks. On macOS a private 0600 original survived 0640 and 0666 retry copies. A real additional ACL also blocked preview and apply. A private equivalent converged. Windows descriptor controls are synthetic. |
| 2026-12-20 | Readback: Preserve local role bytes outside confirmed framework references. Accept presentation-only wrapper variation, show unresolved locations and refuse ambiguous ownership or access. | AC-1 through AC-5 cover normal preview and apply, repeat rendering and an interrupted move where the destination is more widely accessible. |
| 2026-12-20 | Ran check_investigator_surfaces on twelve isolated fixtures drawn from tag v1.59.0. Stock files and edited owner passed. Reordered fields, added spacing, a rewritten body and trailing blank lines failed. | Repeating with only fixture layout restored accepted the four formatting variants. Rewritten body, conflicting role, changed tools and added skill instructions still failed. Preview only. No downstream checkout or production code changed. |

## Decision Log

| Date | Decision | Reason | Alternatives |
| --- | --- | --- | --- |
| 2026-12-20 | Recognize project roles from independent identity fields and preserve unknown text. | Operator requested more automatic migration. Planner choice of anchors is provisional. The caller refused a rewritten body even after layout normalization. Reject the approach if an unrelated role can pass or local bytes change outside authorized spans. | More shipped hashes miss bespoke edits. A global rename corrupts examples and domain names. |
| 2026-12-20 | Require stronger evidence for disposable native files. | Planner default. The renderer replaces these files, so a false match could discard a restriction. Check preview parity against applied files and track unnecessary refusals in the next legacy upgrade rehearsal. | Treating every file named Guru as managed could widen tool access. Requiring exact bytes retains the observed formatting refusals. |

## Risks

| Risk | Mitigation |
| --- | --- |
| An unfamiliar downstream format still blocks. | Report the unmatched structure and a safe next action. Expand supported cases from sanitized examples. |
| Preview accepts a role but a later render erases its edits. | Compare files after the full upgrade and second render, including paths and permissions. |

## Session Handoff

See `docs/agents/session-handoff.md` for current session state.
