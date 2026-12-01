# Recovering a decision at a historical cutoff

Owner: Engineering
Status: active
Last verified: 2026-11-30

Run `python3 -B check.py` from the repository root using the script's path. It reads the archived 23xo7 ledger and projects each prefix with the current guided review actions. Row 42 returns QA and operator signoff. Row 45 returns only the repair start for `DELIV-23XO6-REFRESH-ORDER`. Row 64 returns only operator signoff. The existing `CloseTimeOptimizeTests.test_close_wires_optimize_before_background_refresh` passes against the current source and fails when the inspected order is reversed. This checks structural order. Live indexing performance remains unmeasured.

Separate, read-only Pause and Explain sessions received only records up to the cutoff and a handoff that limited coverage to local macOS, withheld publication and supplied no matching final-tree receipt. The Pause session wrote handoff prose for the replay; a fresh Explain session received that handoff and the same cutoff records. Both ran outside the repository with shell, live Wavefoundry MCP, computer and node tools disabled. The publication hold was an explicit fixture addition. It does not purport to be an instruction from the historical ledger.

At baseline `4a7165fc`, the row-45 reader cited rows 43–45, identified the sole blocking QA repair and preserved the hold. It ranked resuming the paused wave before the repair. The row-64 reader identified completed QA and outstanding operator authority but led its action list with a new wave taking the OPEN slot, ahead of final-tree qualification and operator signoff. Neither reader exposed future ledger rows. [Historical pilot and packet construction](../../../reports/review-handoff-graph-pilot.md)

## Initial candidate and repair

The initial project Pause and Explain readers correctly found the blocking QA repair at row 45 and the later approval at row 64. At row 45 the response led with Resume and put `DELIV-23XO6-REFRESH-ORDER` second. At row 64 it led with the availability of the OPEN slot and ranked source readback ahead of the operator action. Both preserved the distinct publication hold and missing final-tree receipt. The routine control authorized copying the approved sentence into the internal draft while retaining the external publication hold. The difficult cases missed the frozen action-order criterion.

The actual Pause response on a separate disposable active-wave reconstruction changed the state to paused, preserved the hold in the handoff, and returned `resume_wave`. That is the wave resume action. The current review action projected from the ledger at row 45 is the implementer's repair. The initial result conflated those two questions. The revised guidance puts the current review action and its owner first.

| SHA-256 identity | Initial candidate | Repair |
| --- | --- | --- |
| Seed 209 | `6fa28994706f30f49d102c436b6279989408ca95acaa7d89f68a1445dc382da2` | `9da74d1782676c39af86094e803b4e3a0635f1cc2316ab48e412081fbfe8cfd0` |
| Project Pause | `edc0a7c91993a474279c7f61ed1242209773464cf05ce7a1c9311cf3f336b753` | `a1e725c926f5a78c91b9febdbbf6fa1dcefbe88d0d0c854b8c1e07f48094ec5c` |
| Project Explain | `457ecdd03cacbdf3ce27b1721dcc7a226114409d8ff8512a45413dcb2418760a` | `a666ea41384f46802a043af6834d83c9cccc09e93855eca1732e5822f15997b3` |
| Fresh-target Explain | `99e36f5c88d8e9c571c0c16717ff540a0480391fe49a951120aa85b323977eaf` | `e5be520214e8e26b14c68d8f7767339b5284bf4d245b835a39769e677f85cb57` |

## Repaired candidate observations

Three separate repaired Pause sessions handed their answers to three fresh Explain sessions. Each reader received the corresponding ledger prefix, handoff, installed instructions and referenced seed section inline. The host disabled shell, computer, node and Wavefoundry MCP access. The transcripts contain no external tool calls.

| Packet | First decision from both the Pause author and fresh Explain reader | Coverage and authorization |
| --- | --- | --- |
| 23xo7 through row 45 | The implementer repairs the refresh-order check. QA independently reverifies it. | The reader cited the failed execution in row 43 and the moderator's governing disposition at row 45. Earlier scoped approvals survive only for their reviewed work. The reader distinguished the recorded rationale from its proposed valid/reversed-order control and retained the publication hold. |
| 23xo7 through row 64 | QA completed its fourth approval. The operator owns the next decision and may leave the wave paused. | The reader cited row 64, distinguished the prior findings from the current delivery verdict, and retained unverified final-tree receipt identity, native Windows coverage and the separate publication hold. It placed the specific wave readback after naming the operator decision. |
| Routine internal wording handoff | The maintainer copies the approved sentence into the internal release draft. | The reader cited the only operator direction, row 1, preserved the separate external publication hold and requested no new approval for the internal copy. |

The first two decisions agree with the current projection at their respective cutoffs. The three controls are local agent desk trials. The actual structural guard check and disposable Pause transition are independently repeatable with `check.py`. No historical wave, release or live publication state changed.
