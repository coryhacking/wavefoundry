# Wavefoundry Install Log

Owner: operator
Status: in-progress
Schema version: 1.4
Initial MCP vocabulary: spec-tools-v1
Last verified: {{generated_at}}

This file is the **install state machine** for this project. Each row is a slug pointing at the canonical source for the step's full instructions — execute the source, verify the artifact exists, mark `[x]`, advance.

This is your project's **live log instance**, copied from `.wavefoundry/framework/install/install-log.template.md` on first install. The template is overwritten on framework upgrades; this file is NOT — your install progress is preserved.

## Row format

Each row is one of four kinds, distinguished by the parenthesized source:

- **Seed-driven:** `(seed-NNN)` — execute the named seed prompt; details live in `.wavefoundry/framework/seeds/NNN-*.prompt.md`
- **Script-driven:** `(script-name.py)` — run the named framework script
- **Verification:** `(verify)` — call the named tool/check; expected return shape follows `expects:`
- **Instruction:** `(instruction)` — operator/agent action with no on-disk artifact (e.g., restart the agent)

Mark only optional rows `[~]` when they do not apply. Rows 2.4.1 through 2.4.4 and 2.13.6 are required. Record Investigator evidence as directed in seed 012 before marking 2.13.6 complete.

For full schema (row format, trustworthy-invariant rule, parser semantics), see `docs/references/install-log-format.md` (created during Phase 2 step 2.4.1).

---

## Phase 1 — Harness (no MCP required)

After Phase 1 completes, you must restart your AI agent so the MCP server becomes available.

- [ ] 1.1 — Bootstrap harness: lifecycle-ID policy auto-provision + venv + framework deps + semantic indexes + `wf` dispatcher shim + host configs + MCP dry-run smoke test (setup_wavefoundry.py) — artifact: the platform renderer emits each enabled host's canonical MCP config and `python3 .wavefoundry/framework/scripts/server.py --dry-run` exits 0 from the repository root
- [ ] 1.2 — Verify lifecycle policy and workflow defaults provisioned by setup (verify) — expects: `docs/workflow-config.json` carries `lifecycle_id_policy.scheme_version` `"v2"` plus `wave_implement`, `wave_review`, `agent_memory`, `project_persona_generation`, `prompt_generation`, `factor_review_policy`, and `persona_review_policy`; rerun setup for missing default sections, and if only the lifecycle policy is absent run `wf upgrade --materialize-lifecycle-policy` (never hand-edit epoch/offset/scheme_version)
- [ ] 1.3 — STOP: instruct operator to restart agent for MCP availability (instruction)

## Phase 2 — Project discovery (MCP required)

After every step, call `wf_audit_install` — it reports expected missing artifacts from pending seed rows in `pending_lint`, blocks only on blocking lint errors or invalid checked-row artifacts, and returns the next unchecked row.

- [ ] 2.1 — Audit Phase 1 outputs (verify) — expects: `wf_audit_install(phase=1)` returns `{status: "phase_complete"}`; `pending_lint` may list expected absences while Phase 2 seed rows remain pending, and `lint_errors.errors` lists only blocking findings
- [ ] 2.1.5 — Request operator approval for guarded Phase 2 edits when applicable (instruction)
- [ ] 2.2 — Capture legacy baseline wave if applicable (seed-110 / conditional) — artifact: `docs/waves/00000 wave-zero-plans-and-specs/wave.md` (or mark `[~]` if no legacy corpora detected)
- [ ] 2.3 — Bootstrap evidence base (seed-030) — artifact: `docs/repo-profile.json`
- [ ] 2.4 — Create canonical docs structure and topical artifact homes (seed-040) — artifact: `docs/README.md`
- [ ] 2.4.1 — Provision the install-log format reference (seed-012) — artifact: `docs/references/install-log-format.md`
- [ ] 2.4.2 — Provision the scan-findings format reference (seed-012) — artifact: `docs/references/scan-findings-format.md`
- [ ] 2.4.3 — Provision the project scan policy (seed-012) — artifact: `docs/scan-rules.toml`
- [ ] 2.4.4 — Record the full secrets baseline (verify) — expects: `wf_audit_install()` supplies the baseline record for this log
- [ ] 2.5 — Generate Investigator and per-role agent docs including the three councils as specialists (seed-050) — artifact: `docs/agents/specialists/council-chair.md`
- [ ] 2.6 — Map architecture, boundaries, and integration contracts (seed-060) — artifact: `docs/ARCHITECTURE.md`
- [ ] 2.7 — Establish quality, reliability, security, performance posture (seed-070) — artifact: `docs/QUALITY_SCORE.md`
- [ ] 2.8 — Wire docs gate mechanics (seed-080 + seed-090) — artifact: `docs/contributing/build-and-verification.md`
- [ ] 2.9 — Generate repo-local prompt surface and link Investigate to the role (seed-100) — artifact: `docs/prompts/prompt-surface-manifest.json`
- [ ] 2.10 — Bootstrap wave artifacts (seed-110) — artifact: `docs/waves/README.md`
- [ ] 2.11 — Synthesize project-specific personas (seed-120) — artifact: `docs/agents/personas/README.md`
- [ ] 2.13 — Register drift and reindex expectations (seed-140) — artifact: drift entries in `docs/workflow-config.json`
- [ ] 2.13.5 — Generate the Backstage catalog and TechDocs baseline via Refresh TechDocs (seed-178) — artifact: `catalog-info.yaml`
- [ ] 2.13.6 — Verify Investigator (verify) — expects: one checked Investigator evidence record in this log
- [ ] 2.13.7 — Verify the install gates are closed (verify) — expects: `wf_gate_status()` reports the gates opened for this install closed
- [ ] 2.14 — Remove the consumed bootstrap file (instruction)
- [ ] 2.15 — Prepare the structured operator summary (instruction)

Row 2.14 removes the single-use `install-wavefoundry.md` from the project root. Row 2.13.5 runs **Refresh TechDocs** once the Phase 2 documentation targets exist; mark it `[~]` when its precondition is unmet or the operator declines TechDocs (a `[~]` row is not stat-checked; a `[x]` row must have `catalog-info.yaml` on disk). Row 2.15 prepares the operator handoff covering what was seeded (including the Backstage/TechDocs baseline and the **Refresh TechDocs** shortcut), workflow, commands, agents/personas, docs/gates, configuration, first-time-operator rules, and what the existing-documentation inventory found, kept, moved or skipped (see seed-012 step 2.15, which lists the eight summary topics). After preparing the summary, mark 2.15 `[x]`, call `wf_audit_install()`, require `{status: "complete"}`, and only then deliver the prepared summary.
