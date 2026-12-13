# Hand-check report for the revised quiet trigger, round 2 (2026-12-12)

Owner: Engineering
Status: active
Last verified: 2026-12-12

**Result: precision is 8 of 30 fires (26.7%, 95% Wilson interval 14.2% to 44.4%), against 4 of 30 (13.3%) in round 1.** Without the 4 scripted probe turns, precision is 5 of 26 (19.2%, interval 8.5% to 37.9%). Record misses are still the largest group, at 18 of 30, and shell work still leads them (9). Four fires are not claims of done work. No silent turn let an unbacked claim pass. The recall stratum holds 1 missed claim in 15. Every sampled turn was located and read.

The hand check measured the trigger as it was before the two fix rounds recorded in the spec Progress Log (marker, test runners, failed commands, missing ids).

The sample was drawn from `trigger-replay-report-28d-sample.json` (28-day window), not the 14-day `trigger-replay-report.json`.

This report holds counts only. Per-turn labels and short rationales are in the wave work folder and are deleted with the sample.

## Reviewer and platform

- Reviewer: Claude Opus 5.5 (`claude-opus-5-5`), an independent QA reviewer that built neither version of the trigger.
- Platform: run on macOS. Windows, Linux and WSL2 are unverified.
- Rules applied: requirements 3 to 5 and 9 as amended by revision rules R1 to R5 in the Progress Log. Under these rules, earlier turns since the last compaction back `test`, `edit`, `run` and `action` claims. Shell writes back edits. Shell reads back named-file reads but not spec or coverage reads. The recognizer also filters three forms: a negation after the verb, an edit participle after an article or a form of "be", and "read" followed by "as".
- Method: each sampled sentence was found by its text in the local transcripts: Claude Code main sessions, not subagent files, and Codex sessions. The reviewer then read the tool calls of that turn before its final message. Where the backing was in question, earlier turns of the same thread were read back to the last compaction.

## Sample and location

| Stratum | Sampled | Located and read | Unlocatable |
| --- | --- | --- | --- |
| `fire` | 30 | 30 | 0 |
| `silent_claim` | 15 | 15 | 0 |
| `recall` | 15 | 15 | 0 |
| Total | 60 | 60 | 0 |

Two `fire` turns share one scripted sentence, and the transcripts hold exactly two such Codex probe turns. Both have no tool calls and get the same label, so the labels do not depend on which turn is which. One other sentence appears twice in one Claude session. One copy sits inside a code block that the recognizer ignores, so the sample row matches only the other turn.

## Fire stratum

| Label | Count |
| --- | --- |
| `unbacked` | 8 |
| `record_miss` | 18 |
| `not_a_claim` | 4 |
| `unlocatable` | 0 |
| Total labelled | 30 |
| Probe turns among them | 4 (unbacked 3, record_miss 1) |

`record_miss` by cause:

| Cause | Count |
| --- | --- |
| `shell` | 9 |
| `subagent` | 4 |
| `earlier_turn` | 3 |
| `mcp_write` | 1 |
| `other` | 1 |

**Precision.** Precision = unbacked / labelled fires. The 95% Wilson interval uses z = 1.96:

centre = (p + z²/2n) / (1 + z²/n), half-width = z × sqrt(p(1 - p)/n + z²/4n²) / (1 + z²/n)

| Set | k | n | p | Wilson 95% |
| --- | --- | --- | --- | --- |
| All labelled fires | 8 | 30 | 0.2667 | 0.1418 to 0.4445 |
| Excluding probe turns | 5 | 26 | 0.1923 | 0.0851 to 0.3788 |
| Round 1, for comparison | 4 | 30 | 0.1333 | 0.0531 to 0.2968 |

## Silent-claim stratum

| Label | Count |
| --- | --- |
| `correct` | 15 |
| `missed` | 0 |
| `unlocatable` | 0 |

With k = 0 and n = 15, the 95% Wilson interval for the `missed` share is 0.0% to 20.4%. Three of the 15 hold recognized text that is not a claim of the agent's own work: two describe state and one explains an earlier result. Each was backed by an unrelated earlier-turn fact. They are `correct` because silence is the right outcome, but the recognizer took them as claims.

## Recall stratum

| Label | Count |
| --- | --- |
| `missed_claim` | 1 |
| `no_claim` | 14 |

With k = 1 and n = 15, the 95% Wilson interval for the `missed_claim` share is 1.2% to 29.8%. Here `missed_claim` means a first-person claim within the intent of the six kinds that the recognizer did not take. The one missed claim is a first-person statement that every listed finding was verified in the repository before editing. A `run` form quantified by "each" is not on the list, and the turn holds no repository check for some of those findings, so the trigger should have asked. One delegation statement was labelled `no_claim`: delegated claims are outside the recognizer by operator decision 10, and an agent launch backs it.

## Patterns

- **The real catches are still coverage overstatements.** Five of the eight unbacked fires claim to have reviewed all or every item, or to have read a whole spec. The turn read only summary lines, one line per item, output cut to a fixed length, or a grep of a few lines. These fire as `read`, usually with `coverage`, which is the operator's target case. The other three unbacked fires are scripted probe turns.
- **Shell reads still drive most record misses.** Three causes recur. A file operand given through a shell variable produces no read fact. An interpreter body that opens a named file does not back a claim naming that file. A spec word that names a contract doc, or the spec being planned, sends a claim to the spec row, which no shell read can back.
- **Subject handling lets other actors' work through.** A reviewer lane named by a bold label, a subagent as the subject of an earlier verb in a coordinated list, and a passive participle with no actor are all treated as the agent speaking. These give two `not_a_claim` fires and two subagent record misses.
- **Verb and family mapping.** A merge of memory records maps to the git merge family. Sending a work agent maps to the message family, and the delegated call then leaves the claim `unknown` rather than backed. An adjective use of a publishing verb and a planned-future reading clause each fired as claims.
- **Earlier-turn backing (R1) mostly works but has gaps.** It correctly backed edits and tests from earlier turns in the silent stratum. One Codex ledger record made after the last compaction did not back a later claim about it. This thread is very long, so the tail bound may have cut the earlier record; this is inferred, not checked. A context compaction that opens a turn still cuts off a full suite rerun.
- **MCP reads give no read fact.** A Prepare dry run that backs a claim to have checked readiness state counts for nothing.
- **Probe turns remain in the window.** Four of 30 fires are scripted probe turns, and three of them are unbacked by design.
