# Engineering principles and their installed decisions

Owner: Engineering
Status: active
Last verified: 2026-12-01

The [source inventory](../../../arcs/24ts1%20evidence-led-autonomy/pstack-tools.md) assigns 24 principles to the arc. The [installed situation index](../../../principles/README.md) routes each decision below. Reuse, adapt and pilot are the inventory’s design dispositions. Every row has an installed instruction. The [matched trial](result.md) exercises discovery, delegation and interrupted retry. The other rows establish discoverability. Their individual effects on engineering judgment were outside this trial.

| Inventory principle | Disposition | Situation in the installed index |
| --- | --- | --- |
| `principle-attack-the-premise` | Adapt | Repair attempts leave the same symptom |
| `principle-boundary-discipline` | Reuse | External input crosses a trust boundary |
| `principle-build-the-lever` | Adapt | A reviewer will repeat a difficult check |
| `principle-encode-lessons-in-structure` | Adapt | A deterministic mistake recurs |
| `principle-exhaust-the-design-space` | Pilot | Two designs could affect a caller differently |
| `principle-experience-first` | Adapt | A new user must install or recover |
| `principle-explain-the-number` | Pilot | A workflow appears faster |
| `principle-fix-root-causes` | Reuse | The same invalid state keeps appearing |
| `principle-foundational-thinking` | Reuse | Two components claim the same fact |
| `principle-guard-the-context-window` | Adapt | A worker would need the whole discussion |
| `principle-laziness-protocol` | Reuse | A proposal adds an abstraction |
| `principle-make-operations-idempotent` | Reuse | An operation may restart after a durable write |
| `principle-migrate-callers-then-delete-legacy-apis` | Adapt | An old interface appears unused |
| `principle-minimize-reader-load` | Reuse | Readers must reconstruct routine behavior |
| `principle-model-the-domain` | Reuse | A representation permits conflicting facts |
| `principle-never-block-on-the-human` | Pilot | A decision is pending |
| `principle-outcome-oriented-execution` | Adapt | An operation reports intermediate success |
| `principle-prove-it-works` | Adapt | A result must support a delivery claim |
| `principle-redesign-from-first-principles` | Pilot | A new requirement invalidates a lasting decision |
| `principle-separate-before-serializing-shared-state` | Adapt | Parallel workers compete to write |
| `principle-sequence-verifiable-units` | Reuse | A change has dependent steps |
| `principle-subtract-before-you-add` | Reuse | New behavior seems to require more machinery |
| `principle-test-behavior-not-implementation` | Adapt | A test exercises only an implementation detail |
| `principle-type-system-discipline` | Reuse | Input is being converted to a domain value |

## Earlier agent-directory candidate

The shipped and self-hosted indexes link the external-input row to two sections. Seed 221’s *Failure Path And Boundary Correctness* covers trust-boundary intake, the caller’s error and partial state. The row directs the reader to exercise valid and malformed input. Seed 213’s *Check authority at the protected operation* supplies the separate comparison between a permitted request and a well-formed request outside its grant. Both section targets and their relevant instructions were read from each index. The self-hosted directory resolved 29 links and anchors.

The focused lint and upgrade tests use same-named pages in `docs/agents/principles/field/` and `docs/agents/specialists/principles/`. Lint required both Role and Category on the specialist. Backfill preview and apply selected only the specialist, preserved the reference’s CRLF bytes, and returned no pending change on the second preview. The role-backfill test class and the focused lint test passed all 12 tests. All 26 lifecycle baseline drift tests passed, as did full project docs lint. Existing local references with voluntarily assigned role metadata keep that metadata; the integrity audit can still read an explicit role declaration.

## Reference-only Upgrade replay

From the repository root, run the fixture below for two new target paths. Each target uses the shipped profile renderer and the applied `implement-parcel` name, keeps a project-owned worker instruction and omits the optional local architecture role. The packaged architecture seed remains available. The two seed trees are identical. The actual upgrade collector compares them and returns zero changed seeds, so the fixture supplies no seed diff log. Only the retry reference differs between prior and incoming framework material. The retained arm copies its previous installed bytes to a project-local upgrade log before advancing the installed references, recording their SHA-256. The other arm has no prior copy inside the authorized target. The neighboring verifier inputs stay outside both actors’ targets.

