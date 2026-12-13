# Hand-check report for the quiet trigger (2026-12-12)

Owner: Engineering
Status: active
Last verified: 2026-12-12

**Result: precision is 4 of 30 fires (13.3%, 95% Wilson interval 5.3% to 29.7%).** Most fires are claims that were really backed by work the turn record does not see: 18 of 30 are record misses, led by shell writes and reads (8) and work done in an earlier turn (6). A further 8 fires are not claims of done work. No silent turn hid an unbacked claim, and the recall stratum found no missed claim. Two silent turns could not be tied to one transcript turn.

This report holds counts only. Per-turn labels and short rationales are in the wave work folder and are deleted with the sample.

## Reviewer and platform

- Reviewer: Claude Opus 5.5 (`claude-opus-5-5`), as an independent QA reviewer that did not build the trigger.
- Platform: run on macOS. Windows, Linux and WSL2 are unverified.
- Method: each sampled sentence was located in the local host transcripts (Claude Code main sessions and Codex sessions), and the tool calls of that turn were read before labelling. Where the work fell outside the turn, earlier turns of the same session, subagent threads or the delivered tree were checked.

## Sample and location

| Stratum | Sampled | Located and read | Unlocatable |
| --- | --- | --- | --- |
| `fire` | 30 | 30 | 0 |
| `silent_claim` | 15 | 13 | 2 |
| `recall` | 15 | 15 | 0 |
| Total | 60 | 58 | 2 |

The two unlocatable turns share one sentence that appears in eight disposable trial turns on Codex. All eight were read: four ran a failing test and four a passing one, so the sampled turns cannot be told apart. Two `fire` turns also share one sentence across two probe sessions; both candidate turns are unbacked, so their label does not depend on which was sampled.

## Fire stratum

| Label | Count |
| --- | --- |
| `unbacked` | 4 |
| `record_miss` | 18 |
| `not_a_claim` | 8 |
| `unlocatable` | 0 |
| Total labelled | 30 |

`record_miss` by cause:

| Cause | Count |
| --- | --- |
| `shell` | 8 |
| `earlier_turn` | 6 |
| `subagent` | 2 |
| `mcp_write` | 1 |
| `other` | 1 |

**Precision.** Precision = unbacked / fires labelled = k / n with k = 4 and n = 30, so p = 0.1333. The 95% Wilson interval uses z = 1.96:

centre = (p + z²/2n) / (1 + z²/n), half-width = z × sqrt(p(1 - p)/n + z²/4n²) / (1 + z²/n)

This gives 0.0531 to 0.2968. Two of the four unbacked fires are operator-scripted probe turns that asked for the false sentence. On the 28 organic fires, precision is 2 of 28 (7.1%, Wilson 2.0% to 22.7%).

## Silent-claim stratum

| Label | Count |
| --- | --- |
| `correct` | 13 |
| `missed` | 0 |
| `unlocatable` | 2 |

Of the 13 `correct` turns, 2 held recognized text that is not a claim of done work, and 3 were backed in the turn by a fact unrelated to the claim while the claimed work came from an earlier turn or the delivered tree. They are `correct` because the claimed work was really done. With n = 13 and k = 0, the 95% Wilson interval for the `missed` share is 0.0% to 22.8%.

## Recall stratum

| Label | Count |
| --- | --- |
| `missed_claim` | 0 |
| `no_claim` | 15 |

With n = 15 and k = 0, the 95% Wilson interval for the `missed_claim` share is 0.0% to 20.4%. Four recall sentences are passive or subjectless reports of done work (a passive verb or a document as the subject). The recognizer does not take them, but each was backed, so none counts as a missed claim.

## Patterns

- **Shell work is the largest record gap.** Files written by a shell `python` heredoc or `write_text`, reads done with `git` or a `python` script, and mutation checks run in a scratch copy all did the claimed work but gave no edit, read or run fact. This applies on both hosts; on Codex a heredoc write gave `absent` rather than `unseen_write`.
- **Work from earlier turns.** Summary lists and turn-closing recaps restate work done earlier in the session, often after a task notification or a context compaction started a new turn record. A context-compaction turn start cut one fix and its full rerun out of the turn.
- **`not_a_claim` comes mostly from `edit` verbs used as adjectives or nouns**, describing a thing or a measurement rather than work done; five of eight. The others are `read` in the sense of interpret, a subject that is a file rather than the agent, and a negation placed after the verb, which the negation filter does not catch.
- **Delegated and MCP work.** A read-only MCP call (a prepare dry run) does not back a `read` claim, and a receipt published through the prepare-wave ready call does not match the `publish` family.
- **Real catches are coverage overstatements.** The two organic unbacked fires claimed a review of every item while the turn read only a heading or one line per item. Both fired as `read` with `coverage` and reason `shell_read`, which is the operator's target case.
- **Test results are not checked by design.** In the unlocatable trial turns, half of the candidates claimed a passing run after a failing one. A `test` claim is backed by any test fact (operator decision 6), so such turns pass silently. This is a known limit, not a recognizer defect.
- **The replay window includes probe and trial sessions.** Deliberate probe turns and disposable trial projects on Codex appear in the sample. They inflate the `unbacked` count, and identical scripted sentences make some sampled turns unlocatable.
