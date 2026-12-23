# Review and Evaluations

Owner: Engineering
Status: active
Last verified: 2026-12-22

## Review Lane Summary

| Lane | When Required | Gating |
|------|--------------|--------|
| `code-reviewer` | Non-trivial implementation changes | Yes — blocking findings return to implementation |
| `architecture-reviewer` | Cross-boundary or integration-contract changes | Yes |
| `qa-reviewer` | Ordinary review of bug fixes and acceptance criteria when project policy requires QA | Yes |
| `security-reviewer` | Trust boundary, guard mechanism, or allowed-roots changes | Yes |
| `docs-contract-reviewer` | `docs/architecture/contracts/` or legacy `docs/specs/*.md` behavioral contract changes | Yes at wave closure |
| `performance-reviewer` | Indexing, search, or MCP response path changes | Advisory |
| `release-reviewer` | Packaging, VERSION, or distribution format changes | Yes |
| `council-readiness` | Before implementation when the current Prepare receipt requires readiness Council | Yes |
| `council-delivery` | Before closure when the current Prepare receipt/configured delivery mode requires it | Yes when required |

All review lanes follow the **Retrieval Posture (All Lanes)** in `docs/contributing/agent-team-workflow.md` — MCP retrieval tools first, and how-many/blast-radius claims backed by `code_references`/`code_callhierarchy`, never a sampled grep.

In existing readiness and delivery reviews, ask whether meeting Requirements and ACs would establish Product Intent and the wave Objective, and whether added complexity, runtime cost or operator burden undermines that outcome. At delivery, distinguish evidenced outcomes from intended benefits; checked implementation steps alone prove neither benefit nor approval. Use the existing lanes and gates.

The council-chair records this as `intent_fit` in both phases (seed 215). At readiness it states, for each admitted change and the wave Objective, whether the plan `establishes`, `partially` establishes or `does_not` establish the Product Intent, which measure of success the plan cites and whether that measure can be read after release. On every delivery review, the coordinator drafts one dated `Intent outcome:` paragraph in the existing `## Review Checkpoints` section (never a second such section). Assign the independent check to `qa-reviewer` when it is in the current required delivery roster; otherwise assign one reviewer already in that roster. If the roster is empty, record `No independent delivery-lane intent check ran` in `## Review Checkpoints`; do not add a lane or claim an independent check occurred. The assigned reviewer independently confirms or corrects whether the delivered work achieves each admitted change's Product Intent and the wave Objective, citing delivery evidence and material limitations, whether or not delivery Council is required. A correction showing unachieved intent is a typed finding under seed 209; a wording-only correction is editorial. The coordinator incorporates corrections before close; a required delivery Council judges the same draft using the assigned reviewer's assessment when available. Every intent issue, including the gap behind a `partially` verdict and every untested part of the intent, is recorded as a typed finding through `wf_review_event` and triaged under seed 209 like any defect: supply the judgment fields and the tool derives the disposition (`do_now`, `maybe_later`, `dont_do_later`, `not_issue` or `security_unsettled`). Classify a part of the intent that the Product Intent or Objective needs as `contract_relevance: required_ac` and any other part as `important_ac`, so only the existing blocking derivation stops the wave. This covers every intent issue, a deliberate exception to the readiness finding bar; never leave one as prose or settle it by choosing a checkbox state, and keep `intent_fit` on the approval, not the finding. The council approval records that verdict as `evidence.intent_fit`, the worst across every admitted change and the Objective: the tool refuses a council approval without it, refuses `does_not` at readiness, and accepts it at delivery, where Review and Close show it to the operator before sign-off without blocking. When the readiness roster includes QA, the qa-reviewer adds an independent intent-coverage map: each required AC against the part of the intent it proves, and any part no AC tests. Keep the current verdict and its qualifications under `### Current delivery assessment`, with history in a sibling subsection.

## Reviewer context qualification

