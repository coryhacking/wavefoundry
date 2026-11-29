# Add Spec To Wave

Owner: Engineering
Status: active
Last verified: 2026-11-29

Shortcut: **`Add spec to wave`** | Alias: **`Add change to wave`**

## Purpose

Admit a consolidated spec into the active wave. Admission is a hard stage gate — implementation must not begin until the change is admitted and **Prepare wave** has passed.

## Steps

1. Confirm the spec exists at `docs/plans/<spec-id>.md` or is already located at `docs/waves/<wave-id>/<spec-id>.md`, and that only one active copy exists.
2. Preview admission with `wf_add_spec(wave_id=..., spec_id=..., mode="dry_run")`. Check the destination and repeat with `mode="create"`. The tool preserves an existing `## Changes` roster. New stock waves use `## Specs`. Resolve competing visible roster headings before retrying.
3. Verify that the admitted spec is at `docs/waves/<wave-id>/<spec-id>.md` and that only one active copy exists.
4. Record product-owner review of the admission delta when the admitted work is a feature or otherwise shifts product behavior, UX, or acceptance expectations — or record `product-owner: N/A` with rationale for non-product admissions.
5. Note that the next **Prepare wave** must validate admitted-doc placement, reconcile the expanded admit set per `docs/contributing/agent-team-workflow.md`, and repair placement if drift somehow remains.

## Choose the small-change lane

Use ordinary review unless the operator explicitly selects the small-change lane for this admission. Pass their direction, the intended change in one sentence, and up to three exact repository-relative file paths in the optional `small_change` argument to `wf_add_spec`. Preview first. A single internal spec with a verifiable Git baseline can qualify. Check the tool response for the effective lane and reasons.

## After Admission

The change is admitted. Before implementation begins, **Prepare wave** must pass cleanly:
- Confirms readiness
- Confirms admitted specs are already wave-owned and repairs placement if needed
- Records AC priority
- Selects required review lanes
