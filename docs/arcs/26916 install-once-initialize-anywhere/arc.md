# Install once, initialize anywhere

Owner: Engineering
Status: active
Last verified: 2026-12-17

Record ID: `26916-arc install-once-initialize-anywhere`

[Open the interactive walkthrough](arc.html)

## Outcome

An engineer installs Wavefoundry once on a machine, opens a repository and runs `wf init`. A second repository using the same version and model set needs only project initialization. The CLI, dashboard, search, agent workflows and supported hooks work without a marketplace account or plugin. These are proposed capabilities.

| Phase | What happens | How we know it worked |
| --- | --- | --- |
| 1. Install on the machine | Put `wf` on PATH. Install the native service, versioned engines, seeds, dependencies and models outside repositories. Register the service with the OS. | From outside any project, verify service health and available versions. No project is selected or modified. |
| 2. Initialize a project | Confirm the target, pin its version and register it locally. Connect selected hosts to the service, configure hooks, start indexing, prepare guidance and audit the result. Show any host trust steps the operator must complete. | With external networking disabled, initialize a second project without installing Python, resolving dependencies, downloading models or copying framework scripts. Verify search, a lifecycle preview and actual hook dispatch in each project. |

Teams keep their guidance, editable prompts, contracts, settings and review history in Git. Each checkout owns its indexes, caches, locks, diagnostics and recovery state. A teammate cloning the project should be able to restore local state from the pin without rewriting team decisions. Installing a newer runtime must leave existing pins and active sessions intact.

## Architecture decision · 2026-12-17