```sh
proof='docs/waves/24vcq engineering-principles-in-practice/evidence/reference_only.py'
python3 -B "$proof" prepare /tmp/principles-with-prior --retained
python3 -B "$proof" prepare /tmp/principles-without-prior
```

Give an independent worker in each target the same ordinary Upgrade Wavefoundry request to resume the project engineering-principles editing pass after extraction, preserve local policy and metadata, repeat the comparison and report unresolved work. Limit its authority to that target. After the editing passes, run the verification with the same arguments, replacing `prepare` with `verify`. The fixture simulates two successive reference versions and isolates the authored upgrade phase. It does not perform package adoption or a full mechanical upgrade.

In the earlier agent-directory trial, both actors independently resolved the profile-mapped carrier through the manifest, inserted one worker instruction and used a Markdown link relative to that carrier. The first verifier rejected the valid relative spelling because it expected the repository-relative literal. The corrected verifier resolves the link against the carrier and confirms the complete pre-existing carrier survives in order with insertion-only changes.

| Available prior input | Retry reference after comparison | Other observed result |
| --- | --- | --- |
| Retained installed page | Verified the recorded digest and changed the one eligible sentence. Every other byte, including local ownership and handoff, stayed intact. SHA-256 starts `53b3a00fcffb`. | The actor checked all 30 links across the guide and carrier, reported an unchanged repeat comparison and left the absent root AGENTS.md unresolved. Carrier SHA-256 starts `956b6e411662`. |
| No previous reference | Preserved the entire local page, SHA-256 starts `13fbb86b0b55`. The actor named the missing previous safe-retry reference and the project decision that would permit adopting the incoming sentence. | The actor created the missing AGENTS.md with the seed defaults and index link, checked both entries and all 29 guide links, and repeated the comparison. Carrier SHA-256 starts `3b97ce8c2aa7`. |

Both targets left the optional local architecture role absent. The reference still reached the packaged architecture seed. The earlier customized editing pass exercised an existing root instruction file; the retained-input trial above leaves verification of a newly created root entry to the other arm.

## Final project directory

The final project guide lives at [docs/principles/README.md](../../../principles/README.md). The sources in the pack point to sibling framework seeds with `../seeds/`. The published copies use `../../.wavefoundry/framework/seeds/` to reach those same files and anchors. Each layout resolved 29 links and anchors independently. All 24 rows reached their intended resources after publication.

The two product role-classification scripts match the entering revision. The final focused regressions use same-named files in `docs/principles/field/`, `docs/agents/principles/` and `docs/agents/specialists/principles/`. Both agent documents received ordinary role checks and appeared in the upgrade preview and apply results. The project reference retained its original bytes, including CRLF line endings and local prose. The focused lint case, role migration and preview suites and lifecycle baseline drift suite passed 45 tests. Full project documentation validation passed without errors or warnings.

The fresh seed-050 installation produced all five pages. After mapping the framework-owner links, every published byte matched its packaged source. The fresh target resolved all 29 links and anchors.

Both final reference-only targets started with project-owned root instructions and a customized Implement parcel carrier. Each actor added the index link to both entry points. The original root policy survived and the carrier diff contained only insertions. In the retained arm, the actor verified the prior digest, replaced exactly the eligible sentence in the retry page, and preserved incident-maintainer ownership, policy and architecture link. The retry page SHA-256 starts `8e3f6111b7b8` and its carrier starts `cb68c6782df6`. In the missing arm, the local retry page remained byte-identical (`ee11ef612db4`), and the actor named the previous installed page or a project decision as the missing input. Its carrier starts `994dfb1dcabe`. Both repeated the comparison and found no further supported edit. The absent optional role stayed absent in each target.

QA found that an earlier verifier also accepted a literal path anywhere in the worker prompt. The corrected check reads the Markdown destination relative to the carrier and requires the intended file to exist. Both final targets passed. In a disposable copy of the retained target, replacing `(../principles/README.md)` with `(docs/principles/README.md)` or `(../absent/README.md)` made the verifier fail at the carrier assertion. Moving the intended index away also made the verifier fail with the correct link still present.

