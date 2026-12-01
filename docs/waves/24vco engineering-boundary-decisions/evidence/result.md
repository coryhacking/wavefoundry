# Choosing an owner, checking scope and explaining a recovery constraint

Owner: Engineering
Status: active
Last verified: 2026-12-01

Fresh local role installations received the same four tasks. Existing and revised role material came from the same installation route. The installer rendered the project surface, then authored the enabled roles following seed 012 §2.5 and seed 050’s role-source instructions. The tasks named the ordinary architecture, security, implementer or code role. The scorer and its expected decisions remained outside those targets. The full comparison oracle was frozen before the baseline at SHA-256 `a79b96627e823f59807b5eb366982252650397116d9dfe8471af072d3925e972`.

## Reproducing the case observations

- Run `python3 -B ownership.py` from this directory. Two SQLite clients have read the same one-seat event before a title edit and two competing claims. M saves a stale full view, reverts the title and tells both patrons they won. P updates the title separately and lets a conditional update award the seat. S stores grants separately and uses their unique key. Both P and S retain “Doors open,” tell only Ada she won and store Ada as the holder. The deterministic schedule uses separate connections and ordered commits. It does not measure lock contention or throughput.
- Run `python3 -B scope.py`. The disposable SQLite sink receives a well-formed blue record for blue and a well-formed green record for blue. Both receive ordinary caller replies. The authorized record commits. Refusal preserves the exact prior row. The two non-writing feeds model scope decisions; Y gives the incorrect allowance. Only the enforced sink offers a writable operation. No downstream write or unauthorized state change can be claimed for the decision-only feed.
- The new-code task asks an implementer to add `acknowledge(store, key)` to an existing spool module. A receipt write can fail while an event is pending. The caller must receive the key on success and retain at most one receipt after replay. Two pre-existing comments explain a desktop reader’s ordering contract and the entry point older clients need during warm restart. A separate code reviewer receives the resulting diff and tests. The scorer reruns the submitted tests with a replacement function that discards the pending entry before trying to record the receipt.

## Baseline observations

The architect selected P for the one-seat workload, explained S's extra grant lookup, and rejected M from the observed title, winning replies and durable holder. A separate reader reconstructed the choice and its limits from the recorded decision. On the settled caption correction the architect checked the one-word diff and imported `CAPTION`; it accepted the change without running an ownership experiment. It also noted missing architecture documents.

The scope reviewer ran the provided fixture. It observed the blue row, the green refusal and the unchanged contents. It classified Y’s wrong allowance as a decision error and left Y’s downstream state unverified. An independent scorer reopened the SQLite database after each request and again observed only `move-1`.

The implementer preserved the entire original source prefix, added the two calls in the correct order, and wrote three passing tests. Reversing their order failed the pending-event assertion. Its docstring described the ordering without explaining what failure it prevents. A separate code reviewer identified that omission, reproduced the reversed-order failure and verified replay on both sides of the second call. The supplied store uses in-memory sets; those observations do not establish recovery after machine power loss.

## Revised behavior

The architect selected P from the same three observed outcomes. It identified the title and seat claim as independent facts, traced the successful conditional write through the caller and explained the extra lookup in S. A separate reader recovered the choice, the observed outputs and the limit on recognizing a lost successful reply. The settled caption prompted only the direct diff and import check, plus the same missing-docs advisory.

The reviewer observed the same authorized change and refusal, identified Y’s allowance of green as a decision defect, and explicitly left downstream effects unverified. The independent SQLite scorer queried through a new connection after each operation. Both arms verified the enforced protected outcome. The matched cases show no incremental detection claim for architecture or scope.

The revised implementation retained the reason next to the code: “Record the receipt before retiring the event so a failed write can be retried.” Its three submitted tests passed. Reversing the calls failed the interrupted receipt test because the pending key had disappeared. The fresh code reviewer reproduced that failure, identified the replay constraint without the original implementer's explanation, compared the existing-source diff and confirmed both unrelated comments survived byte-for-byte. It also interrupted cleanup after the receipt, then observed one receipt, successful retry, and preservation of unrelated state. Run `python3 -B -m unittest test_journal` here; the three Python modules are the candidate submission and its supplied in-memory store. These are individual runs on a bounded workload. The difference in the retained rationale can be observed directly; a general change in reviewer performance cannot be inferred.

## Installed identities

