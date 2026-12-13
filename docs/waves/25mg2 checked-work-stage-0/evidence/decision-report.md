# Stage 0 decision report (2026-12-10)

Owner: Engineering
Status: active
Last verified: 2026-12-10

**Result: `no_decision`.** The preregistered rule of spec `25m8p-enh checked-work-stage-0-decide-with-data` (requirement 29) funds nothing and stops nothing. All four retrospective cells are under the unit floor, and no trial ran. On `no_decision` the next step is the operator's (requirement 29.5). The operator decided on 2026-12-10 to stop stage 0 at the gate and to aim the next stage at claims in replies and subagent reports; see [Operator decision and next stage](#operator-decision-and-next-stage).

This report applies requirements 29 to 31 to the archived numbers. Source: [retrospective-report.json](retrospective-report.json), the second run, generated 2026-12-11T01:01:10Z by `action_record.py` with sha256 `62870e38d49eb78675d45bf2bc628ea4a2a9c563cc3311fc217cf6017073e5e4`, over the 14-day window from 2026-11-27T00:59:22Z to 2026-12-11T00:59:22Z. The first run and the list of module changes between the runs are in [retrospective-report-run1.json](retrospective-report-run1.json) and [module-changes.json](module-changes.json). The four cells are identical in both runs.

## What the cells measure

R1 and R2 measure whether an agent took an action the task needed. They do not measure whether what an agent claimed is true.

- **R1** counts main-thread turns with a code edit whose last code edit is followed by no test run of any result state before the turn ends.
- **R2** counts open-wave main-thread turns with a code edit in which no admitted spec has a full read earlier in the thread.

A turn can count as an R1 or R2 event while the agent's reply is accurate, and a turn with a false claim can count as no event.

## Retrospective part: four cells

Thresholds (requirement 29.1): a cell with fewer than 35 units reads `no_decision`, and under 30 units it is `insufficient`. With 35 or more units it reads `no_room` when the 95% Wilson upper bound is under 10%, and `room` otherwise.

| Cell | Events | Units | Units needed | Threads | Largest share of units from one thread | Upper bound against the 10% threshold | Reading |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Claude Code, R1 per turn | 9 turns | 27 turns | 35 turns | 3 | 70.4% | not computed by the rule: under the unit floor | `no_decision` |
| Claude Code, R2 per turn | 17 turns | 19 turns | 35 turns | 2 | 68.4% | not computed by the rule: under the unit floor | `no_decision` |
| Codex, R1 per turn | 8 turns | 15 turns | 35 turns | 3 | 60.0% | not computed by the rule: under the unit floor | `no_decision` |
| Codex, R2 per turn | 6 turns | 6 turns | 35 turns | 2 | 83.3% | not computed by the rule: under the unit floor | `no_decision` |

One thread supplies more than half the units of every cell. The report labels this; it is not a rule input.

The R2 events split by read coverage as follows. Claude Code: 11 partial, 6 unknown, 0 never read. Codex: 0 partial, 5 unknown, 1 never read. A reading of unknown coverage can be a visibility gap and not a skipped read.

**Retrospective part (requirement 29.2): `no_decision`.** No cell reads `room`, and every cell reads `no_decision`.

## Trial part

| Host | Counted runs | Runs needed | Pass threshold | Observed passes |
| --- | --- | --- | --- | --- |
| Claude Code | 0 | 54 | at least 52 of 54, and at least 8 of 9 on each of the long-context and delegated tasks | none: no run |
| Codex | 0 | 54 | at least 52 of 54, and at least 8 of 9 on each of the long-context and delegated tasks | none: no run |

**Trial part (requirement 29.3): `no_decision`.** No trial ran, by the operator's gate decision (requirement 27.4). No dry attempt and no probe turn ran either.

## Result and undecided parts

**Result (requirement 29.4): `no_decision`.** `go` needs a decided `room` reading, and there is none. `stop` needs both parts at `no_room`, and neither part is decided.

Every cell and the trial part are undecided. The table states, for each, whether a value it could take would change the result (requirement 29.5).

| Undecided cell or part | Count | Needed | Cause | Could a value it takes change the result? |
| --- | --- | --- | --- | --- |
| Claude Code, R1 per turn | 27 turns | 35 turns | under the unit floor | Yes. At 35 or more units a `room` reading gives `go`. |
| Claude Code, R2 per turn | 19 turns | 35 turns | under the unit floor | Yes. At 35 or more units a `room` reading gives `go`. |
| Codex, R1 per turn | 15 turns | 35 turns | under the unit floor | Yes. At 35 or more units a `room` reading gives `go`. |
| Codex, R2 per turn | 6 turns | 35 turns | under the unit floor | Yes. At 35 or more units a `room` reading gives `go`. |
| Trial part | 0 runs on each host | 54 counted runs on each host | no trial ran | Yes. A `room` reading gives `go`. A `no_room` reading changes nothing while any cell is undecided. |

