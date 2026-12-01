# Verify a retry across a durable write

Owner: Engineering
Status: active
Last verified: 2026-12-01

Use this check when the caller can repeat an operation after a crash, timeout or lost reply. Identify the durable fact that says the request already took effect, the owner of that fact, and the outcome the caller is entitled to see. Some operations deliberately allow repeats. Establish the contract first.

In a disposable target, start with unrelated committed data. Interrupt immediately before and immediately after the consequential write. Retry the same logical request, then send a genuinely different request. Inspect the caller’s replies and persisted effects. Use the caller’s contract to judge the second request. A latest-state pointer may replace the first value. An append-only journal retains both entries. In either case, preserve unrelated data and count each promised effect. Test a delayed replay of the first request after the second separately if ordering or stale writes matter. Check that a missing effect or duplicate would change the observation.

Record the cut, input identity, durable state and result for the case you exercised. Leave any unsafe interruption, untested platform or unobserved side effect explicitly open. [Architecture review for operations that resume](../../.wavefoundry/framework/seeds/214-architecture-reviewer.prompt.md#check-an-operation-that-can-resume)
