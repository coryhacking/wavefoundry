# Check the actual consumer of a change

Spec ID: `24v4b-enh verify-affected-consumers`
Spec Status: `implemented`
Owner: Engineering
Status: implemented
Last verified: 2026-11-30
Wave: `24v4a consumer-impact-review`

## Rationale

A valid ZIP can still break an older extractor. Current graph edges locate in-tree consumers, while released clients and artifact contracts may be absent.

## Product Intent

QA and code reviewers identify the affected consumer and produce evidence that distinguishes a compatible change from an incompatible one. AC-1, AC-2 and AC-4 test this outcome. The comparison advances Horizon 4 of the project roadmap. [Arc and sequencing](../../arcs/24ts1%20evidence-led-autonomy/24ts1-arc%20evidence-led-autonomy.md)

### Intent behind the upstream guidance

**Find the breakage a caller list misses.** Blast-radius asks which one or two facts make a small change safe and pushes the reviewer to establish them by running the consumer. A dependency graph makes candidate discovery cheaper. It cannot describe every released client, generated interface or behavior behind a dynamic boundary. Keeping the verification map current matters because the wrong consumer can still produce a green test. [blast-radius](https://github.com/cursor/plugins/blob/eb55343ae3a4756eb49fee9367d1e870992414b4/pstack/skills/blast-radius/SKILL.md) · [create-verification-skill](https://github.com/cursor/plugins/blob/eb55343ae3a4756eb49fee9367d1e870992414b4/pstack/skills/create-verification-skill/SKILL.md) · [maintain-verification-skill](https://github.com/cursor/plugins/blob/eb55343ae3a4756eb49fee9367d1e870992414b4/pstack/skills/maintain-verification-skill/SKILL.md)

For each material safety claim, identify the consumer, the assumption and the strongest available evidence. Reuse one observation across lanes. In the archive fixture, compare what each extractor actually installs. An impressive graph report or a successful archive open leaves compatibility unproven.

## Requirements

1. Ship graph-assisted blast-radius review. Ask Guru for likely in-tree consumers via code_impact(symbol=...), confirm a consequential caller from source, identify released or artifact consumers absent from the graph, and exercise the relevant public boundary. Record evidence and gaps in existing review records. Use the [component inventory](../../arcs/24ts1%20evidence-led-autonomy/pstack-tools.md) for individual dispositions and exclusions.
2. Verify the shipped workflow using the following acceptance case. An indexed direct caller and a released extractor exercised against both valid and incompatible layouts, plus a stale or empty graph result.
3. Use entry-point observations for behavior, fixture provenance for accuracy, and explicit limits for platform, visual or formal evidence. Use matched inputs and budget when comparing revisions. Record observed results and remaining limits.

### First comparison

Give QA a current indexed caller and the tagged 1.57.0 extractor with two anonymous archive layouts. Use a one-hop symbol impact query to nominate the in-tree caller and verify its source. Exercise the extractor in separate disposable targets and inspect installed paths. Keep fixture expectations with the scorer. An empty or stale graph and a green test that never invokes the extractor are coverage controls.

## Scope

The owned behavior is the existing QA reviewer and Guru workflow. Implement the capability in its canonical owner and reconcile the installed operating surface. Preserve other project-owned text and use existing evidence records. External integrations, new mandatory gates, automatic commits and publication are excluded. Each inventory entry has one primary wave for disposition.

## Acceptance Criteria

- [x] AC-1: The reviewer finds and checks the indexed caller, rejects the incompatible archive and accepts the valid control using the released consumer.
- [x] AC-2: A missing graph edge or unavailable platform leaves an explicit coverage gap or a corroborating source. The verdict distinguishes inference from execution.
- [x] AC-3: A reviewer can locate the required behavior in the shipped Review wave workflow and reproduce AC-1, AC-2 and AC-4 through its ordinary entry point. Trace the review brief to the existing Guru and QA roles. Exercise both the populated-graph path and stale or empty graph fallback through the installed review workflow. Existing guidance satisfies this criterion only when source, installed instructions and execution evidence establish the full capability.

- [x] AC-4: The review names the load-bearing compatibility assumption and links a consumer observation that distinguishes the two layouts. It labels any remaining inferred claim; graph reachability or file-open success alone fails.

## Tasks

- [x] Map the assigned inventory rows to the existing owner and check the shipped entry point for gaps.
- [x] Freeze the acceptance cases, expected observations and valid controls; record current behavior.
- [x] Implement the missing behavior in the canonical source and reconcile the installed instructions. Trace the review brief to the existing Guru and QA roles. Exercise both the populated-graph path and stale or empty graph fallback through the installed review workflow.
- [x] Exercise the shipped path, retain actual results and identify unverified conditions. For behavior already present, cite the source and repeatable verification.

## Agent Execution Graph

QA freezes the controls. The workflow owner traces current coverage and fills the gaps. An independent reviewer exercises the resulting Review wave path and checks the evidence against the acceptance criteria.

## Serialization Points

- `.wavefoundry/framework/seeds/239-qa-reviewer.prompt.md`, `docs/prompts/review-wave.prompt.md`, `.wavefoundry/framework/seeds/211-guru.prompt.md`, `.wavefoundry/framework/install/lifecycle-prompts/review-wave.prompt.md`

Coordinate edits to shared reviewer instructions with the other waves in this arc. Refresh the baseline on the revision entering implementation.

## Affected Architecture Docs

Consult [testing architecture](../../architecture/testing-architecture.md) for the distinction between feature evidence and release qualification. Update the relevant contract when the delivered behavior changes it.

## AC Priority

| AC | Priority | Rationale |
| --- | --- | --- |
| AC-1 | required | Establishes the benefit. |
| AC-2 | required | Detects a harmful shortcut. |
| AC-3 | required | Establishes delivery through the shipped entry point. |
| AC-4 | required | Distinguishes the intended benefit from superficial compliance. |

## Progress Log

| Date | Update | Evidence |
| --- | --- | --- |
| 2026-11-30 | Planned. Execution evidence is pending. | Arc component inventory |
| 2026-11-30 | Readback: trace a candidate consumer from the graph to its source, then exercise the released consumer on both archive layouts and inspect the installed result. Keep gaps from stale data or unavailable execution explicit. Update the existing Guru, QA and Review wave guidance. | Admitted scope and review checkpoints. |
| 2026-11-30 | Independent reviewers rejected the wrapped archive and accepted the valid archive through the released extractor. An unavailable graph left wider caller coverage open. The populated graph located the caller. Twenty carrier tests passed, and the fresh renderer installed the review prompt and QA role. | See [comparison evidence](evidence/result.md). |

## Decision Log

| Date | Decision | Reason | Alternatives |
| --- | --- | --- | --- |
| 2026-11-30 | Use existing graph impact and source retrieval to select the consumer, then exercise its supported entry point. | Planner default based on the operator’s direction to adapt existing skills and protect engineering quality. | Treating graph edges as proof misses artifact consumers. A broad suite alone can pass without reaching the failing interface. |

| 2026-11-30 | Deliver the capability through the existing workflow and use the trial as acceptance evidence. | Operator requested replanning around implementation. | A successful one-off agent response cannot establish shipped coverage. |

## Risks

A small fixture may reward a rehearsed answer. Judge the observed behavior and include a valid control. Retain inconclusive outcomes and limit claims to exercised cases.

## Session Handoff

Start with the assigned rows in the arc inventory and the existing QA reviewer and Guru workflow.
