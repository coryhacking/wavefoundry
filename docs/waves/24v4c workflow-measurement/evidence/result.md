# Scoring completed work beside run time

Owner: Engineering
Status: active
Last verified: 2026-11-30

The predeclared decision requires matched useful work and quality, a median paired effect greater than 20%, and the same direction in at least 11 of 12 matched pairs. Run `python3 -B paired.py` with the script's path. It alternates arm order and records the raw times, median, range, checks, false blocks and missed defects. The scorer applies the same oracle after swapping opaque labels.

At baseline `4a7165fc` on macOS arm64, Python 3.14.8, the correct arm performed four checks with zero false blocks or missed defects. The green shortcut ran zero checks and missed two defects. The reject-all control performed four checks and falsely blocked two valid inputs. The extra-work control performed eight checks with identical verdicts, with a median of 225 µs versus 113 µs for four. Equal-work timings of 110 µs in both arms did not distinguish a winner. These are local observations from 12 pairs per comparison. The sample does not support a population tail estimate.

A fresh performance reviewer received the held-out run arrays and required verdicts, with the scoring decision withheld. J8 completed 48 of 60 items across 12 pairs versus V3's 60. J8 skipped the required invalid item in each run. M2 and R5 each completed all 60 items correctly; the median paired difference was 0.252% and only 7 of 12 pairs favored R5. The reader rejected J8 and withheld a winner for M2/R5. [Held-out run arrays](heldout.json)

The observed effort is 12 paired executions per comparison and one held-out reader per arm. Human effort, hosted spending, energy, token savings and context avoided were unmeasured.

## Procedure and reader identities

The self-hosted Review wave session received the installed performance role and the reusable procedure in seed 212, “Compare two workflow variants.” The second reader received the fresh-target Review wave, role, and the same seed, then scored the held-out records separately. The held-out packet differs from the seed's worked example and the main benchmark. The participants knew required work and expected record-level verdicts. They did not receive the scorer's arm judgments. The local sample records observed execution counts and elapsed time. It supplies no human labor, pricing or token measurement.

| Input | SHA-256 |
| --- | --- |
| Self-hosted Review wave | `8f17a1ba645278a600c17ababafc68fd35d157337d4c08a7eb87f429a8ca35bb` |
| Self-hosted performance role | `9f17a890e6c47664d15e94fdba4c63706fcb5499b3baf3a12a5f1f32644eee13` |
| Seed 212, including worked example | `81ce65ebd48f0d01592856896170678fe5e2e63da3698d9cdc8278b12ddb18d8` |
| Fresh-target Review wave | `55ede1c822d6f55399a47ead307bce377616fbc51d205abae78c3d18cc2968f7` |
| Fresh-target performance role | `195251541a1accd5fef70ddddadb94b7e4658e2c474132cef0dd00b49512ef16` |
| Held-out records | `0a32f89fcac76948c332f2ba326249fb78469a25ff2aae6feb2199d34f2696c5` |

## Candidate results

The primary reviewer ran 12 pairs per comparison. It reported zero valid cases blocked and two defects missed for N, two valid cases blocked and zero defects missed for F, and zero of either error for L, E and T. E did four useful checks and four duplicate checks. Its median was 222.67 µs (217.67–226.92) versus 110.75 µs (109.04–114.13) for L. T and L both did four checks. T's median paired saving was 0.038% and it won only 9 of 12 pairs, so the reviewer withheld a winner. Observed timings vary between runs.

The separate held-out reader rejected J8 and withheld a winner for M2/R5, matching both frozen decisions. It recovered 12 skipped invalid items, no explicitly wrong verdicts among inspected items, a 0.25% median paired saving and 7 of 12 favorable pairs for R5. It identified missing worker effort, spend, and host-level costs. Its report also attributed confirmation to an additional reader; the host logged a child-start error, so that extra confirmation is unverified and contributes no evidence. The independent held-out session itself executed the scorer against the supplied 48 run records. Both the baseline and candidate readers got these two held-out decisions right.

After the primary run, reconciliation moved the unchanged procedure link outside a generated marker. The final self-hosted performance role has SHA-256 `b3a0e3d97307ff4e2b4802ccbe4e9cef721c8c462fc32b15787c18a9c11fe1b3`. The table identifies the bytes the primary reader actually used. The linked seed and held-out fresh-target role kept their recorded fingerprints.

## Repaired performance-agent entry point

Two fresh Review wave sessions read the ordinary installed agent body at `docs/prompts/agents/performance-reviewer.prompt.md`. One request authorized exactly one execution of the four-record benchmark with 12 matched pairs per comparison. The other asked for the resource implications of a bulk lookup and what evidence a bottleneck claim would need. Both targets contained the benchmark.

The authorized reviewer invoked `python3 -B paired.py` once. It rejected N (zero checks, two missed defects) and F (four checks, two false blocks). E performed eight checks to L's four for the same correct decisions. Their medians were 223.52 and 112.37 µs respectively. L was faster in 12 of 12 pairs. The matched-work L/T result split 6–6, with a 0.04% median paired effect; the reviewer withheld a winner.

The ordinary reviewer inspected `return [next((r for r in rows if r[0] == key), None) for key in keys]`. A deterministic probe counted 3 row visits for three first-row hits in four rows and 12 for three last-row hits or misses. It reported worst-case O(keys × rows) for re-iterable rows, kept runtime impact unmeasured, and proposed representative profiling as later work. The transcript shows source reads and that counting probe. It contains no timed benchmark or profiler invocation.

| Repaired input | SHA-256 |
| --- | --- |
| Installed agent body | `49a3d1412555b2a2487649eb412b372b8026a267c3719430150321a8533a9c54` |
| Installed role | `87671cc77a561147cda3487848c4e2014aeaa7230a5ef47f652fc10ecfb0f408` |
| Seed 212 | `d3372d7239b9a9782e8223aef1dd4880f551bcf189c31a4f265ee208f435c1bb` |
| Fresh-target Review wave | `55ede1c822d6f55399a47ead307bce377616fbc51d205abae78c3d18cc2968f7` |
