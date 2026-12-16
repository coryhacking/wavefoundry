# Windows upgrade from 1.35.0 to 1.59.0

Owner: Engineering
Status: active
Last verified: 2026-12-07

Two reproducible defects need behavior changes. The Windows interpreter-selection report needs actionable guidance and native qualification. The two reported runtime fixes are present in the released pack. Older runners still need a supported route across the pack-staging fix.

## Evidence boundary

Validation used the local 1.59.0+q7yp distribution, which identifies source commit f147732a and has SHA-256 `875f9fb2304b9e55237f31719025d2a76a4345b47b00701088256b5a5ea247da`. The old runner came from tag v1.35.0 (VERSION 1.35.0+py0a). Tests ran on macOS using temporary projects, controlled Windows stat and descriptor behavior, and the current setup reconciliation fixtures. The reporter supplied the native Windows observations. The original downstream checkout and a native Windows terminal were unavailable. These probes exercise the affected phases separately.

## WF-1 — Migrate registered prompts without losing project edits

**Fix the migration and lint.** In a disposable project, the released platform renderer received five old public prompts, their agent bodies, and a manifest registering them under `public_prompts[].path`. Two renders both returned 0 with empty output. The five old prompts survived. Three new files appeared alongside the originals: add-spec-to-wave, remove-spec-from-wave and close-spec. Neither plan-spec nor implement-spec appeared. The released docs linter returned 1 and named both missing paths. It gave no old-layout diagnostic. The fixture was a minimal project and also produced unrelated lint errors.

The shared reader recognizes only `public_prompt_surface[].doc`. The manifest writer also updates only that collection. A reader-only change can therefore move project files and leave stale registrations behind. The `public_prompts` key in project statistics is an output count derived from the modern collection. The self-hosted manifests at v1.9.8 and v1.35.0 both use the modern layout. The downstream layout is confirmed as an input to handle; its origin as an official historical format is unproven.

Normalize unambiguous legacy entries and preflight the entire move before publishing a manifest conversion or creating missing baselines. Preserve project phrases, custom aliases, unrelated metadata and prompt/body bytes. Report ambiguous mixed layouts, duplicate destinations, malformed registrations and conflicting files with their relative paths. Lint should identify the legacy manifest and the supported repair. A partially repaired project whose paths already use the new names still needs its manifest handled.

**Acceptance evidence.** With a modern registration as a positive control, the released migration preserved the bytes of all five prompts and their agent bodies, kept the tested custom aliases, and wrote nothing on a second run. A byte-identical destination converged. A differing close-spec destination caused a named conflict and left the fixture snapshot intact. Qualify the same cases through the legacy upgrade and renderer, including differing agent bodies. Re-run the docs gate. The reporter's manual resume recovered their project; deleting the three old copies is only defensible after comparing their project-specific contents.

## WF-2 — Recover a failed setup over a proven completed parent

**Fix setup recovery and its diagnostics together.** The current test suite explicitly expects changed framework bytes to be refused above a completed receipt. A separate disk-backed fixture forced setup into its checkpoint-writing phase, exited before storage preparation, and left a complete receipt byte-identical. Its ID and digest matched the saved completed parent. Inspection succeeded before a framework edit and refused afterward with `storage_setup_source_changed`. The released source contains the same fingerprint guard. Changes to fingerprinted framework inputs trigger it; the fingerprint excludes certain transient files.

The existing pre-staging exception covers a specific incomplete receipt shape. A completed parent beneath a new failed attempt is a different case. The earlier 23xor change addressed wording while preserving recovery guards. For the validated failed-phase fixture the readiness reader offered a setup retry, which the setup owner then refused. The reporter's exact SessionStart wording is credible, but the supplied fields alone did not reproduce it. Qualify readiness, the launcher and the session notice together.

Allow a fresh setup attempt only after the owner proves that no pending storage work would be abandoned. Verify setup ownership, absence of an archive, repository and index identity, a failed attempt, the current completed receipt's ID and digest against the recorded parent, and absence of staged work or another publisher. Repeat that decision under the existing locks before updating a checkpoint. Preserve the completed receipt and storage. If proof is absent, name the relative checkpoint and receipt paths, the failed condition and the supported recovery or maintainer escalation. Avoid suggesting a retry known to refuse.

**Acceptance evidence.** Test changed and unchanged framework bytes, an exact proven parent, a missing digest, changed receipt contents with the same ID, a different root, archive ownership, an active publisher, a genuinely incomplete migration and interrupted recovery. Keep the existing narrowly proven pre-staging recovery working. A generic discard flag or manual checkpoint removal based on matching IDs would skip these distinctions. The earlier recommendation to restore source bytes can be correct for in-flight storage work and circular for the reported pre-storage failure.

## WF-3 — Make the Windows interpreter choice actionable

**Address the usability gap and qualify the operator instructions on Windows.** The released renderer selects the first PATH-resolved python3.exe. The WindowsApps probe checks that it runs Python. A functioning Store 3.12 therefore remains selected even when another interpreter is installed as python.exe. The exact quoted 3.13 advisory matches v1.35.0. The local q7yp archive recommends 3.14 and still tells the operator to make it python3 on PATH. The emitting version on the reporter's machine is unverified.

Give separate instructions for a working older interpreter, a missing command, and a Store placeholder that fails to launch. Show the selected executable and version, how to identify the intended interpreter, and a supported way to make it visible as python3 to directly spawned processes. Link from the advisory to the native Windows guide and diagnostic. Account for both the legacy installer and the Python install manager. If local policy prevents the repair, give the existing IT handoff. Selecting py only inside wf.cmd could split the CLI from MCP and generated hooks. Copying an executable by hand worked for this reporter but has no established servicing or cross-host qualification.

**Acceptance check.** On Windows 11 as a standard user, install or provision the reported Store 3.12 and python.org 3.14 combination. Follow the instructions from a fresh PowerShell terminal. Record executable identity in the launcher, setup, a restarted MCP host and a generated hook. Check the no-launcher, missing-alias and Store-placeholder cases. If interpreter selection becomes a product feature, design it across those callers as a separate change. [Python's Windows installation documentation](https://docs.python.org/3.14/using/windows.html)

## Older runner and descriptor-mode feedback

**Pack identity — address the upgrade route in documentation.** With pack-format validation stubbed and a controlled difference only in open-handle ctime, the tagged 1.35 runner refused private staging and the q7yp runner staged the same fixture. Tests also cover real identity changes, same-kind ctime comparisons, cleanup and five-field proofs. The 1.36 changelog already explains that the installed runner handles staging. Give operators arriving directly from an affected release a discoverable, qualified route before the upgrade step. Do not publish blanket removal of ctime from the identity tuple: it alters same-kind checks and the recorded proof as well as the failing cross-kind comparison. Qualify the supported bridge or narrow backport through staging, resume and cleanup on Windows.

**Descriptor mode — retain the existing fix and regression coverage.** The q7yp archive contains the Windows descriptor-mode guard. The reporter completed setup with Python 3.14. Controlled tests exercise new files, executable-mode requests and existing files with differing modes. The remaining setup checkpoint issue is tracked under WF-2.

The focused current-tree run covering verified-pack identity, Windows contained writes, completed-parent refusal, digest mismatch and incomplete-state guards ran 26 tests successfully. That run validates specific mechanisms; end-to-end qualification on the reported Windows topology remains open.
