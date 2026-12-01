# Engineering principles by situation

Owner: Engineering
Status: active
Last verified: 2026-12-01

Start with the decision in front of you. Read the matching source when it could change what you do or what you verify. A routine change with a clear path can proceed directly. When a principle changes a consequential choice, record the choice and observed result in the existing progress or review record. If the source is unavailable, say which claim remains unverified.

## Design and ownership

| Situation | Decision and check |
| --- | --- |
| [Two components claim the same fact](../../.wavefoundry/framework/seeds/214-architecture-reviewer.prompt.md#compare-contested-ownership) | Trace the caller and competing writers through the same workload before choosing ownership. |
| [A representation permits conflicting facts](../../.wavefoundry/framework/seeds/214-architecture-reviewer.prompt.md#compare-contested-ownership) | Name the authoritative owner. Use the project’s data and type conventions to make an observed invalid state harder to represent. |
| [Two designs could affect a caller differently](../../.wavefoundry/framework/seeds/170-plan-spec.prompt.md) | State the observation that would change the recommendation, then exercise both with the same caller. Keep routine changes short. |
| [A new requirement invalidates a lasting decision](engineering-design-change.md) | Revisit the failed assumption and the real alternative in the existing decision process. Keep unrelated redesign separate. |
| [Parallel workers compete to write](../../.wavefoundry/framework/seeds/214-architecture-reviewer.prompt.md#compare-contested-ownership) | Separate independently owned outputs first. Give a genuinely shared invariant one atomic decision. |
| [Input is being converted to a domain value](../../.wavefoundry/framework/seeds/180-implement-spec.prompt.md#write-comments-for-the-next-maintainer) | Validate at the source boundary, then choose a representation that rules out a concrete invalid state. Test that state. |

## Implementation and maintenance

| Situation | Decision and check |
| --- | --- |
| [A proposal adds an abstraction](../../.wavefoundry/framework/seeds/221-code-reviewer.prompt.md#maintainability--dead-code) | Try the smallest change that meets the requirement and examine its callers before adding another layer. |
| [A change has dependent steps](../../.wavefoundry/framework/seeds/180-implement-spec.prompt.md#host-neutral-orchestration) | Order units by dependency and give each an observable finish condition before handing it on. |
| [New behavior seems to require more machinery](../../.wavefoundry/framework/seeds/221-code-reviewer.prompt.md#maintainability--dead-code) | Look for an obsolete path the scoped change can simplify. Establish its callers and preserve unrelated work. |
| [Readers must reconstruct routine behavior](../../.wavefoundry/framework/seeds/180-implement-spec.prompt.md#write-comments-for-the-next-maintainer) | Use names and local structure to express the steps. Preserve the reason for a consequential constraint. |
| [An old interface appears unused](../../.wavefoundry/framework/seeds/239-qa-reviewer.prompt.md#check-compatibility-at-the-consumer) | Migrate internal callers first. Check released consumers before removing a promised public contract. |
| [A reviewer will repeat a difficult check](engineering-reusable-checks.md) | Keep the smallest reusable probe with discriminating inputs. A one-off observation can stay in the progress record. |

## Failure and recovery

| Situation | Decision and check |
| --- | --- |
| [Repair attempts leave the same symptom](../../.wavefoundry/framework/seeds/180-implement-spec.prompt.md) | Before the next dependent edit, name the common premise and falsifier. Probe the input the consumer actually used. |
| [An operation may restart after a durable write](engineering-safe-retry.md) | Interrupt on either side, retry the same logical request, then submit a distinct one. Count durable effects and inspect what callers see. |
| [External input crosses a trust boundary](../../.wavefoundry/framework/seeds/221-code-reviewer.prompt.md#failure-path-and-boundary-correctness) | Send valid and malformed input through the public intake. Check the caller’s result and that rejection left state intact. For a protected operation, also [check the grant](../../.wavefoundry/framework/seeds/213-security-reviewer.prompt.md#check-authority-at-the-protected-operation) with well-formed requests inside and outside its scope. |
| [The same invalid state keeps appearing](../../.wavefoundry/framework/seeds/209-agent-harness-core.prompt.md#recover-the-current-decision) | Find its source and decide where prevention belongs. Verify the fix through the original failure. |
| [A deterministic mistake recurs](../../.wavefoundry/framework/seeds/209-agent-harness-core.prompt.md#recover-the-current-decision) | Locate the owner and exercise a check with the recurrence and a valid control. |
| [A decision is pending](../../.wavefoundry/framework/seeds/180-implement-spec.prompt.md#while-an-operator-decision-is-pending) | Ask once and continue independent authorized work. Respect the hold and reconcile ownership before dispatch. |

## Evidence and handoff

| Situation | Decision and check |
| --- | --- |
| [A new user must install or recover](engineering-first-use.md) | Start in the user’s actual starting state and verify the action they can take after the instructions. |
| [An operation reports intermediate success](../../.wavefoundry/framework/seeds/214-architecture-reviewer.prompt.md#check-an-operation-that-can-resume) | Define the completion condition the caller relies on. Check the durable outcome and meaningful intermediate states. |
| [A test exercises only an implementation detail](../../.wavefoundry/framework/seeds/209-agent-harness-core.prompt.md#choose-a-test-boundary) | Choose a check at the observable boundary. Use a structural check when the structure itself is the contract. |
| [A result must support a delivery claim](../../.wavefoundry/framework/seeds/209-agent-harness-core.prompt.md#choose-a-test-boundary) | Use the supported entry point and verify the observable result. Identify platforms or paths left untested. |
| [A workflow appears faster](../../.wavefoundry/framework/seeds/212-performance-reviewer.prompt.md#compare-two-workflow-variants) | Compare completed work, measured costs and variation before reporting a gain. Label estimates. |
| [A worker would need the whole discussion](../../.wavefoundry/framework/seeds/209-agent-harness-core.prompt.md#briefing-packet) | Give it the task, authority, relevant source and expected evidence. Include coordination cost when comparing approaches. |