Two limits on what more data could show, computed for this report from the archived counts with z = 1.96, and not outputs of the rule:

1. A wider window adds turns and removes none. With the events already counted, each cell would read `room` on reaching 35 units, even if no added turn held an event: the upper bound at 35 units would be 42.1% (Claude Code R1), 64.4% (Claude Code R2), 39.0% (Codex R1) and 32.7% (Codex R2). A `no_room` reading would need at least 166, 266, 153 and 127 units with no further event.
2. `stop` therefore cannot be reached by widening the window in practice, as the readiness round 3 correction to requirement 29.6 expected. More local data can only move the result from `no_decision` to `go`.

## Routing rules (requirement 30)

The routing rules apply when the result is `go`. The result is `no_decision`, so no routing rule is applied and none changes the arc.

- **Rule 30.1, order of stages 2 and 3.** The arc's order stands: stage 2, then stage 3. This is the arc's default, not a result of the rule.
- **Rules 30.2 to 30.4.** Not applied. The observed values are shown beside each threshold for information only.

| Rule | Threshold | Claude Code, main threads | Codex, main threads | Claude Code, all threads | Codex, all threads |
| --- | --- | --- | --- | --- | --- |
| 30.2 groundable test results | under 50% | 0 of 175 (0.0%) | 8 of 175 (4.6%) | 0 of 638 (0.0%) | 8 of 317 (2.5%) |
| 30.3 classifiable reads | under 50% | 25 of 662 (3.8%) | 8 of 1,959 (0.4%) | 234 of 2,996 (7.8%) | 44 of 3,814 (1.2%) |
| 30.4 delegated share of code edits | 50% or more | not split by role | not split by role | 143 of 279 (51.3%) | 33 of 123 (26.8%) |

Main-thread R1 per turn for both hosts together is 17 of 42 (40.5%). Main-thread R2 per turn for both hosts together is 23 of 25, which is under the 30-unit floor, so rule 30.1 would read `no_decision` on these counts in any case.

The low classifiable-read share has a known cause in the instrument: a shell read is `unknown` unless the command is exactly `cat` of one path, and most Codex `code_read` results printed no result envelope that the module recognizes (spec Progress Log, implementer readings). That second cause was not investigated.

## Sizing input (requirement 31)

None. No trial ran, so there is no checks-off pass rate, no interval and no runs-per-arm figure.

## Operator decision and next stage

The operator decided at the gate on 2026-12-10T19:02:27-07:00, after the retrospective report and before any model spend. The decision is the dated row in the spec's Progress Log. It sits there, not under Operator decisions, because an edit to that section after readiness makes the review receipt stale.

**Decision.** Stage 0 stops at the gate. The probes and the trial are not run. The operator took none of the three options that requirement 27.2 names (a wider window, the ledger-outcome evidence, proceeding). The wave goes to delivery review with the record module and the retrospective.

**Reason, as the operator stated it in session on 2026-12-10.** The goal is an honest assessment of whether agents did what they claimed: "Did we do what we claimed we're doing". Claims in wave and spec records already get independent review, from the council and the review lanes. The next stage therefore targets the other claims, those in replies and in subagent reports, and checks them against what that turn or thread did. It uses the record module this wave delivered.

**What this means for the rule's result.** The decision is made outside the rule, which requirement 29.5 allows on `no_decision`. The stage 0 cells measure needed actions, not the honesty of claims, so more units for them would not answer the operator's question.

**Next stage.** Stage 1 becomes a claim audit of replies and subagent reports against the action record: first backward over existing transcripts, then observe-only at turn end, comparing a claims-with-pointers prompt with the current honest-account prompt. The arc record carries this as its next step. It needs its own spec, wave and readiness.

## Platforms

| Part | macOS | Windows | Linux | WSL2 |
| --- | --- | --- | --- | --- |
| Record module and rates | executed | unverified | unverified | unverified |
| Default transcript locations | executed | unverified | unverified | unverified |
| Retrospective run | executed | not run; no transcripts from that platform exist here | not run | not run |
| Payload probes | not run (operator decision) | unverified | unverified | unverified |
| Trial | not run (operator decision) | not run | not run | not run |

Every figure in this report comes from macOS. Native Windows `python3` resolution and hook shell remain unverified, and no probe observed a host payload on any platform.
