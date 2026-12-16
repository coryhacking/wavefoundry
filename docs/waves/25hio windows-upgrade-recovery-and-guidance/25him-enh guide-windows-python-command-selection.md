# Help Windows users select the Python visible to Wavefoundry

Spec ID: `25him-enh guide-windows-python-command-selection`
Spec Status: `planned`
Owner: Engineering
Status: planned
Last verified: 2026-12-07
Wave: 25hio windows-upgrade-recovery-and-guidance

## Rationale

A Windows 11 user installed python.org 3.14 and still saw an advisory when Wavefoundry ran Store Python 3.12. Both versions could run. The user copied an executable to change the result. That observation does not establish a supported repair across servicing updates or agent hosts. The report could not identify the version that emitted the quoted 3.13 recommendation. The current advisory points to 3.14 but leaves “make it python3 on PATH” unexplained. [WF-3 field triage](../../reports/windows-upgrade-1.35-to-1.59-triage.md#wf-3--make-the-windows-interpreter-choice-actionable)

## Product Intent

A standard Windows user can identify which Python Wavefoundry sees, decide whether to keep a supported older version and, when they elect to switch, verify that their intended Python starts every Wavefoundry entry point. AC-1 and AC-2 exercise the decision and the expected switch in a controlled Windows configuration. AC-3 establishes what the user can do when a command or repair is unavailable. This advances the [dependable-change horizon](../../../VISION.md#horizon-1--deliver-a-dependable-change) by tracing each caller and testing the documented decisions.

## Requirements

1. The runtime advisory must retain its nonblocking status for supported older Python versions, show the executing path and version, and direct Windows users to native guidance and the read-only diagnostic at paths available in the installed distribution. Preserve the shared-environment transition precautions.
2. From a new PowerShell terminal, the guide must distinguish a working older interpreter, an absent `python3`, and a WindowsApps placeholder that fails to execute. Show how to find candidate paths, execute each candidate to establish its identity and version, and diagnose a failure of unknown cause without guessing from the path alone.
3. Cover both legacy python.org installations and the Python install manager, including discovery without `py`. Describe the qualified, permitted standard-user steps for making an approved interpreter directly launchable as `python3`. Identify when the relevant installation offers no permitted route and give the existing IT handoff. No repair may require elevation, Store access, Developer Mode, policy bypass, a hand-copied executable or a session-local shell alias.
4. Preserve the host-visible `python3` minimum of 3.11. Give separate instructions for verifying the initial interpreter at each caller and recognizing any subsequent dispatch into the managed tool environment. Identify the result from a new terminal and fully restarted agent host.

## Scope

**In scope:** The advisory and its tests, a packaged Windows guidance section reachable from that advisory, the corresponding self-hosted Windows guide, and pre-release simulation and code-review evidence. Use the existing read-only diagnostic. Seed 011 owns the installation prerequisite; update its guidance pointer if necessary to reach the packaged instructions.

**Out of scope:** Choosing an interpreter automatically, changing discovery precedence in the launcher, changing MCP or hook registration, creating a shim, modifying workstation policy, or changing setup reconciliation or the supported Python floor.

## Acceptance Criteria

- [ ] AC-1: For a supported 3.12 invocation, a formatted advisory identifies its actual executable and version, presents keeping it as a supported choice, and points to guidance and a runnable diagnostic present in a disposable installed project. A reviewer can follow those pointers to instructions for both installation families.
- [ ] AC-2: Model a standard Windows user with working Store 3.12 and python.org 3.14. Exercise before/after command resolution against the shipped launcher, setup entry, rendered MCP registration and one generated hook. For each, record its actual command or configuration, simulated PATH/alias inputs, expected bootstrap executable and version, and observed fixture result. Include a terminal-only alias control that fails direct process selection. Independently review where the model substitutes for Windows and where the managed tool environment takes over.
- [ ] AC-3: Simulate missing py, missing python3, a failing Store placeholder and a working supported 3.12. Verify the diagnostic or permitted repair and the IT handoff on each applicable branch. Review the instructions against the two installer families. Identify OS, installer and policy behaviors inferred from code or documentation, and label the published Windows procedure as awaiting native confirmation.

## Tasks

- [ ] Trace the notice to the installed guidance, verify the current installer and install-manager procedures against upstream documentation, and identify the Windows assumptions to simulate.
- [ ] Draft the Windows instructions, the advisory pointer and focused tests for the user-visible advisory, preserving its structured fields and runtime-transition precautions.
- [ ] Execute the AC-2 and AC-3 fixtures and record sanitized inputs, expected selections, observed outputs, reviewer conclusions and remaining native checks.
- [ ] Reconcile the published guidance with the simulated results and independent code review and verify links and commands in the installed project.

## Agent Execution Graph

The implementer owns the advisory, guidance and fixtures. QA independently replays positive and negative controls. Reviewers trace each caller through its shipped entry point and reconcile the evidence with the published instructions.

## Serialization Points

- `.wavefoundry/framework/scripts/runtime_advisory.py`
- `.wavefoundry/framework/scripts/tests/test_runtime_advisory.py`
- `.wavefoundry/framework/README.md`
- `.wavefoundry/framework/seeds/011-install-wavefoundry-phase-1.prompt.md`
- `docs/references/native-windows-support.md`

Protect launcher selection code, MCP registration and generated hook configurations. The qualification report records observed behavior without changing those sources.

## Affected Architecture Docs

The existing startup and runtime contracts retain their behavior. Update the operational reference at `docs/references/native-windows-support.md` with the tested instructions and a link to the qualification record.

## AC Priority

| AC | Priority | Rationale |
| --- | --- | --- |
| AC-1 | required | The advisory is where the user first needs the repair instructions. |
| AC-2 | required | All four independently started callers must use the intended bootstrap Python. |
| AC-3 | required | Missing commands and blocked repairs need distinct actions. |

## Progress Log

| Date | Update | Evidence |
| --- | --- | --- |
| 2026-12-07 | Confirmed the current guidance text with a simulated 3.12 version passed through the advisory formatter. Native selection and repair remain unverified. | `.wavefoundry/framework/scripts/runtime_advisory.py`, WF-3 triage and the existing native Windows reference. |

## Decision Log

| Date | Decision | Reason | Alternatives |
| --- | --- | --- | --- |
| 2026-12-07 | Qualify instructions against the common host-visible command and link them from the advisory. | Planner selected the WF-3 guidance approach. A user can act on it where the advisory appears, and process-level evidence can distinguish a working repair from a terminal-only result. | A guide-only edit leaves the advisory without a route to help. Selecting through `py` inside the CLI would require a separate design for directly spawned hosts and hooks. |

## Risks

| Risk | Mitigation |
| --- | --- |
| A real workstation may differ in alias resolution, installer behavior or permissions. | State the expected result and supporting evidence. Track standard-user Windows confirmation after release. |
| Managed-environment re-execution could obscure the bootstrap interpreter. | Distinguish the expected initial process identity in each fixture and identify any managed-environment process separately. |

## Session Handoff

See `docs/agents/session-handoff.md` for current session state.