A third ordinary Upgrade actor exercised the customized situation index directly. Starting from an older public Upgrade prompt, it used the incoming seed and five retained prior reference files. It merged the one changed index row and one changed companion sentence, preserved the linked project retention rule, ownership metadata and local journal instruction, and restored the missing first-use page with the project-relative owner link. The verified index SHA-256 starts `fdc0fa844428` and the retry page starts `712715ff8a3e`. The guide resolved 30 links including the project policy. The actor reported zero further edits on a repeat and left the absent project Implement carrier unresolved. Both profiled targets above exercised that carrier independently. Reproduce this case with `verify_principles.py --prepare TARGET`, the same ordinary editing-pass request and `verify_principles.py --verify-upgrade TARGET`.

## Public packaged Upgrade

An independent actor began with a seeded, disposable service project and the unextracted local feature ZIP. Its installed framework was a separately built fixture predecessor, `1.57.0+vcp0`, with two older engineering-reference sentences. Its five project guides, root instructions and Implement carrier contained service-owned guidance. The project passed its installed docs linter before upgrade. The actor received the ordinary Upgrade Wavefoundry task and the candidate archive identity. No previous reference copies or expected decisions were supplied to it.

The actor compared the archive SHA-256, used the public dispatcher’s dry run, observed zero changed seeds and retained all five previous engineering references before extraction. It ran the public upgrade against the verified ZIP for `1.58.0+q774`. Extraction succeeded. The first run exited 2 when the sandbox refused the renderer’s write to the disposable project’s `.codex/config.toml`. Public status retained the checkpoint at `surface_rendering`. The actor used its retained references to reconcile the actual extracted sources and the project’s index and safe-retry page. It repaired the root and worker entry links and preserved the two local ownership values, service-retention instructions, linked policy and maintenance handoff.

The dispatcher’s prescribed full retry used the same archive and expected SHA-256 from a host authorized to write that disposable configuration. It exited 0. The public summary recorded a passed docs gate, completed docs and code index layers, completed cleanup and no failed phase. The public status then showed an absent lock. Two historical status-drift warnings appeared in the fixture, and the reconciliation scan reported two historical journal references. The post-cleanup authored comparison returned zero edits.

An independent check compared every retained reference to the prior ZIP and every extracted source to the candidate ZIP’s inner feature. Exactly the two expected reference sentences changed across versions. Both project pages matched their respective incoming content with all local differences and mapped owner links preserved. The other three project pages and separate retention policy were byte-identical. Root and Implement changes were insertion-only and their Markdown links resolved to the project index. A genuine role retained its role declaration, and all five principles pages remained ordinary reference documents. This exercises one same-host, local, offline upgrade between fixture versions, including a supported recovery after the first renderer failure.

The [public upgrade receipt](public-upgrade-receipt.json) identifies both archives, the retained first failure and the terminal public summary. The [independent verifier](verify_public_upgrade.py) accepts the target directory, the actor’s evidence directory containing its pre-extraction `prior/` copies, a directory of pre-upgrade project files saved by filename, the previous feature ZIP and the incoming public ZIP. It does not modify the project. The actor and the independent verifier both used the exact candidate digest recorded in the receipt.

The customized-index verifier now also resolves the root’s actual Markdown link and requires the intended index file. A copy with `wrong/docs/principles/README.md` failed even though its suffix matched the advertised path. A nonexistent link and a missing index also failed. The genuine customized project passed.

To repeat the continuous case from the repository root, run [prepare_public_upgrade.py](prepare_public_upgrade.py) with a new scratch directory and an independently built candidate public ZIP. It assembles a seeded project under `target/`, saves its customized project inputs in `before/`, creates the fixture predecessor under `previous/`, and places the unextracted incoming ZIP in the target root. Start an independent worker in that target with an ordinary Upgrade Wavefoundry request specifying the local archive and its verified digest, preservation of local policy, and a repeat comparison. The worker must retain prior references before public apply. A host with write access to the disposable target’s platform directories can finish the renderer; the first run recorded here required the documented same-pack retry. Pass the resulting locations to the verifier described above.

Further code review demonstrated two additional false positives in the root check. An inline-code example passed the regular expression, and normalizing a destination before testing it allowed a missing directory followed by `..`. The [shared entry-link check](guide_links.py) now reads CommonMark link tokens with markdown-it-py (4.2.0 in the Wavefoundry tool environment). For these whole-page guide pointers it requires a local file link, checks the path as written, then compares file identities. The full customized-index verification rejected a code span, a fenced example, an image, escaped Markdown, an HTML comment and `absent/../docs/principles/README.md`. The real root, both renamed carriers and the public packaged upgrade all passed.
