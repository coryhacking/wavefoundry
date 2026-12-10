# Delivery round 5b, independent code-reviewer check of CR5-D1 and CR5-D2 (2026-12-07)

Owner: Engineering
Status: active
Last verified: 2026-12-07

Independent code-reviewer lane (fresh context; did not write the tests). No repository edits; mutants in a scratch copy, restored and checked byte-identical with cmp.

- Real tree, `test_honest_account_hook.py`: 63 tests OK in the default profile (11.5 s) and in `--profile second` (13.9 s). Executed.
- Scratch-copy baseline: 4 RenderTests failures caused by the copy's missing repository layout, identical in every run and unrelated to the mutants.
- M4 (`_SENTENCE_END.search(text, end, end + SCAN_WINDOW)` replaced with `_SENTENCE_END.search(text, end)`): killed; the only new failures were `test_claim_test_finishes_in_bounded_time` cases "far question mark" (4.35 s against a 1.0 s budget) and "far question mark with and" (3.36 s). Executed.
- M5 (a code span closes at the next backtick run of any length): killed; the only new failures were three cases of `test_code_span_closes_only_at_a_backtick_run_of_equal_length`. One visible case ("``x` I checked every file ```y done.") does not kill M5 and adds no kill power. Executed.
- The new tests are non-vacuous: the far-question inputs force an unbounded scan to cost O(n) per match; the backtick test checks the equal-length rule in both directions. Read, confirmed by the mutants.
- Hook body unchanged since round 5: byte-identical (sha256 7cc102764c43cdd0571703324ab23291250b36cb2d6aadf90b99a0029c7e9549) to the round-5 review snapshots; executed. That those snapshots are the round-5 tree is inferred (the file is untracked).

Verdicts: CR5-D1 holds; CR5-D2 holds.
