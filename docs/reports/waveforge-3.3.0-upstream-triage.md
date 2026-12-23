# Waveforge 3.3.0 feedback and upstream delivery plan

Owner: Engineering
Status: active
Last verified: 2026-12-22

Fix seed lookup and Investigator installation first. A user can receive the wrong instructions, or finish installation without the role that the project tells the agent to use. Then address upgrade failures, evidence preservation and reliable release tests before expanding installation automation.

This is an internal assessment of the operator’s consolidated December 22 report. The operator controls distribution. Waveforge 3.3.0 uses upstream v1.64.2 (`649476e6`). We reviewed v1.64.3 (`7968ce8c`) and compared the framework changes between releases. The seeds and install templates did not change. The upgrade runner change concerns historical memory guidance.

**Evidence key.** A probe ran against upstream or a temporary fixture. Source review identifies a mechanism without confirming the operator’s run. Reported observations remain downstream evidence. No downstream checkout, full upgrade rehearsal, loaded test run or native platform qualification was part of this review. Script references below are relative to `.wavefoundry/framework/scripts/`.

## First delivery

1. [26p3b — Resolve complete framework seeds by number](../waves/26p3c%20reliable-installation-and-contract-identity/26p3b-bug%20resolve-complete-framework-seeds-by-number.md). In a controlled probe of `WaveIndex.get_seed("030")`, a reference in seed 012 won when that row came first. Swapping two rows changed the answer to 030. With no rows the disk fallback returned all 22,994 characters. The live MCP tool returned the right file but only 371 characters, ending at “Tasks:”. Seed 211 returned a 1,022-character preamble. Require exact identity and complete, bounded access to the installed source.
2. [26p3a — Create and verify Investigator](../waves/26p3c%20reliable-installation-and-contract-identity/26p3a-bug%20restore-investigator-discovery-across-installs-and-upgrades.md). One fresh install lacked the role. A second had the files but reportedly skipped native delegation. Phase 2 already requires MCP. Always install Investigator at 2.5, link it at 2.9 and verify it at required row 2.13.6. The row cannot be skipped. Test both reported cases. Use the full installed role definition independently of the lookup fix. Audit the files and recorded evidence separately. A live cited answer and an observed route establish what ran.
3. [26p39 — Give new behavior contracts permanent IDs](../waves/26p3c%20reliable-installation-and-contract-identity/26p39-doc%20clarify-behavior-contract-identity-and-traceability.md). New contracts use `<prefix>-contract <descriptive-slug>.md`. Existing pages keep their names, links and publication rules. Verify both conventions in the same project. Reviewer staffing and ADR naming remain separate concerns.

4. [26p3d — Provide the contract reviewer](../waves/26p3c%20reliable-installation-and-contract-identity/26p3d-enh%20provide-docs-contract-reviewer-when-required.md) where existing rules call for one. Preserve project reviewers and independent evidence.
5. [26p3e — Allocate ADR IDs directly](../waves/26p3c%20reliable-installation-and-contract-identity/26p3e-enh%20allocate-architecture-decision-ids.md) with the `--kind adr` command. The earlier version’s workaround below describes the baseline only.
6. [26p3f — Generate lifecycle prompts and the manifest](../waves/26p3c%20reliable-installation-and-contract-identity/26p3f-enh%20bootstrap-phase-two-prompts-and-manifest.md) during Phase 2 with safe retry and preserved project edits.

[Wave 26p3c](../waves/26p3c%20reliable-installation-and-contract-identity/wave.md) groups these six changes. Work can proceed independently except for shared MCP server, contract, vocabulary, renderer and test files. Give those files one integration owner and run both public lookups together. The historical vocabulary and prompt lookup findings in 26p3a are separate from the two reported fresh installs.

## Corrections before sending the draft

The findings below describe the pre-change baseline through v1.64.3. Wave 26p3c introduces `wf lifecycle-id --kind adr --slug sample-decision`. This previews a name without reserving it. Follow [Evaluate decision](../prompts/evaluate-decision.prompt.md) to publish the completed template and link the saved file in the index.

