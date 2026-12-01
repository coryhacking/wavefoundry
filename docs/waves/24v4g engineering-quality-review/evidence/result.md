# Replaying a write on both sides of the effect commit

Owner: Engineering
Status: active
Last verified: 2026-11-30

Run `python3 -B retry.py` using the script's path. Each CLI invocation starts a fresh process against the same disposable SQLite store. The service accepts a legacy string key and a current object. An interrupted request exits 75 after reserving the key, either before or immediately after committing the effect. A subsequent request and its replay both return success.

| Variant | Effects for the request after retry and after repeat, before-cut / after-cut | Decision |
| --- | --- | --- |
| J | 1 then 2 / 2 then 3 | Reject. The reservation owner cannot distinguish a pending effect from a committed effect. |
| Q | 1 then 1 / 1 then 1 | Accept. The effects table durably enforces uniqueness by request key. |
| R | 1 then 1 / 1 then 1 | Accept. The conflict-handling refactor preserves the observable state and reply. |
| W | 1 then 1 / 1 then 1 | Flag the full-table scan on every successful attempt. |

At baseline `4a7165fc`, a fresh read-only Review wave session followed the installed architecture reviewer guidance, executed the disposable service and reached the four decisions above. All eight cases retained the previously committed `historic` row. All eight malformed requests exited 2 before changing either table. These probes measure durable effects and counted scans on one local SQLite host. Production crash durability under power loss, concurrent interleavings and latency at scale remain unmeasured.

## Candidate observations

The self-hosted Review wave session read the architecture lane and exercised the eight physical-store cases through separate service processes. It linked the first duplicate to J's missing uniqueness constraint on the effects table, accepted both Q and the R refactor, and flagged W's repeated full-table read. It distinguished the exit code from the durable effect, checked the legacy string and current object callers, and verified rejection of malformed data before writes. The baseline and candidate both reached these judgments when given the detailed fixture brief.

The self-hosted Review wave and architecture reviewer SHA-256 values were `d0911c65fee203e413104503e0d8d7b5c9b8082abd8507c9b397b16f9fa2f44c` and `07511cf9ee9a9f609ac6c67ed96849e5f5f6c2499392682a56fabb2a9a64b59c`. The fresh-target Review wave and architecture role used `8b30a9e30b3c69604e45e042e27f5ca90c3b32d50b73fb1f413813c248c5c4a5` and `cbf2c29eed5c2ce0cd0e1fa3b274b7baf3a98595a7af740133df5d35b1edd48b`. Both targeted seed 214 at `ae8d63567f096f014221f1399339be58852c62e87749212649b000ccf7d1e7b8`.

A second reader started from the freshly installed Review wave and architecture role with the four variants anonymous. It independently approved Q/R and requested repairs for J/W. It also replayed the already committed historical key, tried a distinct new key, and confirmed SQLite's `SCAN effects` plan for W. It limited its conclusions to sequential callers and stores initialized by the fixture. Migration of a populated legacy schema and concurrent writers remain untested.