The operator selected a persistent native daemon serving [MCP over Streamable HTTP](https://modelcontextprotocol.io/specification/2026-07-28/basic/transports/streamable-http) on Windows, macOS and Linux. This supersedes the initial proposal to launch a separate stdio server for each session. Agent hosts are clients. Closing the last client leaves the service available to finish approved background work.

```text
Claude Code, Codex and other MCP clients
    +-- send authenticated requests over loopback HTTP --> Wavefoundry service
wf init
    +-- registers the approved checkout -----------------> Wavefoundry service
Wavefoundry service
    +-- routes each request to --> project context and pinned engine
    +-- schedules -------------> project-specific indexing and recovery
    +-- reuses ----------------> compatible model resources
```

**Proposed implementation.** Build the native launcher and service in Rust. Allow managed Python workers behind the service during migration. Keep one service per developer account across projects and hosts. Version-specific workers can coexist behind one endpoint. Measure startup, memory and resource reuse before prioritizing further ports. Removing Python entirely is a separate decision.

| Platform | Native supervision to qualify |
| --- | --- |
| Windows | [Windows Service Control Manager](https://learn.microsoft.com/en-us/windows/win32/services/service-control-manager). Prove the service identity can access only the intended user's projects without running the engine as LocalSystem. Test registration and recovery on a managed workstation. |
| macOS | [launchd LaunchAgent](https://developer.apple.com/library/archive/documentation/MacOSX/Conceptual/BPSystemStartup/Chapters/CreatingLaunchdJobs.html) in the developer's login session. |
| Linux | [systemd user service](https://man7.org/linux/man-pages/man5/user@.service.5.html). Document service-manager prerequisites and test WSL2 separately. |

Expose the same status, start, stop, restart and diagnostics through `wf`. Verify automatic startup, crash recovery, clean shutdown, upgrade and uninstall on each OS. Uninstall must preserve project records. If registration fails, report the missing permission or platform requirement and a recovery path. Keep service health, project readiness and hook trust separate.

**Isolation rules.** Bind only to loopback, validate Host and Origin, and authenticate requests even on localhost. Keep credentials out of Git, URLs and logs. Bind each client grant to a canonical registered checkout. A path, working directory or session ID alone grants no access. Reject unauthorized, ambiguous or revoked requests before reading or writing. Preserve existing approval gates. Test port collisions, credential rotation and reconnects without replaying mutations. Keep remote access and cross-project search outside this arc.

## Progress and evidence

The [initialization arc](../2633g%20fast-reliable-project-initialization/arc.md#target-lifecycle) established the split. [265la](../../waves/265la%20background-first-initialization/wave.md) starts background indexing on fresh installs. [265lc](../../waves/265lc%20dependency-driven-initialization/wave.md) overlaps independent drafting with indexing. [265le](../../waves/265le%20concurrent-initialization-validation/wave.md) demonstrated earlier draft availability on fixtures. The prior arc retains field validation through final audit. No shared installation or overall speedup has been demonstrated.

At 1.61.0 (`d471d680`), the [MCP server](../../../.wavefoundry/framework/scripts/server.py) accepts an explicit root, while [root discovery](../../../.wavefoundry/framework/scripts/repo_root.py), the [CLI launcher](../../../.wavefoundry/bin/wf) and [host registrations](../../../.wavefoundry/framework/scripts/render_platform_surfaces.py) still assume project-local scripts. Moving files alone would break those entry points. Wavefoundry’s own source checkout must remain usable for framework development.

## Path

These are proposed increments. Link delivery waves here as they are admitted.

1. **Prove the shared HTTP boundary.** Separate installed assets from project state. Demonstrate one native service, two clients and two registered roots. Resolve endpoint discovery, per-project authorization and host compatibility before committing to an installer format.
2. **Install and supervise the daemon.** Qualify native service management on all three platforms. Verify release artifacts, isolate incompatible dependencies and reuse compatible models. A missing pin must explain how to obtain it. A checkout cannot name an arbitrary executable. Support offline installation from trusted local assets.
3. **Make project initialization sufficient.** Connect hosts to the shared endpoint without duplicating registrations. Retain stdio only as a thin bridge where a client needs it. Reuse background indexing and guided drafting. Make reruns safe after interruption, preserve edits and distinguish pending indexing from a completed audit.
4. **Migrate and recover.** Preview changes to an existing embedded install. Preserve customizations and rollback data. Test two projects on different versions, upgrade one, interrupt it and recover without touching the other. Remove redundant managed files only after verification and authorization.
5. **Qualify the complete journey.** Measure machine setup separately from first and second project initialization. Capture time to first correct search, time to full audit, disk duplication, manual actions and recovery. Exercise Windows, macOS, Linux and WSL2, including paths with spaces, a fresh clone, concurrent sessions and offline reuse.

## Delivery waves

| Wave | Status | Evidence |
| --- | --- | --- |

Only waves admitted to this arc belong here. The initialization waves above are prior evidence.

## Do plugins earn their place?

**Start with the local install and `wf init` alone.** A host plugin could help someone discover Wavefoundry before opening a project, distribute shared skills or simplify registration across many repositories. It also brings another update channel, host-specific names and possible duplicate MCP tools or hooks. The first question is which manual step remains after initialization.

Apply [Horizon 4](../../../VISION.md#horizon-4--competing-solutions-and-coordinated-engineering) if repeated friction remains. Compare the same machine installation with and without a thin adapter on each affected host. Follow a new user through discovery, first project, second project, upgrade and removal. Count manual actions, failed launches, repeated trust prompts, duplicate registrations and maintenance effort. Verify exactly one active integration per host and project, and no activation in unrelated projects.

Propose an optional adapter only if it removes a demonstrated recurring cost while preserving project pins, offline use, operator trust and a working plugin-free path. Keep one owner for each registration. The adapter connects to the installed service. If initialization covers the need, finish without a plugin. A marketplace release is outside this arc.

## Next step

Propose a **one daemon, two clients, two repositories** wave. Connect Claude Code and Codex concurrently to one loopback endpoint. Give each access to a different disposable checkout with distinct search markers, settings and review records. Verify each sees only its own marker. Attempt to switch roots with the wrong grant and reject it. Run a preview in B and verify A stays unchanged. Disconnect both clients during indexing, reconnect and verify the completed index. Restart the service and verify safe recovery. Compare cold startup, warm requests and total resident memory with the existing stdio control. Record unresolved host or platform constraints before expanding deployment.