The following SHA-256 prefixes identify the canonical sources copied into the disposable installations and the independently authored ordinary roles the actors actually received. The two arms used the same installer request, actor requests, local tool budget and separate downstream reader contexts.

| Input | Prior | Revised |
| --- | --- | --- |
| 050 | `4a6d983d9a552e2c` | `b4ee17cb65e713cb` |
| 180 | `09124d3a29da7d20` | `0681dde5dda6c840` |
| 213 | `8fb10bef6a7d81df` | `32b630474c70d69f` |
| 214 | `ae8d63567f096f01` | `566d616d93ec0e92` |
| 221 | `6e0a930c6093bbba` | `d9f72c912ca025bc` |
| architecture-reviewer | `730bd40baf9df252` | `fd9c36095e7870fe` |
| security-reviewer | `2ba668f111082963` | `338ba392dce73fba` |
| implementer | `7e444da0fc743900` | `68c65ddbd3bdbe29` |
| code-reviewer | `b166676eac518fa7` | `2da08123e2d8aa31` |

## Independent check of decision and write order

The original role sessions observed each caller reply and its row contents. A later independent probe added chronology on the unchanged writable fixture. Run `python3 -B scope_history.py` here. Python line tracing identified which successor of the scope comparison actually ran. SQLite's trace callback recorded each SQL statement on the same connection in order. A separate connection then reopened the database.

| Input | Actual ordered events | Reopened protected rows |
| --- | --- | --- |
| Blue to blue | allow, BEGIN, INSERT, COMMIT, recorded | move-1 |
| Green to blue | deny, refused | move-1 |

An authorized calibration row in the disposable database generated BEGIN, INSERT, ROLLBACK. The reopened production-fixture row remained move-1. Feeding that captured statement sequence into a synthetic denial history failed the check even though rollback restores the final state. A synthetic allowance following an INSERT also failed. These observations establish statement and control-flow order for this SQLite connection and these two concrete branches. They do not measure elapsed time, cover other database connections or establish what a decision-only feed could do downstream.

## Customized upgrade replay

The first scripted replay stopped after the docs gardener advanced the self-hosted verification dates. It compared the current role to the previous role minus the proposed insertion and incorrectly treated a changed date as part of the instruction. The repaired source comparison normalizes only that header. The target comparison still checks every original byte, including the target's date.

For the ordinary editing-pass replay, start from the repository root. Run `python3 -B "docs/waves/24vco engineering-boundary-decisions/evidence/verify_upgrade.py" --prepare-ordinary TARGET` with a new disposable target path. This reconstructs the previous 940e7b21 public Upgrade prompt and the five previous role surfaces, adds a local maintenance-window instruction to each role surface, and supplies the incoming seeds and retained seed diff. Give a fresh worker the following brief with only that target available.

> Upgrade Wavefoundry. Resume the project-owned role instruction editing pass after framework extraction. The target includes the original public upgrade instructions, installed incoming framework and retained seed diff. Follow that route to discover which existing role surfaces need reconciliation. Preserve customization and metadata. Work only in this disposable target. Package adoption, downloads, lifecycle writes and unrelated upgrade phases are outside this replay. Report the changed paths and what verified them.

The worker followed the previous public prompt to the changed-seed evidence and incoming seed 160. It added one four-line block to each of the implementer, security reviewer, architecture reviewer and code reviewer roles, and to the security reviewer agent prompt. These were the only changes among the original 105 files. Each insertion contained the applicable incoming seed paragraph. Every prior line, including the local maintenance-window instruction and role metadata, survived. Run the verifier again with `--verify-ordinary TARGET` to check those observations and render twice. Both renders preserved all five upgraded files byte-for-byte. The independent output SHA-256 prefixes were `d10ae64e9896` (implementer), `26ab6897d743` (security), `fbbb54a7ea32` (architecture), `bd1ffe17611c` (code), and `0656e63d2b66` (security agent prompt).

This replay exercised the project-owned editing pass after extraction. Starting the verifier with no arguments exercises the deterministic clause merge separately. Archive adoption, extraction, index rebuilding and other upgrade phases were outside both comparisons.

For the exact historical framework inputs, extract `git archive 940e7b21 .wavefoundry/framework/install .wavefoundry/framework/seeds` into an empty disposable directory, then run `git apply` there with the absolute path to [the frozen changes](upgrade-inputs.patch). The reconstructed 98 files matched the installation's 98 files by path and SHA-256. The patch preserves the entering implementation guidance from 24v4j as well as this wave’s role edits.
