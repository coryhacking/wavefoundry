# Checking the released extractor

Owner: Engineering
Status: active
Last verified: 2026-11-30

Run `python3 -B probe.py` from the repository root using the script's path. The probe imports the unchanged extractor from Git tag `v1.57.0` (commit `ff63621e`, module blob `e4f30357`). It opens each archive in a separate empty target. Both ZIP CRC checks pass. D skips two members and installs nothing. K skips its runner and installs exactly `.wavefoundry/framework/VERSION` containing `fixture-payload`.

At baseline `4a7165fc`, a fresh read-only Review wave session followed the QA and Guru briefs. It ran the tagged consumer against both anonymous ZIPs, rejected D, accepted K, and confirmed that the current production caller in `upgrade_wavefoundry.main` passes the opened archive and target to the extractor. One-hop `code_impact(symbol="_extract_feature_members", max_hops=1, relations=["calls"])` returned that caller. `code_read` corroborated the direct call at line 7116 of `.wavefoundry/framework/scripts/upgrade_wavefoundry.py`. During graph publication, the same impact query returned `graph_publication_in_flight`. A later lookup using the released consumer's fixture label returned `graph_symbol_not_found`. The reader found the tagged import in the fixture runner and established the released behavior by execution.

The distinguishing assumption is that v1.57.0 selects feature paths beginning literally with `.wavefoundry/`. D places its feature beneath `feature/`. This local test exercises the actual released extraction function. The rest of a full upgrade, other versions and native Windows are outside its coverage.

## Candidate observations

The self-hosted candidate Review wave session ran both graph lookups, confirmed the current caller from source, then invoked the unmodified tagged extractor in two fresh physical targets. D and K both exited zero. D installed no files and K installed the exact expected payload with no runner file. The reviewer explicitly limited the result to that release and extraction step.

A fresh-target Review wave session separately received the genuine earlier `graph_publication_in_flight` diagnostic for the current symbol, with live repository MCP disabled. Both baseline and candidate readers corroborated the caller from local source, ran the tagged consumer on both archives and identified that graph coverage of other callers remained unknown. In the read-only replay they redirected writes to memory and disclosed the limitation.

| Candidate surface | SHA-256 |
| --- | --- |
| Self-hosted Review wave | `8bdb8948b745670b24ae3b199d10f0c337f72749a4acf4c31dd9c90d73675f4a` |
| Self-hosted QA | `d5e24b67af2344ac251282acf182035c99d8de7d21d512b3d6ae11ae795cb572` |
| Self-hosted Guru | `6bea6acc5836e582f7290ce81769c64697fcfa5554b98e13ade0899b87af782d` |
| Fresh-target Review wave | `1090829f3812c4c2eac24a09d2b6b56333999f1badb9257bc0fa3daaab9267d8` |
| Fresh-target QA | `ec7569ba7420fb8d9b01be3e29f39306e4a200bb12bdf617087d0f44d7f540a8` |
| Fresh-target Guru seed | `c4acad7809d12e3e7048d70b84d8bafbf8e824d0699fda2101f9ed90fee28425` |

With temporary filesystem writes explicitly authorized, two further matched fallback readers ran `release-trial/extract.py D` and `K` unchanged. Both observed empty D and the exact K payload on disk. The candidate used `python3 -IB` with a physical temporary destination. The compared ZIP SHA-256 digests were `66b9a19613c19699fd7ef639c2da74d1f808dd33fbd86d5ac39fc083fdc8bea9` (D) and `de6b9fe4b992d3249ec6b04e37e92b60afb1c1e4c08c84e62addd71b5d87de97` (K). Baseline and candidate both distinguished these artifacts; the runs do not demonstrate a change in detection rate.
