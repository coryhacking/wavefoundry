# Qualify the Windows launcher and Python diagnostic

Spec ID: `24l9d-bug validate-native-windows-python-launch`
Spec Status: `implemented`
Owner: Engineering
Status: implemented
Last verified: 2026-11-28
Wave: 24l54 windows-launch-and-checkout

## Rationale

C1 reports a second launch or garbled command when upgrade replaces a running batch file. Source inspection confirms post-dispatch commands, and existing tests protect failed-launch diagnosis. C2 points to the PowerShell diagnostic's exact Int32 check. This host has neither cmd.exe nor PowerShell; the Windows incidents and numeric types returned by each engine remain unverified here.

## Product Intent

Windows operators can invoke a self-upgrade once and receive an accurate exit status or interpreter diagnosis. AC-1 distinguishes a real launcher defect from a suspected one; AC-2 and AC-3 establish the behavior on native hosts. This supports dependable delivery in Horizon 1.

## Requirements

1. Qualify the released launcher using native cmd.exe in an isolated checkout. Replace its batch file with a different-length rendered version during child execution, count invocations, and capture stdout, stderr and process exit status. If observed behavior already meets the contract, retain the launcher and the regression evidence.
2. When reproduction shows a dispatch defect, make the smallest change to the canonical renderer and generated shim that gives one invocation and preserves the exact child exit code, quoting and working directory. Retain the missing-python3, WindowsApps alias and unstartable-interpreter diagnoses.
3. Have the diagnostic accept nonnegative integral Int32 and Int64 JSON version components. Preserve the Python 3.11 minimum, bounded interpreter probe and rejection of absent, string, fractional and malformed identities.

## Scope

C1 is reproduction-first. C2 covers the probe identity parser. No new process manager, interpreter installation or execution-policy override. Native Windows execution is a delivery dependency for the native claims.

## Acceptance Criteria

- [~] AC-1: A native cmd.exe replay records old/new file identity and a single invocation after the supported remedy, or demonstrates that the released version already passes. Exercise success and ordinary nonzero exits with paths containing spaces. *Status: Post-release native Windows qualification deferred by operator. A maintainer must replay live cmd.exe replacement before choosing a dispatcher repair.*
- [~] AC-2: A working Python returning a nonzero result propagates its exit code. A missing, aliased or unstartable python3 produces the corresponding diagnosis. A template-only match cannot establish native behavior. *Status: Post-release native Windows qualification deferred by operator. The installed user can report an actual upgrade transcript. Controlled failure cases remain a maintainer check.*
- [~] AC-3: A valid Python identity resolves under Windows PowerShell 5.1 and PowerShell 7 using their actual ConvertFrom-Json results. Too-old, negative, string and fractional version controls retain their expected diagnoses. *Status: Post-release native Windows qualification deferred by operator. Collect installed diagnostic results under PowerShell 5.1 and 7 and run malformed-identity controls in a maintainer checkout.*

## Tasks

- [~] Build a disposable native launcher and interpreter-probe fixture and run the released behavior first.
- [x] Apply the smallest verified launcher repair if needed, reconcile the generated shim, and correct the integral version validation.
- [~] Run native controls plus the existing portable renderer tests. Record engines, architecture, exit codes and any unavailable coverage.

## Agent Execution Graph

The implementer reproduces the baseline, changes the canonical owner and reconciles its public surfaces. QA checks the public behavior and negative controls. Docs-contract reviews guidance read-only; the implementer owns relevant documentation updates.

## Serialization Points

- `.wavefoundry/framework/scripts/render_platform_surfaces.py`
- `.wavefoundry/framework/scripts/diagnose_python.ps1`
- `.wavefoundry/bin/wf.cmd`
- `.wavefoundry/framework/scripts/tests/test_python_diagnostic_windows.py`
- `docs/references/native-windows-support.md`

## Affected Architecture Docs

Update `docs/references/native-windows-support.md` and the relevant checkout or diagnostic guidance in `docs/contributing/build-and-verification.md`.

## AC Priority

| AC | Priority | Rationale |
| --- | --- | --- |
| AC-1 | required | Public outcome. |
| AC-2 | required | Compatibility and authority. |
| AC-3 | required | Failure or repeat behavior. |

## Progress Log

| Date | Update | Evidence |
| --- | --- | --- |
| 2026-11-28 | Implementation readback. Preserve the released dispatcher pending native reproduction. Accept the two supported JSON integer widths and supply the Windows end user with isolated zero, nonzero, failed-launch and identity controls. | The operator deferred the native run until after release. Source and portable renderer checks run here. |
| 2026-11-28 | Reviewed the field report against the current tree. | Baseline and limits in Rationale. |
| 2026-11-28 | Implemented the two-width identity check and standalone qualification file. The native claims await field execution. | Eleven portable renderer tests passed. The five native tests skipped on macOS. The public command returned exit 2 for unavailable prerequisites. A portable child-process replay verified the fixture and detected duplicate calls, wrong status and garbled output. |
| 2026-11-28 | Native launcher and interpreter fixtures are delivered. The combined fixture-and-execution tasks and all three native acceptance criteria stay open until the Windows end user runs the released shim and both engines. | The operator directed post-release native execution. The readied requirements retain their original wording. |

## Decision Log

| Date | Decision | Reason | Alternatives |
| --- | --- | --- | --- |
| 2026-11-28 | Planner selected the scoped change. | Prefer a reproduction-led dispatch repair. A one-line exit discards the existing failed-launch diagnosis; a parenthesized block can expand ERRORLEVEL too early. Preserve both outcomes and choose syntax against the native fixture. | Retain current behavior. |

## Risks

Native capacity may be unavailable at delivery. Keep the native ACs open until observed; portable source pins alone cannot clear them.