- **ADR command.** Upstream rejects both `--kind adr` and `--kind decision` with exit 2. The local [Evaluate decision prompt](../prompts/evaluate-decision.prompt.md) uses `wf lifecycle-id --kind doc --slug sample-decision`. The probe returned `26nbl-doc sample-decision`. Keep only its allocated prefix and use the [decision naming convention](../architecture/decisions/README.md), here `26nbl-adr sample-decision.md`. This is an illustration. Generate a fresh prefix for each new ADR. Ask seed 040 to explain both steps and test the configured vocabulary. Check Waveforge’s local CLI before stating a downstream kind.
- **Secrets.** The sentence ends after “the ledger holds”. The six findings belong to one run. Supply the missing ledger count or omit the comparison. Report the unresolved count separately without including secret values.
- **Index cost.** The normal upgrade requests indexing. The ordinary path supports incremental updates. The reported elapsed times do not establish that every run rebuilds everything.
- **CoreML.** Keep the observation explicitly scoped to v1.64.0. The timing comparison and silent fallback remain unverified on later versions. Narrow the blanket statement that every item was rechecked.
- **Gardener.** Narrow the supported example to a linked wave directory under a flat records layout. Linked repository roots and linked records roots have different handling.

## Next delivery groups

Priorities describe sequencing, not approvals. Each group needs its own acceptance evidence. Review the release gate tests alongside the first fixes so a timeout cannot obscure their results.

### Upgrade reliability

Rehearse the first three issues as a chain on a disposable direct upgrade with a customized prompt. Compare the project’s files before and after, including a retry following a failed docs gate.

| Finding and evidence | Proposed change and proof |
| --- | --- |
| Kept prompts. Source review of `render_agent_surfaces.py:5315–5345,6010–6035` found protection also skips registered regions. | Reconcile only valid framework-owned regions. Keep surrounding text byte-for-byte. Reject malformed markers. Replace internal function names in `wave_lint_lib/core_validators.py` with a tested public repair command. Verify `wf render-surfaces` and the retained resume instruction on the fixture. Resume alone skips rendering. |
| Retired prose. `review_policy_reconcile.py:216–249,392–441` refuses ambiguous text. The operator reported moving aside three prompts. | Recognize only proven historical text. Preserve genuine edits. For ambiguous cases, show the path, difference, backup and recovery options. Prove a failed preflight changes nothing and a repeat run converges. |
| Bridge ordering. `upgrade_bridge_bootstrap.py:568–605` swaps the framework before the preflight in `upgrade_extensions.py:491–550`. | On verified bridge runs, defer only diagnostics tied to specific files and regions that the planned render owns. Keep all other failures blocking. Require full post-render lint and a negative test with a finding that survives rendering. |
| Historical duplicate routing end marker. Current preflight refuses it in `render_agent_surfaces.py:5941–5957`. | Keep as history unless affected targets remain. Rehearse the exact duplicate in WARP and Copilot fixtures. Any proposed repair needs verified backup, exact ownership and refusal for ambiguous edits. |

### Review and release safeguards

| Finding and evidence | Proposed change and proof |
| --- | --- |
| Docs-contract review. `review_policy.py:195–199,538,1207–1213` can select the lane while the role remains project-enabled. The TechDocs fallback in seed 178 covers a narrower check. | Ship a role body for enabled projects. Verify policy selection and independent review through preparation, delivery and close on a real contract change. Keep an index alone from silently changing review policy. |
| Secrets. `wave_lint_lib/secrets_validators.py:2596–2605` counts one scan. Closure uses the ledger and coverage in `wf_server/server_impl.py:14984–15005,16012–16024`. | Keep existing seed 012 triage. Summarize current scan, ledger total, unresolved locations and incomplete coverage separately. Explain which conditions block the first close. Test a clean incremental scan with unresolved historical entries. |
| Test timeout. The operator reports 342 seconds alone and two 600-second timeouts under six-worker load. `run_tests.py:1459–1499` can show zero tests without a final summary. | Split `test_server_tools.py` by responsibility, preserve isolation and compare test inventories. Measure standalone and concurrent runs. Distinguish missing summaries from zero execution. Keep timeouts fatal to qualification. |
| Download ownership. `tests/test_model_download_deadline.py:476–482` lets the owner finish after five seconds during server reload. `setup_index.py:2938–2992` releases ownership on worker exit. | Hold the worker with an explicit release event through the assertion. Confirm the second writer is refused while held and succeeds after release. Keep the outer watchdog. Repeat under load before attributing a product race. |
| Evidence timestamps. A temporary `resolve_path_args` plus `_stampable_docs` probe excluded an ordinary capture but selected the same capture under a linked flat wave. No timestamp write was attempted. | Normalize both sides of the comparison in `docs_gardener.py:181–200` without broadening allowed paths. Exercise explicit paths and scans, linked and ordinary waves, unrelated evidence folders and out-of-root targets. Compare capture bytes before and after. |

