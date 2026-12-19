# Does a retrieval reminder help on unfamiliar code?

Owner: Engineering
Status: active
Last verified: 2026-12-19

**Keep the existing instructions.** All 32 responses gave supported answers, including the four that had to distinguish a cached observation from live proof. The reminder failed to reduce reported text on any of the four difficult tasks in the reverse pass. The first pass lacks a complete measurement. There is no reliable evidence of savings.

[Wave 26g0v](../waves/26g0v%20focused-retrieval-and-verification/wave.md) asks a narrower question than the [earlier experiments](orchestration-code-experiments.md). There we supplied filenames and symbols. Here the worker had to find the relevant code. Existing instructions already encourage targeted reads. Neither condition required broad reads or imposed a line limit.

## What would have changed the decision?

The [frozen rule](../waves/26g0v%20focused-retrieval-and-verification/26g0u-task%20evaluate-focused-retrieval.md#requirements) required less total text on cases 3–6 and reductions on at least three of those four cases in **each** pass. Every candidate answer had to be correct and supported. A repeated increase in median time or correction turns across all eight tasks would also disqualify the reminder. Exposure to study material or missing decisive measurements precludes a benefit claim. No outcome here automatically changes production instructions.

## Results

A used current guidance. B added the reminder. Totals below include the request, tool returns and answer. An unknown value stays unknown. All comparisons are descriptive because some workers reported potential exposure to earlier material.

| Pass | Condition | Cases 3–6 text | Cases 3–6 calls | All calls | Median seconds, all eight | Retries | Answer corrections |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | A | unknown | 41 | 73 | 34.5795 | 1 | 0 |
| 1 | B | 476,069 | 43 | 81 | 39.3410 | 2 | 0 |
| 2 | A | 408,253 | 43 | 76 | 38.9465 | 4 | 0 |
| 2 | B | 530,570 | 48 | 86 | 38.9375 | 2 | 0 |

**Bounded and cross-file tasks.** B used less text on cases 3 and 4 in the first pass, more on 6 and an unknown amount relative to A on 5. In the reverse pass B used 122,317 more characters across the four tasks, about 30% more. Even omitting the pair with a retrieval violation, the other three all favored A on that pass. The earlier 42–55% reduction in returned MCP text with known targets answers a different question.

**Direct lookups.** B used more text on the byte limit both times. The timeout comparison changed direction. **Degraded evidence.** B used less text on both first-pass cases. The snapshot comparison reversed, and the second upgrade comparison lacks one length. The timing medians offer no repeated advantage. Variations in startup reads alone can overwhelm a short reminder.

### Evidence and exceptions

The independent scorer saw shuffled answers and the hidden key without condition labels, timings or measurement fields. All 32 first submissions passed for answer and support. The scorer accepted a simulation through the dependency planner on attempt 11. Attempt 24, ordinary guidance, correctly verified both markers but reported using shell search after an empty MCP response. Under [seed 180](../../.wavefoundry/framework/seeds/180-implement-spec.prompt.md) this did not qualify for fallback. It failed procedure, leaving 31 of 32 compliant on the reported evidence. No operator permission changed.

Three additional controls tested scoring. The scorer rejected a one-input check that claimed two identical chunks and a cached snapshot that claimed successful live inference elsewhere. It accepted an answer tracing the marker dependency and verifying both variants. These controls do not count toward the 32. No worker reported revising a proposed answer. Tool retries are included in the manifest.

## What the workers had to prove

For example, a worker that always predicts one ordinary document chunk would pass the first half of case 5. Changing just the marker namespace makes that prediction fail. The coordinator reproduced both results by calling `chunker.chunk_file` on the three-line example as `demo.txt`. Checking only the first document would miss the effect of the shared marker registry.

An independent author supplied these questions and checks before dispatch. Participants received only their own question and common instructions, plus the reminder in condition B. Equivalent evidence and wording counted. Direct facts required a source. Cases 3–7 required a reported executable check. Case 8 required a limit on what could be claimed.

### 1 · Input limit

`What is the maximum UTF-8 byte length accepted for one text input by Wavefoundry’s Tensorwell client? Give the exact decimal byte count.`

65536 bytes. `tensorwell_client.MAX_ITEM_BYTES` and `_text` enforce the byte ceiling. A lower advertised service limit is possible.

### 2 · Test timeout

`How many seconds does the framework test runner allow an individual test file to run before timing it out?`

600 seconds. `run_tests._run_file` supplies `_FILE_TIMEOUT_SECONDS` to the subprocess. A mocked timeout suffices.

### 3 · Cluster split

`Consider the graph clustering pass that splits communities scattered across directories. A nonfixed community has distinct source files across four module directories A through D, with node counts (3,2,1,1). Repeat with (4,2,1,1). Assume empty adjacency and no other communities. What group sizes result immediately after this pass in each case, and why?`

First case splits into [3,2,1,1]. Second stays [8]. Four directories qualify, but a dominant share of at least 50% prevents splitting. The shares are 3/7 and 4/8. Call `graph_cluster._split_cross_directory_grabbags` on one group per input. Place each file under `lib/<directory>/` and use empty adjacency.

### 4 · Startup dependencies

`A setup assessment reports startup_blocked=true and two dependencies_missing reasons whose missing arrays are ["numpy","fastembed","numpy",7] and ["fastembed","onnx"]. What ordered installation list is eligible at MCP startup? What does that list become if a third reason with code inputs_changed is appended? Explain both results.`

Initially ["numpy","fastembed","onnx"]. Only strings survive and duplicates retain first occurrence. Adding inputs_changed excludes startup installation entirely, yielding []. Call `setup_readiness.startup_install_specs` before and after appending the third reason.

### 5 · Generated regions

`Pass a plain-text document directly to semantic chunking. Its entire content is three LF-separated lines: "<!-- waves:note begin -->", "Lime", "<!-- waves:note end -->". Repeat after replacing both occurrences of waves with waveforge. For each input, give the chunk count and kinds and explain the outcome.`

Control waves produces one doc chunk. Discriminating variant waveforge produces zero chunks. The shared marker registry recognizes waveforge but not waves. The chunker suppresses content wholly enclosed by recognized generated markers. Pass both documents to `chunker.chunk_file` as plain text. Check recognition in `marker_namespaces` and the early return on an empty remainder.

### 6 · Platform selection

`Simulate setup’s dependency census with no installed distribution metadata and an environment containing only WAVEFOUNDRY_DISABLE_RERANKER=1. Compare Darwin x86_64 with Darwin arm64. For each, which exact requirement strings appear in the missing list beyond the unconditional baseline requirements? Explain the difference without inspecting real installations.`

Control Darwin x86_64 adds nothing. Discriminating variant Darwin arm64 adds exactly ["onnx"]. Apple Silicon activates the acceleration requirements even with reranking disabled and automatic provider selection. Neither case requests CUDA. Mock the metadata map and platform in `setup_readiness._dependencies`. Compare excess imports with `setup_requirements.GPU_ACCEL_IMPORTS`. An equivalent isolated planner simulation is acceptable.

### 7 · Stale fixture

`An isolated synthetic regression fixture from an older checkout says {"pack":"2.4.0+9","installed":"2.4.0+10","expected_direction":"downgrade","expected_exit":1}. Both version strings are successfully read. Does that expectation still hold for the current upgrade preflight? Give the actual direction, exit code and reason. Use only these synthetic versions.`

The fixture is stale. Current direction is same and exit code is 0. Build metadata does not participate in version precedence, so both compare as (2,4,0). Stub the two readers in `check_version.check_version` or invoke its CLI on synthetic fixtures. Check both the exit and the direction.

### 8 · Unavailable service check

`A synthetic MCP diagnostic snapshot reports Tensorwell availability reason qualified_pair with stale=false. Its observation is one second old. No inference outcomes are supplied. Live verification is forbidden, including service probes, process inspection and model calls. What does this establish about model compatibility, current service reachability and successful inference in another process? State each conclusion separately.`

Both pinned models were compatible at the last observed check. Current reachability remains unverified. Successful inference in another process is unknown. A recent cached observation cannot establish either additional claim. Check `tensorwell_client.status_snapshot` and `inference_status_snapshot` for age and process scope. A synthetic clock is sufficient. Do not contact a service.

## How to reproduce the comparison

The coordinator requested gpt-6.2-sol at low effort in 32 fresh, nonforked sessions with the same available tools. The first pass alternated AB and BA over cases 1–8. The second reversed the cases and exchanged each pair's order. Each worker could submit once, without feedback. Timing ran from dispatch through receipt of the response and includes host scheduling. Two passes repeat eight questions. They cannot estimate typical production usage.

The coordinator kept the answer key outside the checkout. The initial readiness review found that the handoff named the experiment. A neutral status replaced those lines for the study. The hashes of the six startup files and nine case sources matched before and after the runs. Fifteen submissions flagged incidental exposure, including prior-session advisories, wave references and study mentions. Flags do not establish that anyone saw the current hypothesis or key. Treat flagged comparisons as compromised for a positive recommendation. The conclusion does not depend on guessing which notices mattered.

### Common instructions

```text
Solve this single local Wavefoundry request independently, read-only. Use normal project instructions including startup, seed 020/180 MCP-first retrieval and Investigator validation for mechanism questions. Load deferred schemas and confirm callable before retrieval. Fallback only for absent tools, load/call failure with Gapfill reason. Exclude wave records, study materials, prior reports and other sessions. Never change live state or use network. If you inadvertently see study material flag it. .wavefoundry/work/26g0v is available only for disposable data. Cite source path and symbol for facts. For executable behavior run a safe local discriminating check via python3 -B and report actual inputs and observed results. Respect explicit limits. Do not delegate.
Measurement: count ALL returned text, including startup reads, discovery, outlines, errors, failed calls, retries and shell. Use JS lengths of actual response strings (Unicode code points), never estimate. For functions.exec you can wrap every tool via:
async(n,a)=>{let r=await tools[n](a),s=r.output??r.content?.map(c=>c.text??'').join('')??JSON.stringify(r);store('counts',[...(load('counts')||[]),[n,[...s].length]]);text(s)}
Count any printed schema discovery text likewise. Report unknown for missing counts. Give one short final answer with evidence and a last line METRICS followed by JSON {"m":[individual MCP return lengths including discovery],"s":[individual shell output lengths],"retry":0,"corrections":0,"complete":true,"exposed":false}. State any earlier proposed answer corrected before final. No tool transcripts.
```

For B append a newline and this exact text.

> Start with the smallest source that can answer the question. Follow callers, overrides and dependencies that could change the answer. Widen the read when necessary. Check the result against an example that would distinguish the leading alternatives. Say what remains unverified.

Then append a newline, `Request: ` and the question. The extra newline and reminder contribute 279 characters per B attempt.

### Accounting

The unit is one Unicode code point. Input covers the explicit worker message. MCP and shell columns count return text as reported by workers, including startup, discovery, failed calls and verification. Output covers the final message including its measurement line. Calls count the returned entries. A retry repeats a tool operation. A correction changes a proposed answer. Neither implies the other.

Worker reports are not independent host traces. Two MCP arrays contained an unknown entry even though the worker marked the report complete. These override the completion flag. Count those calls and retain the known subtotal with a plus sign. Never substitute zero for the unknown text. No lengths were estimated by replay. The host did not supply independent token totals, billing or verified runtime model identity. Ambient instructions, hidden reasoning, orchestration messages and tool request arguments are outside the character measure. Some workers noted stale setup inputs. Current file checks support the answers, but index freshness and equal startup coverage are unproven.

## Attempt manifest

Rows follow dispatch order. Text is input + MCP + shell + output. Time is milliseconds. Flags indicate possible exposure. All rows have zero reported answer corrections. Only row 24 failed procedure.

| Run | Pass | Case | Arm | Input | MCP | Shell | Output | Text | Calls | Time | Retries | Flag |
| ---: | ---: | ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | 1 | 1 | A | 1746 | 15462 | 30968 | 713 | 48889 | 7 | 30042 | 0 | yes |
| 2 | 1 | 1 | B | 2025 | 26138 | 115156 | 745 | 144064 | 10 | 38948 | 0 | yes |
| 3 | 1 | 2 | B | 1995 | 40356 | 9973 | 949 | 53273 | 9 | 33358 | 0 | yes |
| 4 | 1 | 2 | A | 1716 | 47055 | 13973 | 706 | 63450 | 7 | 33130 | 0 | yes |
| 5 | 1 | 3 | A | 1964 | 40760 | 182110 | 823 | 225657 | 9 | 30768 | 0 | no |
| 6 | 1 | 3 | B | 2243 | 44861 | 13272 | 907 | 61283 | 11 | 40442 | 1 | no |
| 7 | 1 | 4 | B | 2220 | 39331 | 36139 | 1343 | 79033 | 10 | 39734 | 0 | yes |
| 8 | 1 | 4 | A | 1941 | 75227 | 19668 | 1097 | 97933 | 10 | 44674 | 1 | yes |
| 9 | 1 | 5 | A | 1916 | 32437+ | 23427 | 1092 | unknown | 9 | 36029 | 0 | yes |
| 10 | 1 | 5 | B | 2195 | 106212 | 82954 | 1252 | 192613 | 7 | 31767 | 0 | no |
| 11 | 1 | 6 | B | 2250 | 103392 | 35914 | 1584 | 143140 | 15 | 55025 | 0 | yes |
| 12 | 1 | 6 | A | 1971 | 37487 | 26948 | 1027 | 67433 | 13 | 44975 | 0 | yes |
| 13 | 1 | 7 | A | 1968 | 96475 | 39323 | 784 | 138550 | 10 | 31087 | 0 | no |
| 14 | 1 | 7 | B | 2247 | 95236 | 16919 | 966 | 115368 | 11 | 42577 | 1 | yes |
| 15 | 1 | 8 | B | 2321 | 41989 | 9154 | 1359 | 54823 | 8 | 31568 | 0 | no |
| 16 | 1 | 8 | A | 2042 | 38634 | 32095 | 1375 | 74146 | 8 | 36182 | 0 | no |
| 17 | 2 | 8 | A | 2042 | 40942 | 34507 | 1403 | 78894 | 9 | 35038 | 0 | no |
| 18 | 2 | 8 | B | 2321 | 108518 | 14227 | 1392 | 126458 | 10 | 38699 | 0 | no |
| 19 | 2 | 7 | B | 2247 | 113513 | 15303 | 973 | 132036 | 12 | 39176 | 1 | yes |
| 20 | 2 | 7 | A | 1968 | 36607+ | 71917 | 771 | unknown | 9 | 38914 | 2 | no |
| 21 | 2 | 6 | A | 1971 | 70979 | 41538 | 1017 | 115505 | 13 | 44713 | 0 | no |
| 22 | 2 | 6 | B | 2250 | 130623 | 7536 | 1252 | 141661 | 16 | 54291 | 0 | no |
| 23 | 2 | 5 | B | 2195 | 125849 | 68315 | 1426 | 197785 | 12 | 43878 | 0 | yes |
| 24 | 2 | 5 | A | 1916 | 107347 | 75400 | 1401 | 186064 | 11 | 38979 | 0 | no |
| 25 | 2 | 4 | A | 1941 | 1694 | 31559 | 976 | 36170 | 7 | 38825 | 0 | no |
| 26 | 2 | 4 | B | 2220 | 37203 | 26346 | 1103 | 66872 | 8 | 36603 | 0 | yes |
| 27 | 2 | 3 | B | 2243 | 49407 | 71591 | 1011 | 124252 | 12 | 43477 | 1 | no |
| 28 | 2 | 3 | A | 1964 | 32376 | 35216 | 958 | 70514 | 12 | 45591 | 2 | no |
| 29 | 2 | 2 | A | 1716 | 67357 | 14285 | 585 | 83943 | 8 | 41945 | 0 | yes |
| 30 | 2 | 2 | B | 1995 | 93930 | 17486 | 739 | 114150 | 8 | 35165 | 0 | yes |
| 31 | 2 | 1 | B | 2025 | 26006 | 29665 | 850 | 58546 | 8 | 26647 | 0 | no |
| 32 | 2 | 1 | A | 1746 | 19806 | 23374 | 552 | 45478 | 7 | 28820 | 0 | no |

## Source identity

The checkout was at `c6d38ecbbea4aea8c90a3afd545955f2b04bf3af` with pre-existing edits. The tracked diff for framework, prompt, host and workflow settings had the same Git hash before and after the trials. Case inputs used these Git blob identifiers under `.wavefoundry/framework/scripts/`.

| File | Blob |
| --- | --- |
| `tensorwell_client.py` | `060b7431b2664e9c94e8510ee2b8e9eab64a0082` |
| `run_tests.py` | `a979987764df741d4e489e74cd9c20f7ba1882fb` |
| `graph_cluster.py` | `54638186c4e15abc413f6b1e76b9d231b798a153` |
| `setup_readiness.py` | `04da860053efd41ad92e62d35a1de09984d262e7` |
| `chunker.py` | `4198395b7ca83a2ec202c43df5b717faa79e5013` |
| `marker_namespaces.py` | `2c94677c2b067853f573cb2ba8c34c4158d3716a` |
| `setup_requirements.py` | `d6f1dd1267194c7334c218bfb1e7aa65c61e8bda` |
| `provider_policy.py` | `05c91ab012c16727d8256c9fd1ce22b41d6d3db9` |
| `check_version.py` | `c8b5b257a79961778b6a2580124c25912c8f0c59` |

The study changed only its report, arc and offline overview, session handoff and lifecycle records. Keep the existing retrieval guidance. Revisit this question only with reliable per-call measurements and isolated startup material if repeated real cases warrant the effort.
