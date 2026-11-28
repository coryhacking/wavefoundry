# Add Spec To Wave

Owner: Engineering
Status: active
Last verified: {{generated_at}}

Shortcut: **`Add spec to wave`** | Alias: **`Add change to wave`**

1. Identify the destination record and the full ID of the consolidated plan. Look in the configured plans directory and the destination record's directory. If both contain an active copy, resolve the conflict before proceeding.
2. Preview admission with `wf_add_spec(wave_id, spec_id, mode="dry_run")`. Ordinary review is the default. If the operator explicitly selects the small-change lane, include `small_change` with `operator_direction`, a one-sentence `intended_diff`, and `paths` listing one to three exact repository-relative filenames, including tests. An ineligible request uses ordinary review.
3. Check the preview, then repeat the call with the same inputs and `mode="create"`. Verify the membership entry and the single active plan beside its destination record. Repeating admission keeps an already relocated plan in place.
4. Record product-owner review of the admission delta for a feature or a shift in product behavior, user experience or acceptance expectations. For other work, record `product-owner: N/A` and the reason.
5. Before editing repository code, complete readiness for the expanded membership. Readiness checks document placement, repairs staged-only drift and verifies the required approvals.