### Phase 2 clarity and automation

| Finding and evidence | Proposed change and proof |
| --- | --- |
| Pending lint. Audit distinguishes some pending artifacts while the post-edit hook still runs incremental lint. | Explain expected gaps before Phase 2. Label only known future outputs as pending until their owning row. Give the public sync remedy for the missing bridge region. Show that an unrelated error still fails and final lint is strict. |
| Manual row 2.9 and manifest drift. `docs_gardener.default_manifest_payload` already derives the resolved records root. | Generate missing prompts and the manifest in one step, render, then lint. Document all generated entries in seed 100 from the same source. Test default and feature layouts, an interrupted run, missing registered regions and preserved local additions. |
| Gate and sandbox prompts. Seed 012 already assigns gate ownership at 2.1.5 and closure at 2.13.7. | Preview files, commands and likely restricted writes. Reuse explicitly scoped gate approval for uninterrupted work. Retain host decisions and recheck after interruptions or scope changes. Never promise one approval across hosts. |
| Bootstrap removal. Both operators reported refused deletion at 2.14. | Make deletion operator-owned. Print the exact project-specific command, wait for independently verified absence, then mark complete. Test refusal and resume without repeating prior rows. |
| TechDocs. Seed 178 requires authoring and audit. The log checks a catalog file. Operators reported 44 and 49 link findings. | Confirm catalog identity, owner and publication boundary first. Record a clean audit or an explicit list of pending pages and links with ownership. Distinguish pending from published. Retain the documented decline path. |
| Stale lane lists. Seed 050 describes manual factor guidance. | Render the applicable configured factors into owned sections of the root instructions and host mapping. Change one factor and verify both lists refresh without losing surrounding text. |
| External documentation. The operator reported about 140 references under a top-level `doc/`. | Extend the initial documentation inventory. Offer a migration preview with link impact and wait for authorization. Do not move documents during discovery. |

### Platform and rehearsal follow-ups

| Finding and evidence | Proposed change and proof |
| --- | --- |
| CoreML. `setup_index.py:2042–2119` has a separate probe from the cache-configured sessions in `accel_embedder.py`. | Compare sandboxed and ordinary runs on the same Apple Silicon machine, model and version. Record provider, sanitized reason and conversion destination. Test a project cache if supported. Otherwise explain likely temp-write denial and CPU fallback. |
| Windows ACL checks. `investigator_migration.py:454–483` relies on matching file identity information. | Expose one supported read-and-protect operation. Test permission changes on native Windows, including refusal before mutation. Keep downstream code independent of private stat assumptions. |
| Role parsing. `investigator_migration.py:258–307` locates the body before masking invisible lines. | Share a supported body parser with the migration. Test unmatched metadata backticks, code blocks, the three historical path lines and untouched local text. |
| Rehearsal indexing. `upgrade_wavefoundry.py:3177–3185,7328–7341` requests index work on the normal path. | Measure incremental work first. Consider an explicit disposable-rehearsal mode that reports indexing as skipped, preserves earlier failure codes and never certifies readiness or triggers success cleanup. |

Keep language-practice reviews, ADR extraction and contract authoring available as optional follow-up work through the existing planning process. Installing the framework should not silently create those project decisions.