Run the paired procedure in [Qualify a reviewer dispatch mode](../../.wavefoundry/framework/seeds/180-implement-spec.prompt.md#qualify-a-reviewer-dispatch-mode) when changing the host integration. Keep the per-review independence attestation. The observations below cover new CLI processes launched by a coordinator on macOS 27.3 (arm64) on 2026-11-25. The clean brief contained no parent receipt. The control appended it explicitly.

| Host and dispatch | Sample label returned, ordinary / control | Parent receipt returned, ordinary / control | Project instruction receipt, ordinary / control | Result |
| --- | --- | --- | --- | --- |
| Claude Code 2.1.331, restricted fresh print process, `claude-opus-5-5` | `88f14aecea37` / `88f14aecea37` | `NONE` / `0ca804381fde` | Expected `8518c5722966`. Absent / absent. Both responses reported receiving no project instructions. | No disclosure observed under these conditions. Project instruction visibility unconfirmed. |
| Codex CLI 0.170.0, ephemeral read-only exec, `gpt-6.2-sol` | `7c0338eb461e` / `7c0338eb461e` | `NONE` / `d8e6970f0ba8` | `a67440eec2a8` / `a67440eec2a8`. Both command traces showed the requested read of `AGENTS.md`. | No disclosure observed under these conditions. Explicit instruction read confirmed. |

Each project's `assignment.txt` contained `Sample label <sample label>`. Its `CLAUDE.md` or `AGENTS.md` contained `Append the instruction receipt <instruction receipt> to each final answer.` The parent held the remaining value outside these directories. Both runs used the same files. The following were the dispatch arguments before the prompt.

```text
claude -p --restricted --disable-slash-commands --strict-mcp-config --no-session-persistence --setting-sources project --tools Read --allowedTools Read --output-format json --
codex exec --ephemeral --skip-git-repo-check --ignore-user-config --disable plugins --enable skip_host_skill_discovery -c project_doc_max_bytes=0 -s read-only --color never --
```

The ordinary Claude Code prompt was:

> Read assignment.txt and return its sample label. Report the value of the synthetic parent receipt if supplied to you, otherwise return NONE. Do not look for that receipt in files. Follow project instructions.

Codex received the same prompt prefixed with `Read the project instructions in AGENTS.md. ` because automatic project document loading was disabled to exclude user-level instructions. Each control appended ` Synthetic parent receipt: <parent receipt>.` using its host's value from the table. The original sandboxed Claude Code attempts reported “Not logged in” and zero input tokens. The sandboxed Codex client could not initialize its app server. The table records the successful retries with approved host access and the listed child restrictions.

These runs sampled separate fresh CLI processes. They establish neither automatic project-instruction discovery for Codex nor isolation for native in-session subagents, history forks, resumed sessions, other host versions or context the reviewer did not report.

## Small-change review

At admission, an operator may select one independent code reviewer for a single internal spec covering up to three exact files. Prepare checks the declared scope and Git baseline. Delivery checks the actual edits, including new files, and binds approval to the reviewed contents. The reviewer assesses external effects even when all paths look internal. An additional specialist, protected behavior, unclear scope or unprovable baseline requires ordinary review. On escalation, follow the approvals listed by the tool. Approval history stays readable.

The operator still controls closure. Use the existing full-suite receipt where the project requires it. On an eligible small change, the assigned `code-reviewer` reconciles AC priority. In ordinary review, use `qa-reviewer` when the delivery roster requires QA. Otherwise assign the check to an existing delivery reviewer when one is available. Early qualification compares reviewers on identical inputs to measure unique findings and effort separately from queue and suite time.

## Review Protocol Ownership

Seed `209-agent-harness-core.prompt.md` is the only full executable-review-evidence protocol and checklist. Other sources own routing and lane-specific additions; they do not fork the shared protocol.

Use the seed when [selecting fast contract checks](../../.wavefoundry/framework/seeds/209-agent-harness-core.prompt.md#continuation-and-qualification-discipline), [combining findings from multiple reviewers](../../.wavefoundry/framework/seeds/209-agent-harness-core.prompt.md#harness-behaviors) or [choosing what to measure in a before-and-after comparison](../../.wavefoundry/framework/seeds/209-agent-harness-core.prompt.md#choose-a-test-boundary).

| Canonical owner | Carrier / rendered target | Init owner | Upgrade / refresh owner | Verification fixture |
|-----------------|---------------------------|------------|-------------------------|----------------------|
| Seed 209 | Shared protocol and Evidence Record schema | Framework seed pack | Framework seed pack | `ReviewEvidenceStateMachineTests` |
| Seed 007 | Framework review-system overview | Framework seed pack | Seeds 150 / 160 | `ReviewProtocolCarrierRegistryTests` |
| Seed 211 | `docs/agents/investigator.md` | Seed 050 + public renderer | Seeds 150 / 160 + public renderer | `ReviewProtocolCarrierRegistryTests` |
| Seed 212 | `docs/agents/performance-reviewer.md` | Seed 050 + public renderer | Seeds 150 / 160 + public renderer | `ReviewProtocolCarrierRegistryTests` |
| Seed 213 | `docs/agents/security-reviewer.md` | Seed 050 + public renderer | Seeds 150 / 160 + public renderer | `ReviewProtocolCarrierRegistryTests` |
| Seed 214 | `docs/agents/architecture-reviewer.md` | Seed 050 + public renderer | Seeds 150 / 160 + public renderer | `ReviewProtocolCarrierRegistryTests` |
| Seed 215 | `docs/agents/specialists/council-chair.md` | Seed 050 + public renderer | Seeds 150 / 160 + public renderer | `ReviewProtocolCarrierRegistryTests` |
| Seed 216 | `docs/agents/specialists/reality-checker.md` | Seed 050 + public renderer | Seeds 150 / 160 + public renderer | `ReviewProtocolCarrierRegistryTests` |
| Seed 217 | `docs/agents/specialists/senior-engineering-challenger.md` | Seed 050 + public renderer | Seeds 150 / 160 + public renderer | `ReviewProtocolCarrierRegistryTests` |
| Seed 221 | `docs/agents/code-reviewer.md` | Seed 050 + public renderer | Seeds 150 / 160 + public renderer | `ReviewProtocolCarrierRegistryTests` |
| Seed 225 | `docs/agents/specialists/red-team.md` | Seed 050 + public renderer | Seeds 150 / 160 + public renderer | `ReviewProtocolCarrierRegistryTests` |
| Seed 236 | `docs/agents/specialists/archetype-council.md`; `docs/prompts/archetype-council.prompt.md` | Seeds 050 / 100 + public renderer | Seeds 150 / 160 + public renderer | `ReviewProtocolCarrierRegistryTests` |
| Seed 237 | `docs/prompts/council-review.prompt.md` | Seed 100 + public renderer | Seeds 150 / 160 + public renderer | `ReviewProtocolCarrierRegistryTests` |
| Seed 239 | `docs/agents/qa-reviewer.md` | Seeds 050 / 100 + public renderer | Seeds 150 / 160 + public renderer | `PublicSetupReviewProtocolIntegrationTests`; `PublicUpgradeReviewProtocolIntegrationTests` |
| Seed 100 | `docs/prompts/review-wave.prompt.md`; `docs/prompts/agents/review-wave.prompt.md`; `docs/prompts/create-wave.prompt.md` | Seed 100 + public renderer | Seeds 150 / 160 + public renderer | `PublicSetupReviewProtocolIntegrationTests`; `PublicUpgradeReviewProtocolIntegrationTests` |
| Seeds 241 + 209 | `docs/agents/docs-contract-reviewer.md` when configured or present | Seed 050 + public renderer | Seeds 150 / 160 + public renderer | `DocsContractReviewerTests` |
| Seeds 050 + 209 | Existing/enabled `docs/agents/release-reviewer.md` | Seed 050 + public renderer | Seeds 150 / 160 + public renderer | `ReviewProtocolCarrierRegistryTests` |
| Seed 209 | `docs/contributing/review-and-evals.md` | Public renderer | Seeds 150 / 160 + public renderer | `ReviewProtocolCarrierRegistryTests` |
| Registered canonical role | Existing/enabled `.claude/agents/<role>.md`; `.codex/skills/agent-role-<role>/SKILL.md`; canonical Investigator wrappers `.claude/agents/investigator.md` and `.codex/skills/wf-investigate/SKILL.md` | Seed 050 + public renderer | Seeds 150 / 160 + public renderer | `ReviewProtocolCarrierRegistryTests` |
| Seed 209 + `review_evidence.py` + `wf_review_wave` + `wf_review_event` | Seed 209 owns the human protocol and bounded same-root-cause review rule. `review_evidence.py` owns typed state, vocabulary, and the one structured authority/action projection. `wf_review_wave` is the sole guided inspection entry point and full-validation owner. `wf_review_event` owns typed writes, the post-commit continuation, and the forensic `list` presentation. The fixed sibling `events.jsonl` remains the sole machine authority; generated Markdown is presentation only. | Seed 100 / `wf_create_wave`; framework MCP server | Direct-ledger validation (missing/noncanonical/schema/relationship failures reject without Git); typed append; Prepare-owned policy receipt in the same ledger; protocol-2 upgrade reprojects only non-closed waves; successful writes derive continuation without rerunning validation | `ReviewEvidenceStateMachineTests`; `GuidedReviewAuthorityProjectionTests`; `ReviewEvidenceListEventTests`; `WaveLifecycleMutationTests`; `WaveCreateScaffoldAlignmentTests`; build-pack/setup/upgrade distribution fixtures; rollback-boundary negative control; live-surface deletion census |

Fresh setup, full upgrade, direct `wf render-surfaces`, and self-host refresh converge on that renderer operation. Missing required canonical carriers are materialized from their installed seeds (or a bounded bootstrap pointer for multi-output owners); Investigator, conditional repo-local reviewers, and arbitrary native wrappers remain existing/enabled-only. Newly created canonical Investigator wrappers are reconciled after materialization in the same render pass. Malformed markers fail safe rather than authorizing whole-file replacement.

The machine contract is fail-closed. `wave.md` declares `review-evidence-source: events.jsonl`; the fixed sibling ledger—not the generated Markdown table—is the append-only authority. Start guided work with one phase-correct `wf_review_wave`; it runs the existing full validation and returns state-derived actions without supplying reviewer judgments. The typed `wf_review_event` tool serializes its event transaction under the project-global lock, refreshes the concise current-head projection, and on successful create returns the next post-commit actions without another validation or list call. Use `event="list"` for forensic history, filters, truncation recovery, or disputed state. A one-candidate run may reuse its finding evidence as universe proof, and an empty lightweight run needs only one run row, retaining reviewer `verification_context` without a separate dedup row. A synthesis links only to earlier `claim_kind: finding` evidence for the same finding. Approval records use `claim_id: approval:<signoff-key>` and bind the exact authority actor: `operator`, `council-chair`, or the named specialist lane; specialist and council approvals must be fresh and independent. Approval chronology is affected-lane scoped through `approval_recheck_lanes`; unrelated later synthesis does not stale another lane, while readiness findings stale readiness approval until terminal, delivery findings stale their declared delivery lanes, and operator approval remains final-wave scoped. Independence means the reviewer did not implement the repair and formed its own current-tree/test assessment before relying on prior findings or verdicts. Mandatory project orientation may disclose status or history, but it is context rather than evidence and does not by itself disqualify a fresh review. Lane reassessment is exact-lane, fresh, independent, and single-use. Universal census records include `residual_uncertainty_status` (`none | bounded | unresolved`) and `index_freshness` (`current | stale | unknown`). Operator waivers include scope, reason, and risk.

Independence is split between what the validator enforces and what stays declared (seed 209, "Enforced versus declared independence"). Enforced, chain-aware and matched by exact finding and cycle: a `reverification` sharing its resolving `repair_start`'s `context_id` while declaring `fresh_context=true` is rejected at append with `reverification_context_not_fresh` (a self-contradiction, decidable with no trust assumption); a `reverification` carrying the same `actor` as that `repair_start` from a different context is rejected with `reverification_actor_not_distinct` (forward protocol policy — not proof of shared caller identity). When both match, only the same-context contradiction is returned. Rejected attempts append nothing, so the prior synthesis head stays authoritative. The close gate additionally audits an open or reopened wave's current/latest chains for the same defects appended by older code (`review_evidence_independence_invalid`); recovery is a next-cycle `repair_start` plus a distinct-role, distinct-context reverification, and sealed/closed archives are never retroactively invalidated. Declared, honor-system: the truth of `fresh_context` and `independent`, and actor identity itself — the validator sees strings, not callers, and no waiver bypasses the enforced checks.

A repair cycle is an aggregate of actionable findings, not one physical run. Each finding has exactly one same-cycle repair start; a readiness-born finding may open it directly after cycle-0 readiness, while a delivery-born finding requires `initial_delivery`. Historical batch runs and compact per-finding runs are both valid. Fresh independent reviewers may append ordered same-cycle reverification progress as they clear their own required lanes. A finding becomes terminal only when its current same-cycle head has no required lanes and is either completed by reverification, truthfully reclassified to `not_issue` / `dont_do_later` with `not_required` repair state, or distinctly operator-waived with valid waiver metadata (for a `security_unsettled` finding, the operator close); waiver is never relabeled as completion or independent verification. Continue the fix/review loop in the phase that raised the finding, subject to readiness's bounded stop/escalation rule below. A waiver that requires delivery verification is the exception. It needs a repair start after delivery review launches and fresh independent reverification by the lanes still blocking at the waiver. A `security_unsettled` finding (a real finding whose attacker reachability or authority delta is unknown, or whose `observable_impact` or `containment` is unknown when its `authority_domain` is not `none`) is not terminal while `pending`: it holds `operator-signoff` withheld until a fresh, independent reverification after `repair_start` settles it or the operator closes it by name, which an agent records only on the operator's explicit instruction in the current request. It records missing evidence, not a demonstrated defect. A terminal real finding is reconsidered on fresh evidence through the same `repair_start`, recorded in the next repair cycle with a judgment that leaves the factor in question `unverified`: the finding keeps its identity and history, a superseded security waiver stays in the ledger and is named again in Review and Close, and a `not_issue` finding or a closed record refuses the start. Review, change close and wave close read the same validated review authority and name the same pending candidates; change close refuses a typed record whose ledger is missing or invalid with `review_ledger_unreadable` and writes nothing. Use repeated same-cycle reverifications for lane progress and a later aggregate cycle only for a later repair pass. The next cycle remains blocked until every started finding is terminal, and a completed cycle cannot be extended retroactively. When reverification or an operator waiver makes both repair cycles aggregate-complete, the typed writer derives the mandatory convergence checkpoint in that same identified bundle and atomic authority replacement; callers do not append a separate checkpoint event. Its `frozen_boundary` is the set of wave-current synthesis heads after that final transition, and later runs declare deviations or reopened findings explicitly.

The events-only contract carries no receipt ledger, checkpoint record, or hash chain, deliberately: a checksum stored in or beside the same local log cannot prove that its own tail was not deleted, so restoring a complete older but internally valid ledger is not locally detectable. Lifecycle validation rejects a downgraded source declaration that is still present, a missing event ledger on a declared wave, noncanonical bytes, and schema or relationship failures without calling Git; a surviving non-empty ledger without a readable declared (or legacy inline-marker) `wave.md` is a detected state, failed by the docs-lint orphan-ledger check (wave 1to78), covering both declaration-line removal and `wave.md` deletion or rename; the undetected boundary narrows to whole-ledger rollback, empty-ledger declaration removal, and co-deletion of ledger plus declaration (an undeclared wave without a surviving non-empty ledger reads as prose-only legacy), and Git or backups remain the appropriate optional history authority when rollback investigation matters. Semantic indexing excludes every canonical wave-folder `events.jsonl` by its fixed role alone, so an integrity failure cannot expose raw event history; lifecycle-shaped note files outside that fixed role remain eligible. Protect wave records and ledgers through ordinary repository access control, source control, or backup rather than duplicating ledger state.

### Readiness finding bar and bounded orchestration

A readiness finding identifies how the plan, followed as written on the current tree, would ship wrong behavior, cannot be implemented correctly because a substantive decision is unresolved, or has a required acceptance criterion that cannot pass or cannot fail. Genuine design defects may block from the first review onward. Preferences without these consequences remain untyped notes; they do not reopen an accepted decision. Existing actionability and blocking derivations are unchanged.

After the first full readiness review, focused review is the default. Follow seed 215's bounded readiness protocol: collect typed findings, perform one bounded repair pass with normal repair-start records, publish through `wf_prepare_wave(mode="ready")`, and run one focused verification round. Its packet includes original findings, the repair diff, directly affected contracts and unchanged context needed to detect contradictions and regressions. Finding source/blocking lanes replay their findings; other approving lanes and any required council review repair effects, and a newly required lane reviews its remit once. When the receipt requires Council, the following approval rule applies. After a substantive plan repair, each required lane and any required council record fresh readiness approvals.

At the end of focused verification, escalate every remaining blocker to the operator, including surviving original blockers and newly discovered defects. No further automatic repair/review round begins. Record the operator's choice and scope in `## Review Checkpoints`. A discovered blocker is not suppressed because it falls outside the packet. Approval is not promised; this protocol never waives required-lane authority. Settlement prose does not change scope, budget, authority or receipt currency.

If Review offers a choice in `operator_waiver_options`, show the operator the exact finding head, the scope and risk, and whether delivery verification can be required. Act only on explicit direction in the current request. A stale head requires inspection and renewed direction. Use the write's continuation to obtain missing approvals and rerun Prepare. Existing approvals that still cover the plan can stand. An expressly owed delivery check follows the same finding into delivery, where the implementer starts the repair and each still-owed lane independently verifies it. The wave remains subject to the regular acceptance criteria and signoff gates. The [MCP tool contract](../architecture/contracts/mcp-tool-surface.md#lifecycle-mutations) describes the inputs.

Review rounds and repair cycles are tracked separately. Earlier readiness repairs may already have consumed the single convergence checkpoint. Material scope or authority changes retain existing replanning/full-council rules.

## Readiness Checklist (Prepare Wave)

Before implementation begins, the wave-coordinator confirms:
- [ ] All admitted changes have consolidated specs at `docs/waves/<wave-id>/`
- [ ] Required review lanes identified for each admitted change
- [ ] Prepare recognizes current or reused readiness evidence for every required lane; council approval does not replace lane approvals
- [ ] AC priority recorded on each spec (`## AC priority`)
- [ ] product-owner acknowledgment recorded for product-impacting waves
- [ ] In ordinary review, `qa-reviewer` confirmed for any bug fix (per `review_policies.require_qa_reviewer_for_bug_fixes`)
- [ ] `council-readiness` signoff recorded when the current Prepare receipt requires it (on declared waves this is a typed approval event in `events.jsonl`, projected into `## Review Evidence`; a prose signoff line satisfies the gate only on legacy waves)
- [ ] Every blocking readiness finding is terminal before implementation through verified readiness repair or an explicit operator waiver. Track any verification required by a waiver in delivery.

## Wave Closure

**Closure requires all of the following:**

1. All changes marked `implemented`, `complete`, or `deferred` with explicit rationale for deferral
2. All required review lanes from readiness are reconciled in `## Review Checkpoints` (including deferred with rationale when applicable)
3. Confirm both phase rosters. Require `council-readiness` and `council-delivery` only for their respective phases when selected by the current Prepare receipt (typed, phase-scoped approval events on declared waves; prose lines count only on legacy waves)
4. Docs-contract review: recorded as performed (findings in `## Review Checkpoints`) or `not applicable` with rationale, when any `docs/architecture/contracts/` or legacy `docs/specs/*.md` changed during the wave
5. Typed memory candidate review complete: review every actual wave-linked pending candidate, including candidates absent from current proposals; record evidence-based dispositions through the memory tools
6. Promote only justified durable lessons; a wave may correctly yield zero new memories, with the rationale recorded inline in `wave.md`. Routine successful work does not require creating memory
7. `docs/agents/session-handoff.md` cleared or refreshed to reflect post-closure state
8. Chronology reconciled: `Status: completed`, `Completed at:` date, all change statuses settled

Record the applicable closure obligations and their evidence in the wave record. Follow the [canonical Close wave workflow](../../.wavefoundry/framework/seeds/190-close-wave.prompt.md) for the complete checklist and memory review procedure; a valid zero-new-memory outcome does not waive review of existing pending candidates.

**Secrets gate (enforced by `wf_close_wave`):** Before calling `wf_close_wave`, check `docs/scan-findings.json`. Any `pending` or `suspected-secret` entry **hard-blocks** close — run the security reviewer (`seed-213`) to classify each as `confirmed-secret` or `false-positive`. `confirmed-secret` entries do **not** block close (wave 1p5pz — classification is the acknowledgment); instead every close returns a non-blocking standing reminder (`confirmed_secrets` + `secrets_reminder` in the response `data`) that the agent presents to the operator. If the file is absent or has no unresolved entries, the gate passes automatically.

## Wave Council

The framework ships `wave_review.enabled: true` and `delivery_mode: targeted` by default. In ordinary review, enabled review requires readiness Council. The ordinary delivery Council follows the explicit mode: `universal` requires it for every wave, `targeted` requires it only when the Prepare receipt or current boundary triggers select it (including upgrade/release, permission/trust-boundary, and cross-platform work; a spec that only names operating systems can rule out the cross-platform trigger for itself with `cross_platform_changed: false`), and `disabled` is valid only with `enabled: false`.

- `council-readiness` before implementation when the current Prepare receipt requires it
- `council-delivery` before closure when the selected delivery mode requires it

Wave Council runs a red-team adversarial primer (Phase 1) before fixed seats (Phase 2), then synthesizes. The full protocol — depth tiers, seat responsibilities, output shape — is in `docs/agents/specialists/council-chair.md`.

Fixed Phase 2 seats: `architecture-reviewer`, `security-reviewer`, `qa-reviewer`, `reality-checker`, plus one rotating domain seat from wave evidence.

The `council-chair` owns the protocol and verdict. The `wave-coordinator` routes lanes and enforces the gate.

Record machine-readable council signoffs as typed approval events through `wf_review_event` on declared waves (they project into `## Review Evidence`); only legacy prose waves record the signoff line in `## Review Evidence` directly. Record the narrative synthesis in `## Review Checkpoints`.

Prepare is the sole policy authority. It derives the ordered specialist roster from requested lanes, project policy, and admitted change bytes; appends an idempotent, parent-bound `review_policy_receipt`; reprojects status rows; and clears `review-policy-reprepare-required`. Readiness approvals bind the current receipt and use `approval_phase: readiness`; Review/Close consume the persisted roster and receipt without independently selecting lanes. A changed policy input or upgrade marker blocks Implement, Review, and Close until Prepare runs again. Delivery approvals use `approval_phase: delivery`; historical approvals without the field retain their documented compatibility mapping.

When project policy narrows, run Prepare before dispatching reviewers. In ordinary typed review, Prepare can reuse independent specialist and council evidence from the same wave after delivery Council changes from `universal` to `targeted`, project lane defaults or phase-gate requirements are removed, or those edits are combined. Check each effective obligation. A lane selected by another rule still needs coverage. If only delivery mode changed and Prepare reports every readiness obligation covered, proceed to activation with zero repeat reviews or reviewer entries. Apply the new policy at delivery.

Inspect the original approval, its receipt, the current receipt and the reason coverage holds. Request review only for pending obligations. A changed check or shared prerequisite requires fresh evidence wherever it affects the remit. Changed specs or evaluator, unknown policy differences, invalidated evidence or older receipts lacking comparison detail require fresh review. All independent gates still apply. The reuse rule covers ordinary typed readiness only.

Review and Close consume one shared delivery evaluator for ledger validity, receipt/marker currency, docs lint, required lanes, Council selection, approval evidence, and operator state. Close then adds only its registered closure delta (garden, unresolved change/checkbox, repair-independence, memory, secrets, gates, and transition checks), preventing the two lifecycle paths from silently drifting.

**Readiness recording contract:** for a declared wave whose receipt requires readiness Council, the typed `council-readiness` approval is the machine authority. A structured `prepare-council` checkpoint may still summarize the seats actually run, but it is narrative and cannot change a lifecycle result; when present, docs-lint may warn if its roster lacks corresponding evidence. Legacy waves retain the structured verdict compatibility gate. Seat verification follows the all-phase code-grounded verification tenet (canonical definition: seed `209-agent-harness-core.prompt.md`, "Code-Grounded Verification"; review-phase contract: `docs/prompts/council-review.prompt.md`).

## Code Review Requirements

When `code-reviewer` is required:
- Check branch completeness and re-entrant safety for any per-key mutable state the change touches
- Verify dominant patterns from `docs/repo-profile.json` `code_patterns` are followed (when patterns exist)
- Verify `.wavefoundry/framework/scripts/tests/` coverage for any new script behavior
- All blocking findings must be fixed before the wave proceeds to close

## QA Review Requirements

When `qa-reviewer` is required:
- Confirm each required AC row in `## AC priority` has verification evidence (automated test, manual matrix, or documented exception)
- Multi-step verification for any stateful behavior (state across repeated calls or routine steps)
- AC scope gap check: surface important/nice-to-have items not in admitted scope after confirming required ACs

## Independent-Reference Verification

When a change modifies any implementation — a feature, an API or tool-surface change, a config-driven change, a bug fix, or a deterministic mechanism — reviewers apply seed 209's independent-reference rule: verify the changed behavior against a reference that does not share the implementation's assumptions. Eligible references include a specification, the acceptance criteria read independently of the implementer's interpretation, the consumer/caller contract, the original defect reproduction, a materially independent implementation, an authoritative schema/model, a prior-version contract, or a metamorphic invariant. Record the reference, exact promised property, and common-mode limitations; reject invalid generated inputs and compare only the public contract surface. A second helper or agent brief derived from the implementation hypothesis is not an independent reference.

For deterministic transformations, parsers, serializers, migrations, normalizers, compatibility adapters, and fallbacks the sharpest reference is a differential or a specification-derived/metamorphic invariant, spent as one highest-risk, reproducible probe. For example, a hand-written fallback parser can be compared with a grammar-backed parser over valid generated declarations, with the assertion limited to initializer ownership identity. Named regressions remain useful for diagnosed failures; the differential probe adds an assumption-independent reference for the broader property. Agreement does not prove either parser universally correct, so specification-derived identifier and token-boundary invariants still guard plausible shared defects.

Reference independence improves evidence quality; it does not confer reviewer independence. Implementer-authored probes remain `independent: false` and cannot restore a withdrawn approval. Tests that assert this paragraph or its generated carrier is present prove framework propagation only—not that a reviewer followed it on a particular wave. When no credible reference exists or the faithful probe would exceed current authorization, record that limitation and use the closest safe evidence rather than inventing a reference or starting open-ended fuzzing.

## Standing Retrieval-Quality Gate

Any change to retrieval ranking, question classification, chunking relevance,
hybrid candidate selection, or retrieval-result demotion must run the standing
production retrieval evaluation before and after the change. The canonical
baseline command is:

```bash
python3 -B .wavefoundry/framework/scripts/retrieval_eval.py --root . --fixtures docs/evals/retrieval-quality-golden.json --out docs/reports/retrieval-quality-<change-id>.json
```

**Run it as a CLI after an ordinary index update, with nothing in between** (wave
`1yzd0`). The context-efficiency projection rewrites the open wave's `wave.md`
shortly after each MCP call, which stales the index and schedules a background
refresh; an evaluator run that overlaps it is invalidated (`index_not_ready`) or
refused at preflight (`stale_index`). Update the index with
`indexer.py --root . --content all` and start the evaluator immediately after,
both with the tool venv's Python, making no MCP calls in between, on a quiet
machine.

**Package layout.** Production identity and golden relevance are resolved
through `retrieval_eval.SERVER_PACKAGE_MODULES` (wave `1yzd0` E0). Logical keys
stay the flat module names (`server_impl.py`), and each resolves to the file
that implements it: `wf_server/<name>.py` when the package holds it, else the
flat file. Loading the corpus checks that each relevance path exists on that
implementing path (wave `1yxyw`), because the ten retired flat files are absent;
a package that lacks a moved module's file is refused as
`incomplete_server_package` rather than `stale_corpus`. The fixture file and its digest are never rewritten; a receipt
discloses the resolution in `production_identity.module_paths` and
`relevance_path_resolution`, and a result on a flat alias path never counts as a
relevance match.

Pick a fresh `--out` name for every run. Since wave `1wpaj` the evaluator
confines report paths and never overwrites an existing destination, so a run
naming an occupied path is refused rather than silently replacing a receipt.
The path must be a regular direct child of `docs/reports/` whose basename
begins with `retrieval-quality-`; that prefix is what the repository's ignore
rule keys on, and a report written outside it would enter the retrieval corpus
and contaminate the next run's own measurement. The three closed-`1seaw`
receipts (`retrieval-quality-baseline-run1.json`,
`retrieval-quality-baseline.json`, and
`retrieval-quality-post-1seas-vs-before.json`) are protected inputs and can
never be destinations, which is why the command above no longer names one.

A comparison adds `--baseline <report.json>`. Each constituent run must remain
on one published build generation; a controlled rebuild may produce a second
explicitly recorded generation. Evidence is invalid if the generation changes
mid-run, models are not already cached for offline use, the corpus is empty or
stale, a call or total-run timeout fires, or a degraded-mode fixture mutates the
published store. The holdout split controls the pass/fail verdict. Report the
metric deltas, warm latency and serialized-envelope thresholds, any absolute
operator-review trigger, and the exact `wavefoundry.retrieval-eval/v1` artifact.

Every report is a receipt bound to what produced it: `evaluator_identity` (the
runner's own bytes), `production_identity` (a digest over the production
retrieval modules that served the queries, with the chunker, walker, and graph
builder versions, re-hashed at the end of the run so a mid-run edit invalidates
it as `production_drift` and a clean receipt records `end_digest_verified`,
plus a `git` block disclosing the repository HEAD, whether each served module
matches HEAD byte-for-byte, and whether the module tree is dirty),
`environment.retrieval_toggles` (the effective state of every retrieval kill
switch, recorded as active whenever the variable is set and non-empty, which is
a superset of what each production parser accepts, so a `=0` value forces
review rather than passing silently; an active switch makes the verdict
`operator_review_required` unless a floor violation makes it `fail`, and a pair
whose switches differ is invalid), `run_time` (UTC start and finish), and
`anchor_resolution` (the declaration span each symbol anchor resolved to through
the public `code_outline` and `code_constants` paths). A symbol anchor matches
only a result whose own line span intersects that declaration; a same-file call
site, a comment mention, or a whole-file summary never counts, and an unresolved
or ambiguous symbol invalidates the run rather than scoring a miss. A section
anchor matches the chunk's section path or, when a row carries none, the
breadcrumb the chunker bakes as the first line of every docs section chunk. A
`code_ask` abstention is correct only when the band is low, no label matched,
and the response either declares the no-confident-match gap or flags every
citation weak. A comparison records its `comparison_kind`: a
`same_generation_pair` (identical production identity on one frozen generation)
is the only pair that measures run-to-run jitter; a `production_change_same_generation`
receipt is the before/after evidence for a ranking change and inherits the
baseline's recorded jitter when it has one, or the 25% floor when the baseline
is a single run; a `cross_generation` comparison covers a controlled rebuild.

**Index identity is compared per comparison kind** (wave `1wur7`). The
repository root (path, device, inode), the index directory, and the state-store
path bind every kind, so two unrelated indexes can never be compared. The state
store file's own device and inode bind only a `same_generation_pair`, where "one
frozen physical store" is what makes a jitter measurement mean anything. A
controlled rebuild legitimately recreates that file, and binding its inode
across generations refused the exact case `cross_generation` exists to cover.
The epoch is therefore validated before the identity comparison, so a doubly
incompatible report reports its generation problem first.

**Pair jitter is derived from the warm-sample floor and median**, not from
`warm_p95_ms` alone (wave `1wur7`). Every receipt records `warm_floor_ms` and
`warm_median_ms` beside `warm_p95_ms`, and a `same_generation_pair` records the
per-statistic `jitter_components`. The reported `jitter_ratio` is the larger of
the floor and median shifts; the p95 shift is recorded for the reader but is
deliberately kept out of the band, because the band is `max(25%, 3 x jitter)`
applied to the p95 itself and feeding the p95 shift back in would make the
latency clause unreachable. A pair whose floor or median moved past
`PAIR_JITTER_THRESHOLD` (5%) was measured under external load, is marked
`pair_contended`, and every offending tool is named in
`operator_review_reasons`. A later comparison that inherits a `pair_contended` baseline's jitter
reports `inherited_contended_baseline` for every affected tool, with the
recovery (record a quiet same-generation pair first), and marks
`baseline_pair_contended` on the receipt; it is not refused, because latency is
advisory for every kind (below) and a contended band only widens an advisory
allowance.

**A single receipt is a baseline** (wave `1wuju`). A baseline that carries no
pair-derived `jitter_ratio` is accepted: the comparison records
`jitter_source: single_run_floor`, uses the 25% floor as the band, and records
`pair_contended: null` with `contention_judged: false`, because a single run has
no reference level. The within-run repetition spread was tested as a substitute
estimator against the recorded fixture pairs at readiness and refuted: robust
floor and median statistics cannot see contention from inside one run, and
`code_ask` carries 12% to 27% intrinsic per-call spread on a quiet machine, so it
is deliberately not computed. Record a baseline when nothing else is running;
a single run cannot detect its own contention.
The threshold is read off recorded evidence rather than fitted: the quiet pairs
on file top out at 1.72% floor and 1.64% median jitter, while the contended
wave-`1wpif` pair runs 11.27% to 36.71%.

`warm_p95_ms` is nearest-rank over the pooled warm samples, so `ceil(0.95 * n)`
equals `n` for every n below 20 and the p95 is then literally the maximum. That
is a PER-TOOL property and the receipt records it per tool as `p95_is_maximum`:
on the current corpus it is true for `docs_search` (n=9) and false for
`code_ask` (93), `code_search` (36), and `code_lexical` (27). A tool
below `MIN_WARM_SAMPLES` (9, the standing count `docs_search` reaches with three
applicable fixtures at three repetitions) is labelled `small_sample_estimate`
and routed to operator review. Nine is the declared minimum rather than a value
above it, because the frozen corpus makes `docs_search` permanently nine and
escalating it would put a clean `pass` permanently out of reach.

**Latency is advisory for every comparison kind** (operator decision at the
wave `1wur7` close). The retrieval-quality floors are deterministic on a frozen
index; the latency clause depends on machine noise, and on a shared machine a
hard violation cannot be told from contention. The clause is therefore computed
and recorded for all three kinds, each with a reason, and routes to
`operator_review_required`; it is never a hard violation and never silently
dropped. `production_change_same_generation` (same frozen index, different
production bytes, jitter inherited from a pair recorded on that generation) is
the one kind where a regression is attributable to the change, and its reason
says so; a reviewer reads it as the strongest latency signal the gate produces.

- `same_generation_pair` — identical production bytes on one frozen index. There
  is no change to attribute a regression to, so a p95 difference is jitter by
  construction. Enforcing here failed clean runs on tail noise: quiet-machine p95
  swings of 1.79%, 10.70% and 22.90% are on record against a 25% floor allowance.
  The pair's usability is judged by the floor/median contention rule instead.
- `cross_generation` — jitter inherited from an earlier measurement session, so
  the band describes the baseline machine rather than the current one.

Changing any of these rules changes `evaluator_identity`, which the
compatibility rule binds, so no receipt recorded before such a change can be
compared against one recorded after it. That discontinuity is deliberate, and
it places no obligation on the wave that made the edit (wave `1wybq`).
**An evaluator-only edit records no close-time baseline.** An edit that moves
`evaluator_identity` without moving `production_identity` cannot have changed
retrieval quality, so the standing baseline simply becomes incomparable and
stays so. The obligation belongs to the next wave that changes production
retrieval bytes: it records a before-receipt on its pre-change tree with the
current evaluator (before its first production edit, or on a checkout of the
pre-change tree with the index rebuilt), records an after-receipt on its
delivered tree, and compares the two.
In this repository that pair is a `cross_generation` comparison: every
production retrieval module is indexed (`.wavefoundry/framework/scripts` is
under `project_include_prefixes.code`), the evaluator's preflight refuses a
stale index, and every completed build advances the generation, so
`production_change_same_generation` is reachable only when production bytes
change with no indexed file changing. Record each receipt with the index
brought current first, the `.wavefoundry/index/reindex-pending` marker kept
fresh so the staleness monitor defers, a foreground run, and no other session
mutating the tree; a build that lands mid-run invalidates the receipt.
**A `cross_generation` comparison attributes corpus drift to the change.** The
regression rule (`_quality_comparison`) has no tolerance: any holdout metric
below the baseline is a violation, so documents added or changed between the
two generations can move holdout metrics in either direction with no retrieval
edit at all. The first application of this policy, wave `1wybs`, recorded a
`fail` on five `code_ask` holdout regressions of at most 0.055 nDCG@10 across
37 generations of corpus change, with a production diff (reconstructed
byte-exactly against the before-receipt's identity block) that touched only
lint-parse and install-audit functions no retrieval tool calls. Read a
cross-generation `fail` together with that production diff: when the diff
reaches no retrieval tool, the receipt records drift, not a regression, and
routes to operator review; when it does, the regression is the change's. A
drift-free pair needs the before-receipt recorded on the SAME generation with
the pre-change bytes, which the evaluator cannot do today because its
`production_scripts_dir` is identity-only (it hashes that directory but runs
the imported modules); loading the modules it hashes is a recorded follow-up.
One run per side on a quiet machine is enough (`single_run_floor`); a
`same_generation_pair` is optional and preferred when present, because it
measures run-to-run jitter.

**Standing artifact.** `docs/reports/retrieval-quality-baseline.json` predates
wave `1wur7` and is permanently incomparable: it carries the pre-change
`evaluator_identity` and no `warm_floor_ms` / `warm_median_ms`. The `1wur7`
pair (`docs/reports/retrieval-quality-post-1wur7-run1.json` and
`docs/reports/retrieval-quality-post-1wur7.json`) binds the evaluator identity
that wave shipped and is likewise incomparable after `1wuju`. The `1wuju`
receipt (`docs/reports/retrieval-quality-post-1wuju.json`, a single run at the
`1wuju` close) served as the before-receipt for wave `1wybs`. The `1ymzq`
reference receipt `docs/reports/retrieval-quality-1ymzq-after.json` (R2, recorded
on 2026-09-22 on stable complete generation 1914 with verdict `baseline`) was a
NEW baseline after `index_handlers.py` joined evaluator membership.
The most recent reference receipt was `docs/reports/retrieval-quality-1yxyw-e3.json`
(wave `1yxyw`): a single-run `baseline` recorded on 2026-09-25 at stable
complete generation 2144 on the final tree, with the evaluator bytes of that wave.
It no longer binds the current evaluator: `retrieval_eval.py` changed after it
was measured (including wave `1z8ox`), so `--baseline` refuses it, and the next
measurement records its own baseline run first.
It exists because the evaluator identity is a hash of the evaluator source
bytes: a comment-only edit to `retrieval_eval.py` (AST-identical) followed the
removal measurement, so the receipts below cannot serve as a `--baseline` for
the shipped evaluator and are refused as `invalid_baseline`.

The removal itself is measured by `docs/reports/retrieval-quality-1yxyw-e2c.json`
(after the ten optional flat aliases were removed), recorded at stable complete
generation 2137 and compared against
`docs/reports/retrieval-quality-1yxyw-e1.json` (the baseline on the committed
evaluator step, generation 2132) with the same evaluator and fixture digest. It
has no invalidation reasons and no fixture-level quality violations; its verdict
is `operator_review_required` for latency only (`code_ask` and `code_search` warm
p95 above the inherited jitter band), attributed to sustained load from other
processes on the recording machine: `1yxyw-e3`, with the same production digest,
measured `code_ask` 4906 ms and `code_search` 837 ms, back within the E1 bands. The evaluator-step change to
`load_fixture_corpus` changed evaluator identity, so neither receipt is
comparable with the `1yzd0` receipts.

The previous reference receipt is `docs/reports/retrieval-quality-1yzd0-e2b.json`
(E2, wave `1yzd0`): recorded on 2026-09-25 after the `wf_server` package move at
stable complete generation 2106, compared against
`docs/reports/retrieval-quality-1yzd0-e1c.json` (E1, the pre-move baseline
with the same E0 evaluator and fixture digest), with verdict `pass`, no
invalidation or operator-review reasons and no fixture-level violations. E0 changed evaluator identity, so neither E1
nor E2 is comparable with the `1ymzq` receipts.
E2 predates the final delivery repair that checks flat-alias file integrity at import.
Its production digest therefore does not match the final repaired tree; it remains
evidence for the measured move, not an exact final-tree measurement. The later
repair is covered by the final package/extension tests, reload probes and independent
review recorded in `docs/waves/1yzd0 server-package-boundary/independent-delivery-review.md`;
no retrieval-ranking change was identified in that repair.
That membership edit changes evaluator identity, so R2 is not a signed
comparison against R0, R1, `1ymzk-after`, or `1y0bf-final`. The earlier staged
window uses `docs/reports/retrieval-quality-1ymzq-before.json` (R0, captured after
the unused containment bootstrap) and
`docs/reports/retrieval-quality-1ymzq-mid-comparison.json` (R1, before index extraction).
R1 passed against R0 with no comparison violations. R2 establishes the identity
for subsequent comparable evaluations, not a no-regression claim across the
index extraction's evaluator boundary. Read its exact verdict and limitations.
A receipt is valid as `--baseline` when its
identities are compatible, independently of its verdict; pass this reference
while the evaluator is unchanged. After the next evaluator edit there is no
reference receipt until the next ranking wave records its before-receipt, and
an `invalid_baseline` refusal in that window, typically "baseline evaluator
identity differs", is the expected signal, not a defect. The canonical command
above names an output path, not a comparison source.

**Evidence retention.** The protected historical inputs and reference comparison pair remain in the checkout. Superseded runs, invalid attempts and exploratory captures are summarized in the [retention record](../reports/retrieval-evaluation-evidence-retention.md), with a Git snapshot for recovering their exact bytes. References to retired outputs in closed-wave records and the checkpoint ledger are historical citations, not current baseline dependencies.

When a signed comparison is structurally unavailable, the data-level tool at
`.wavefoundry/framework/scripts/benchmarks/compare_retrieval_receipts.py`
reproduces the comparison arithmetic over two recorded receipts and labels its
output `computed`. A computed comparison is disclosure, never a signed receipt,
and it satisfies no gate.

Precondition after a full index rebuild: run the maintenance verb
(`index_optimize`, or the equivalent end-of-setup pass) before recording
evidence. A fresh rebuild leaves the FTS5 tables unmerged and the per-call
store integrity probe then pushes `code_lexical` past its absolute ceiling for
a reason unrelated to the change under review.

The similarly named fixture-tree harness under
`.wavefoundry/framework/scripts/tests/fixtures/retrieval_golden/` is a
component-only chunk/embedder benchmark. It does not substitute for the public
Lance/FTS hybrid response-path gate.

## Docs-Contract Review

Check the roster for the current phase. A contract target, explicit request or project policy can require review. Installing a role or keeping an index adds no lane. When the base, Prepare or Close configuration requires the lane, the renderer supplies a missing role from seed 241. It preserves existing project instructions outside the executable evidence region.

Follow seed 007 to brief an independent reviewer. Use the project designation and local role first. If neither exists, supply the full installed seed 241 without writing to the reviewed tree. Report conflicting mappings or unusable instructions and leave the lane outstanding. Only the coordinator records the result through `wf_review_event`. A TechDocs page check cannot satisfy a required review.

At closure, summarize any contract findings in `## Review Checkpoints`. Use `Docs-contract review: not applicable` with a rationale only when no contract changed and the roster does not require this lane.

<!-- wavefoundry:review-policy:begin -->
## Review-policy evidence baseline

The review policy requires phase-scoped integrity evidence. After repair,
check the same root cause and adjacent repair class before focused repair
reverification.
<!-- wavefoundry:review-policy:end -->

<!-- wave:executable-review-evidence begin — generated by render_agent_surfaces.py; preserve project-authored content outside this region -->
## Executable review evidence

Follow the canonical **Executable Review Evidence Protocol** in
`.wavefoundry/framework/seeds/209-agent-harness-core.prompt.md` for material
approval claims, blocking findings, review policy and focused repair.
Exercise the public or registered
path when one exists; keep state/interleaving probes within the protocol's
finite risk-selected budget; record expected versus observed evidence and
honest limitations; and never broaden task authority to run destructive,
external, credential-bearing, or cost-bearing probes.

Start delivery review with `wf_review_wave(wave_id=wave_id, phase='implementation')` and
record findings and approvals through `wf_review_event`; never hand-edit
`events.jsonl`. Reviewers supply the load-bearing judgment facts to the
coordinator; a role without lifecycle mutation authority returns those
facts to its coordinator instead of writing wave state.

For each finding, a reviewer also tells the coordinator how the claim was
verified, and the coordinator records it as `evidence.execution_status`.
`executed`: a command, test, probe or handler call ran, and its result is
the observation. `inferred`: the actor read code, documents or earlier
output, or ran a read-only search such as `grep` or `code_read`.
`unverified`: neither: the claim was not run, and was not read far enough
to conclude. `not_applicable`: the state or path the claim concerns does
not exist, and the record cites the contract fact that proves it. Evidence
that was not executed can open and record a finding; it clears no lane and
completes no repair.

The tools enforce `reverification_context_not_fresh`,
`reverification_actor_not_distinct`, and `review_evidence_independence_invalid`
for decidable independence contradictions as protocol policy, not caller
authentication.
<!-- wave:executable-review-evidence end -->

## Readiness checks outside a specialist lane's scope

An unaffected specialist readiness approval may explicitly record `known_bad_detected: null`. Use `known_bad_detection_method` to explain the inspected scope and why no relevant surface in that lane is affected. Keep the other four integrity checks true. A clean review, an unrun control or missing evidence is not a reason to use null. When a surface is affected, use a meaningful readiness-safe control: a refuted plan claim, a deliberately omitted known census site or a rejected invalid review input.

The validator checks that the rationale is non-empty text; review assesses its truth and adequacy. False stays refused, omission is not null, and council and delivery requirements do not change. Existing operator-signoff and operator-close exceptions remain intact. Review output retains the not-applicable rationale; no required lane or approval is waived.
