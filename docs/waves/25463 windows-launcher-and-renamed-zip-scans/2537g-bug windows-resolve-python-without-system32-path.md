# Resolve Python from native Windows agent shells

Spec ID: `2537g-bug windows-resolve-python-without-system32-path`
Spec Status: `implemented`
Owner: Engineering
Status: implemented
Last verified: 2026-12-03
Wave: 25463 windows-launcher-and-renamed-zip-scans

## Rationale

The Waveforge field report found a valid Python 3.14 interpreter in a Claude Code tool shell. The launcher reported Python missing until the operator added a Windows-form System32 entry to PATH. Stock 1.58.0 also calls `where.exe` by bare name after changing to the project root. Source review confirms the failure path. Native Windows replay remains unverified.

## Product Intent

A native Windows operator can run the project launcher when Python is available on PATH and System32 is missing from PATH. A genuinely missing interpreter still produces the existing recovery guidance.

## Requirements

1. Use the quoted System32 copy of `where.exe` when `SystemRoot` is defined and the copy exists. Restrict interpreter lookup to PATH. When the system copy is unavailable, search PATH directly using cmd built-ins, including for the diagnostic `python.exe` candidate. Never execute another copy of `where.exe`.
2. Use the same resolved `python3.exe` for the Store-alias probe and the dispatcher. Preserve exit codes, the project working directory, argument forwarding and the existing diagnostic for a missing interpreter. The generated MCP command remains `python3`.
3. Record the native downstream verification recipe for both branches and mark native execution as pending until observed.

## Scope

The cmd launcher, renderer tests and native Windows support guidance are in scope. The POSIX launcher, MCP registration and agent shell environment are outside this spec.

## Acceptance Criteria

- [x] AC-1: Renderer tests pin a full-path System32 lookup and a built-in PATH fallback for both discovery and the hint. The old rendered launcher fails these checks.
- [x] AC-2: Renderer tests pin use of the discovered interpreter at every probe and launch, the Store-alias guard, and the existing CLI exit propagation and missing-Python message.
- [x] AC-3: Native Windows guidance gives a downstream verification procedure from the agent shell and states the limit of renderer evidence.

## Tasks

- [x] Implement Windows launcher discovery and regenerate the tracked cmd launcher.
- [x] Update the structural regressions and run the launcher tests.
- [x] Document downstream Windows verification.

## Agent Execution Graph

One launcher implementation and verification sequence. The sibling scanner spec shares no code paths.

## Serialization Points

- `.wavefoundry/bin/wf.cmd`
- `.wavefoundry/framework/scripts/render_platform_surfaces.py`
- `.wavefoundry/framework/scripts/tests/test_render_platform_surfaces.py`
- `docs/references/native-windows-support.md`

## Affected Architecture Docs

The launcher still delegates to the same CLI. Record operational verification in the native Windows support reference.

## AC Priority

| AC | Priority | Rationale |
| --- | --- | --- |
| AC-1 | required | Discovers Python from the affected shell. |
| AC-2 | required | Keeps discovery consistent with actual execution. |
| AC-3 | required | Enables the affected operator to verify after release. |

## Progress Log

| Date | Update | Evidence |
| --- | --- | --- |
| 2026-12-03 | Confirmed stock code and field workaround. | 1.58.0 rendered launcher and downstream report. |

| 2026-12-03 | Updated and regenerated the launcher. Renderer checks passed and rejected the released bare-helper output. Native execution remains a downstream check. | RenderBinLaunchersTests, 12 passing tests, and a same-test 1.58.0 renderer control. |

| 2026-12-03 | Repaired the venv-layout census to recognize the two exact launcher PATH diagnostic lines. Independent scratch controls still reject hardcoded venv paths inside and outside the batch string and the same hints in a different script. | test_venv_bootstrap.py, 47 passing tests, including all three census checks. |

## Decision Log

| Date | Decision | Reason | Alternatives |
| --- | --- | --- | --- |
| 2026-12-03 | Prefer System32 and search directly for Python when discovery needs a fallback. | The operator explicitly chose the System32 path and a manual PATH fallback. | A bare helper repeats the observed dependency. A System32-only failure would strand a shell where Python is otherwise usable. |

## Risks

Renderer tests cannot prove native cmd behavior. Downstream QA must exercise both resolution branches in the actual agent shell, including quoted paths and a missing-Python control.
