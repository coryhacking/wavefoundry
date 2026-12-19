# Install once, initialize anywhere

Owner: Engineering
Status: active
Last verified: 2026-12-19

Record ID: `26916-arc install-once-initialize-anywhere`

[Open the interactive walkthrough](arc-install-once-initialize-anywhere.html)

## Outcome

An engineer installs Wavefoundry once per account. A team then guides an agent through learning a project and preparing its working instructions. A second compatible project reuses the installed runtime. A teammate joining an existing project restores local capabilities without rewriting team decisions. The CLI, dashboard, search, agent workflows and supported hooks work without a marketplace account or plugin. These are proposed capabilities.

| Phase | What happens | How we know it worked |
| --- | --- | --- |
| 1. Install on the machine | Put `wf` on PATH. Install the native service, versioned engines, seeds, dependencies and models outside repositories. Register the service with the OS. | From outside any project, verify service health and available versions. No project is selected or modified. |
| 2. Onboard a project | A prompt, guided application or CLI can start the same resumable workflow. Confirm the target, pin the engine, connect hosts and start indexing. Agents draft project instructions from evidence. Maintainers resolve gaps and review changes before the final audit. Show any host trust steps the operator must complete. | With external networking disabled, initialize a second project without installing Python, resolving dependencies, downloading models or copying framework scripts. Verify search, a lifecycle preview and actual hook dispatch in each project. |

Teams keep their guidance, editable prompts, contracts, settings and review history in Git. Each checkout owns its indexes, caches, locks, diagnostics and recovery state. A teammate cloning the project should be able to restore local state from the pin without rewriting team decisions. Installing a newer runtime must leave existing pins and active sessions intact.

## What changes

Today, adding another repository means managing another copy of the runtime. The proposal separates what the developer installs from what the team decides. A checkout can keep its working version while another tries an upgrade.

| Responsibility | Today | Proposed |
| --- | --- | --- |
| Developer account | Each checkout carries framework scripts | Install the CLI, service and compatible engines once |
| Agent session | A client launches its own stdio server | Clients connect to the account’s service with separate project grants |
| Project team | Setup combines runtime preparation and project guidance | Review the project pin, prompts, contracts and host settings together |
| Checkout | Local index, locks and recovery data | Keep these separate even when projects share installed files |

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

**Isolation rules.** Bind only to loopback, validate Host and Origin, and authenticate requests even on localhost. Keep credentials out of Git, URLs and logs. Bind each client grant to a canonical registered checkout. A path, working directory or session ID alone grants no access. Reject unauthorized, ambiguous or revoked requests before reading or writing. Preserve existing approval gates. Test port collisions, credential rotation and reconnects without replaying mutations. Keep remote daemon access and unrestricted cross-project search outside this arc. A separately authorized contract can be imported into the consumer’s own index.

## Decisions and alternatives

| Choice | Direction | Cost or reason to reconsider |
| --- | --- | --- |
| Service lifetime | Selected · One persistent service per account over loopback HTTP | Compared with stdio, the service needs authentication, supervision and reliable recovery |
| Rust migration | Proposed · Start with the native launcher and daemon | Retaining Python workers adds packaging work. Port more only when measurements justify it |
| Isolation | Proposed · Start with a worker per checkout and engine version | Separate workers consume memory. A shared OS account still needs stronger containment for hostile code |
| Host plugins | Open · Test the ordinary installation first | Add an adapter only if it removes recurring setup friction without duplicating registrations |

## Progress and evidence

The [initialization arc](../2633g%20fast-reliable-project-initialization/arc.md#target-lifecycle) established the split. [265la](../../waves/265la%20background-first-initialization/wave.md) starts background indexing on fresh installs. [265lc](../../waves/265lc%20dependency-driven-initialization/wave.md) overlaps independent drafting with indexing. [265le](../../waves/265le%20concurrent-initialization-validation/wave.md) demonstrated earlier draft availability on fixtures. The prior arc retains field validation through final audit. No shared installation or overall speedup has been demonstrated.

At 1.61.0 (`d471d680`), the [MCP server](../../../.wavefoundry/framework/scripts/server.py) accepts an explicit root, while [root discovery](../../../.wavefoundry/framework/scripts/repo_root.py), the [CLI launcher](../../../.wavefoundry/bin/wf) and [host registrations](../../../.wavefoundry/framework/scripts/render_platform_surfaces.py) still assume project-local scripts. Moving files alone would break those entry points. Wavefoundry’s own source checkout must remain usable for framework development.

## Path

These increments are proposals. The first two form one experiment. Expand beyond it only after the isolation and compatibility checks pass.

1. **Map today's runtime.** Capture cold and warm behavior from the same two checkouts under the current project-local launchers. Inventory executable paths, imports, writes, host configuration and trust prompts. Save redacted MCP transcripts and expected filesystem changes as the comparison set.
2. **Prove one Rust service can serve two projects.** Use a disposable user service with one endpoint and two pinned workers. Demonstrate real host connections, correct routing, revocation and restart. Keep the experiment read-only apart from isolated index builds. A request that reaches the wrong checkout blocks further rollout.
3. **Separate installation from project state.** Make the asset directory, checkout and writable state explicit at every process boundary. Run an engine from a read-only directory. Verify it can index, lint and render into a fixture without writing to its installation or importing from a neighboring checkout.
4. **Package and supervise the service.** Verify signed platform bundles and model digests offline. Install side-by-side engines. Exercise login, shutdown, crash recovery, blocked registration and uninstall under each supported OS identity. Keep the previous service available for rollback.
5. **Guide project onboarding.** Let a maintainer start from an agent prompt, application or CLI and resume elsewhere. Test a new repository, an existing codebase and a teammate’s clone. Verify the resulting instructions by asking a fresh agent to perform a real planning task.
6. **Restore the complete workflow.** Exercise CLI, dashboard, hooks and MCP against one project. Verify approvals, one writer per mutation, Stop dispatch exactly once, and no repeated mutation after disconnect. Show separate status for service health, project readiness and host trust.
7. **Migrate an existing installation.** Compare a clean install and a customized upgrade with the same recorded inputs. Rehearse interruption and rollback at each write. Preserve custom prompts, aliases, review history and the old launcher until the operator accepts cleanup.
8. **Upgrade the core application.** Stage and verify a compatible CLI, daemon and engine catalog. Reconnect clients and recover from a failed service update while both project pins and all tracked project files stay unchanged.
9. **Upgrade one project.** Review the pin, prompts, instructions, policies and host changes together. Rehearse a conflict, an interrupted audit and a teammate pulling the upgrade. Prove a second project is unaffected.
10. **Move more work into Rust selectively.** Port one measured bottleneck or deployment dependency at a time. Compare outputs and failure behavior with the pinned Python engine. Keep the previous engine selectable until each replacement passes. Decide separately whether a Python-free distribution is worth its ongoing compatibility cost.
11. **Trace an API across repositories.** After proving isolation, link a frontend to an approved backend contract. Reproduce an answer without the backend checkout, show the reverse impact of a breaking change and withhold results after revocation. Keep this trial independent of the software factory operating model.
12. **Qualify the rollout.** Pilot on Windows, macOS and Linux, with WSL2 tracked separately. Include a restricted corporate workstation and a multi-repository workload. Publish results, recovery instructions and any host limitations before changing the default installation.

## Guided project onboarding

The [current installation prompt](../../prompts/install-wavefoundry.prompt.md) already assigns agents substantial work. Preserve that work when moving the runtime. A person might say “Set up this repository for our team” or choose **Add project** in an application. A command such as `wf init` could start or resume the same process. Its spelling is open.

1. **Identify the job.** Ask which checkout and hosts the owner intends to use. Distinguish empty repository, established codebase, existing embedded installation, interrupted run and fresh clone of an onboarded project. Route each to creation, analysis, migration, resume or local restoration. Respect existing history and unresolved upgrades.
2. **Establish context.** The installed runtime supplies the first trusted onboarding prompt even when a repository has no agent files. Show the proposed access and writes. After authorization, register the checkout, check the pin and start indexing. Read existing instructions, build files, architecture, tests and delivery configuration. Mark assumptions that still need evidence.
3. **Interview the team.** Agents propose what they can infer and ask about unresolved ownership, business constraints, testing expectations, review policy and deployment authority. Show the evidence behind each proposal. Leave unknowns open instead of inventing commands or granting permissions.
4. **Prepare the working instructions.** Draft the entry instructions, project profile, roles, lifecycle prompts, contracts, architecture map and relevant TechDocs. Show a reviewable diff against local decisions. For a clone, reuse the committed guidance and configure only local state unless drift requires a separate proposal.
5. **Connect and prove.** Render approved host settings, verify actual hook dispatch and identify trust steps that require a person. Have a fresh agent locate the applicable contract, explain the test command and preview a change. Check the answer against project evidence. Report indexing, instructions, host trust and audit separately.
6. **Resume safely.** Keep a checkout-local record of completed steps, observed input hashes, pending questions and proposed edits. A different entry point resumes after rechecking inputs. Changed instructions reopen only affected steps. The audit must report completion before the project is called ready.

## Two upgrade workflows

**Core application update.** The machine owner selects a verified release of the CLI, daemon and application. Check the supported protocol range against registered engines, active sessions and recovery records. Stage side by side, drain writes, switch, run health and reconnect checks and revert the service pointer if they fail. Preserve the old engine while projects need it. If a new service cannot support a pinned project, explain the conflict before switching. Never silently migrate that project.

**Project update.** A maintainer requests an upgrade for one project through its [upgrade workflow](../../prompts/upgrade-wavefoundry.prompt.md). Compare the old seed, local edits and new seed. Show incoming changes to prompts, agent instructions, roles, policies, hooks, contracts, configuration and the project pin. Auto-merge disjoint edits in the preview. Route overlapping changes to a maintainer with the rationale and affected checks. Preserve the old bytes and journal approved changes. Verify the instructions, host bindings, index and audit before finalizing. On failure restore only unchanged staged writes. Keep later edits for reconciliation.

**Example.** A team added a finance reviewer to its release prompt. Installing the new application leaves that rule untouched. A later project upgrade proposes a new release checklist. If both versions edit the approval rule, show the conflict and block that change. Once reconciled, check that a release preview still requires finance review. A teammate pulling the new pin restores its verified engine and local bindings. If offline without that engine, show what is missing and leave the project intact.

**Distinct recovery paths.** Converting an embedded installation is a one-time migration. Joining a project restores machine state. Deploying the team’s product targets an environment. None of these actions grants authority to perform either upgrade.

## Application boundary

The [software factory proposal](../../../VISION.md#explore-a-software-factory-for-the-whole-team) starts with product discovery before repository selection. One outcome may involve several projects. Let the application request a scoped preview from each registered checkout and link the returned revision and evidence to the outcome. Do not treat an outcome as a cross-project access grant. The daemon stays local. Shared access, identity and production delivery need separate designs and authorization. The migration can succeed without shipping those capabilities.

## One product, multiple repositories

A product groups independently owned components. A repository can contain several components, and a service can support several products. An optional product map links stable component IDs to repositories, owners and versioned interfaces. Keep machine paths and grants in local registration. A map entry describes a dependency and grants no permission.

```text
Customer portal • web repository
    RequestStatus.tsx → requestsClient.ts
                      → GET /requests/{id} • getRequest
                      → Request.status • contract 1.4
                      ← published by Requests API • service repository
```

### Start now with the current runtime

Run a small contract-sharing pilot alongside the Rust plan. It requires neither a daemon nor a product-wide source index. Use only a contract the backend owner approves for distribution to the frontend team. Do not copy a restricted schema into a more widely readable repository.

1. The service team supplies a self-contained, sanitized OpenAPI document from a known release. Put the permitted copy in the frontend at `contracts/requests/openapi.json`. Record the provider, owner, source revision, version, trusted digest and refresh procedure beside it. A digest detects a change. It cannot establish who approved the source.
2. Add a project instruction such as “For request status, consult the pinned Requests API contract. Cite the operation, response and schema. If the contract is missing or conflicts with the client, explain the discrepancy and ask the API owner. Do not infer deployment from this file.” Record the known caller in the dependency map by hand.
3. Refresh the frontend index and ask a fresh agent “Which request do I use, which statuses can I display, and what if the request is missing?” Verify its citations against the snapshot, including the 404 response. Repeat without the provider checkout. Ask about an undocumented field and check that the agent declines to invent it.
4. Have the provider propose a version that removes `status`. Verify that review identifies the frontend caller and fails its consumer test. Keep the old pin until the consumer owner accepts a compatible change. A manual update cannot detect an unpublished provider change.

**First delivery proposal.** Give the existing Python tools a small manifest for explicitly declared imports and a read-only check for missing snapshots, digest drift and unresolved operation references. Render declared callers and affected operations in the current dashboard. Keep refresh explicit and reviewable through Git. Defer automated matching, live notifications and managed access to the later service experiment.

**Evidence, 2026-12-18.** In two disposable directories, a manual copy of a synthetic OpenAPI 3.0.3 file remained discoverable with the service directory moved away. The current Python file walker and code filter selected only the approved JSON in the frontend. The chunker emitted separate `paths./requests/{id}.get` and `components.schemas.Request` entries. This checks file selection and parsing only. Index publication, retrieval quality, agent citations and change detection still need the pilot.

### Discover and confirm

During onboarding ask which products this component belongs to, which interfaces it publishes and which it consumes. Suggest links from OpenAPI descriptions, generated clients, package manifests, configured routes and integration tests. Require a provider identity, operation and version before matching. Two services can expose the same path. Keep ambiguous matches as suggestions. Show the consumer reference, provider revision, evidence type, last check and owner on every confirmed link. A manual declaration shows intent. A passing test adds evidence for the specific revisions tested.

### Answer from the frontend

The backend publishes an approved OpenAPI snapshot with a service ID, source revision, version and digest. Include permitted examples, errors, authentication requirements and referenced schema definitions. Resolve only approved references within the bundle. An authorized local export, a portable artifact or a connector can deliver the same snapshot. Validate its provenance and content before indexing. Keep it separate from executable agent instructions.

The frontend pins the contract independently of the Wavefoundry engine. Its agent instructions tell it to consult that pin for API questions, cite the operation and schema, and distinguish the agreed contract from observed behavior. If the backend checkout is unavailable, the agent can still explain a permitted snapshot. Implementation questions require separately granted backend access. Missing details stay unknown. A changed or stale snapshot must carry its revision and freshness warning. Revoke access to managed copies and derived search results when the grant ends. An offline recipient cannot learn of revocation immediately, so define expiry and deny access after expiry. Previously exported copies cannot be recalled.

### Trace change impact

Explore forward from a screen through its client to the API field, or backward from a changed field to known callers, teams, tests and releases. Compare the consumer pin, provider candidate and deployment receipt for each environment separately. A deployed revision needs an explicit mapping to its contract digest. Missing receipts leave deployment unknown. The map must disclose coverage limits without exposing hidden repositories. No known callers is insufficient evidence to remove a field.

In this example the web client reads `status`. Renaming it to `state` immediately breaks that client. First add `state` alongside `status` and test the old client against the new provider. Then update the frontend, test supported rollout and rollback combinations, and verify both deployments. Remove `status` only after accounting for other consumers, the support window and rollback. Each repository keeps its own waves and approvals. The product view links them to the same decision.

### Pilot and limits

The [current chunker](../../../.wavefoundry/framework/scripts/chunker.py) extracts OpenAPI operations. Cross-repository matching, contract distribution and impact analysis remain proposals. Start with two disposable repositories and one OpenAPI operation. Test a pinned offline answer, a duplicate route in an unrelated service, a renamed field, a missing deployment receipt and an expired grant. Check both missing and false links against a hand-labeled caller list. Compare the agent’s answer with the actual consumer test. Later consider events, GraphQL, protobuf and package dependencies if the first trial helps.

## Migration design

**Recommendation for discussion, 2026-12-18.** Install the Rust command and daemon once per developer account. Start with an isolated worker per active checkout and engine version. Two projects can share installed files without sharing a Python interpreter, current directory or mutable caches. This costs worker memory. Measure that cost before pooling workers or model inference. A worker running as the developer still has that account’s permissions. Routing tests address accidental access and unauthorized client requests. Strong containment of hostile code would require a separate sandbox design.

### What lives where

| Owner | Contents | Example |
| --- | --- | --- |
| Installed distribution | Rust CLI and daemon, verified engines, read-only seeds and model files keyed by digest | Two clones use the same model files. Each engine resolves imports from its own managed environment. |
| Developer account | Service registration, endpoint discovery, protected grants and a registry mapping local checkout identities to canonical roots | Moving a checkout requires revalidation. A new worktree gets its own identity. A clone cannot reuse a copied grant. |
| Project in Git | Portable version requirements, team configuration, contracts, prompts, review history and host-safe instructions | A teammate gets the intended engine and guidance without inheriting credentials or absolute paths. |
| Local checkout | Indexes, caches, locks, recovery journal, diagnostics and machine-specific host configuration | Rebuild stale indexes from project inputs. Preserve pending recovery records and never share them across worktrees. |

### What changes in this repository

The 1.62.0 test tree contains 180 Python files under `.wavefoundry/framework/scripts` outside `tests` directories. A literal scan found 71 mentioning `__file__`, 68 mentioning `.wavefoundry/framework` and 39 mentioning `subprocess.`. The counts overlap and include comments. Use them to start a call-site inventory. Some paths intentionally describe a target installation or a test fixture.

| Current entry point | Proposed change | Proof before switching |
| --- | --- | --- |
| [Launcher](../../../.wavefoundry/bin/wf) and [root selection](../../../.wavefoundry/framework/scripts/repo_root.py) | Separate engine location from checkout selection. The CLI can propose the enclosing checkout. The daemon requires a bound grant before dispatch. | Launch outside a checkout, in a nested checkout and in a second worktree. Ambiguity must produce a choice or refusal. |
| [Host rendering](../../../.wavefoundry/framework/scripts/render_platform_surfaces.py) and [server](../../../.wavefoundry/framework/scripts/wf_server/server_impl.py) | Route each client to a registered engine. Keep a minimal stdio adapter only for a host that cannot supply the required HTTP credentials. | Compare tool lists, schemas, errors, cancellation and progress. Verify one registration per client and no secret in tracked output. |
| [Setup](../../../.wavefoundry/framework/scripts/setup_index.py) and [audit](../../../.wavefoundry/framework/scripts/install_audit.py) | Move interpreter, dependency and model provisioning to machine install. Keep repository analysis, guidance, indexing and trust checks in initialization. | Disable outbound networking. Count downloads, copied bytes and manual steps on a second initialization. |
| [Dashboard](../../../.wavefoundry/framework/scripts/dashboard_server.py), [Stop hook](../../../.wavefoundry/framework/scripts/honest_account_hook.py) and [lifecycle lock](../../../.wavefoundry/framework/scripts/lifecycle_lock.py) | Route through the same checkout identity and preserve the existing gate, lock and review semantics. | Make two clients contend for one mutation. A failed connection must never fabricate approval or hide a skipped check. |
| [Upgrade](../../../.wavefoundry/framework/scripts/upgrade_wavefoundry.py) and [reconciliation](../../../.wavefoundry/framework/scripts/setup_reconciliation.py) | Keep engine installation separate from changing a repository pin. Record the old state and intended edits before switching. | Interrupt at each checkpoint. Resume or restore A and verify B’s pin, sessions and index are unchanged. |

### A version change with two projects

Suppose A and B both use engine 1. Installing engine 2 adds it to the local catalog. A project owner can then preview a pin change for A. Check the daemon protocol, engine, model set, index schema and host configuration together. If the combination is unsupported, leave A on engine 1 and explain which verified artifact is missing. Never silently substitute the latest release.

After approval, drain active writes in A. Build incompatible indexes separately and switch only after verification. Existing readers must finish against their original state or reconnect explicitly. B continues using engine 1. Keep engine 1 while any pin, live worker or recovery record refers to it. A daemon upgrade must negotiate with both engine versions or stop before replacement.

### Moving an existing checkout

1. **Inspect.** Classify managed files by known provenance. List local edits, active writers, worktrees and interrupted upgrades. Resolve outstanding recovery before conversion. An unknown file remains project-owned.
2. **Preview.** Show the exact pin, files, host registrations, trust actions, disk requirements and rollback procedure. A preview makes no project changes.
3. **Stage.** Verify the selected engine and models. Record original bytes, file identities, permissions and the expected post-change hashes in protected local recovery storage. Keep the old runtime usable.
4. **Switch.** Take the checkout lock and recheck the preview. Stop on drift. Replace registrations without running two sets of hooks. Journal each step so a crash can resume from verified state.
5. **Prove.** Search a known symbol, run lint and a lifecycle preview, verify one real hook invocation, inspect project history and complete the audit. Reconnect both clients and verify the other project is unchanged.
6. **Recover or retire.** On failure restore only files still matching the staged writes. Preserve later edits and report conflicts. After success, offer separate cleanup of verified redundant assets. Keep the framework source when Wavefoundry develops itself.

### Decisions before the first pilot

- **Worker boundary.** Start with a private process per checkout. Compare memory and queue delay against dedicated stdio servers. Consider sharing inference only after proving cancellation, cache separation and bounded resource use.
- **Registration.** Test protected credential delivery and endpoint discovery in both clients. If a client cannot hold project-scoped credentials safely, use a local adapter for that client or defer its support. Do not weaken the shared endpoint.
- **Rust scope.** Own launch, routing, version selection and supervision in Rust first. Retain Python for rendering, lifecycle policy, SQL parsing, search and telemetry until equivalent fixtures pass. Compare a representative port with leaving the worker managed. Include packaging size, native libraries and ongoing maintenance.
- **Unattended environments.** Decide how CI and headless users run pinned checks without a login session. Evaluate an explicit one-shot invocation with the same gates. Keep this distinct from desktop service registration.
- **Rollout.** Start with disposable checkouts, then volunteer projects with rollback. Require native Windows evidence for timestamps, reparse metadata, file locking and account permissions. The 1.62 compatibility simulations cannot establish those results.

## Remote embedding and offline fallback

An engineer starts indexing at the office, closes the VPN and keeps working on the train. Search and indexing should switch automatically to a compatible local model without changing the project pin, rebuilding the index or asking the engineer to reconfigure a client. This is a proposed capability.

Keep the index, graph and search execution in the checkout. Let Wavefoundry enforce project policy before each request. Evaluate Tensorwell as the common route to an approved remote embedding endpoint and the shared local model. The Wavefoundry service stays on loopback. Remote embedding does not authorize remote reranking, storage or other model calls.

| Situation | Proposed behavior | What the user sees |
| --- | --- | --- |
| Local only | Default to local processing. Make no remote requests, including discovery probes. | Local · Project policy |
| Remote preferred | Verify the endpoint and model profile. Provision and test the local fallback during setup, before depending on the VPN. | Remote · Local fallback ready |
| VPN drops or the endpoint times out | Bound the wait, finish outstanding batches locally and ignore late remote replies. Stop retrying the endpoint on every query. | Local · Remote unavailable |
| The connection returns | Probe with synthetic input after a cooldown. Recheck permission and compatibility before routing new work remotely. Never replay completed work. | Remote · Connection restored |
| Credentials or endpoint verification fails | Stop sending data. Continue locally when allowed and flag the failure for repair. | Local · Remote configuration needs attention |
| Neither provider can safely serve the index | Preserve the last verified index. Offer available keyword and graph search and pause vector updates. | Semantic search unavailable · Show recovery steps |

A matching vector length alone cannot establish compatibility. Pin model revision, tokenizer, preprocessing, query and document prefixes, dimensions, normalization and accepted precision. Verify remote and local outputs against the same retrieval examples in both directions. If a remote model has no compatible local implementation, choose a portable model or explicitly plan a separate local index. Never mix incompatible vectors.

## Workstation concept

Can a maintainer tell which changes affect the machine and which affect just one project? Assume two checkouts use the same local service. These proposed views confer no authority.

| Screen | User sees | Action | Open question |
| --- | --- | --- | --- |
| Install once | Local service ready · No projects connected | Verify the signed runtime for this account and choose a checkout | How does a managed workstation report blocked service registration? |
| Initialize project A | Draft instructions · Owner unknown · Index building | Review agent suggestions, resolve ownership and approve the project diff | Which facts can the agent establish before indexing finishes? |
| Update the application | Engine 2 staged · A and B still pinned to engine 1 | Check compatibility before switching the shared service | Which active clients must drain first? |
| Upgrade A only | Release prompt conflict · Local finance reviewer present | Reconcile the incoming checklist with the local approval rule and preview the audit | Who can authorize the project change? |
| Recover after a failed audit | Writes paused in A · B unchanged | Check for intervening edits and restore verified state only when safe. Preserve conflicts for manual resolution | Can the owner prove that each local edit survived? |

## Product journey concept

Can a product owner follow a customer problem to release without a checkout? Assume the application can request read-only previews from authorized projects. The shared workspace model remains undecided.

| Screen | User sees | Action | Open question |
| --- | --- | --- | --- |
| Intake | Duplicate submissions · Frequency unknown | Capture redacted reports and agree how to count retries | Which customer segment should the pilot cover? |
| Impact | Frontend calls backend booking API · Contract revision pinned | Compare retry behavior against the approved API contract. Mark the result unknown if the contract is stale or unavailable | Who owns idempotency across retries? |
| Review | Two repositories · One missing integration result | Request the missing result at the reviewed revisions before recommending release | Does a lost response still produce one booking? |
| Deployment | Approved change · Production receipt missing | Ask the release owner to verify the deployment system’s receipt. Keep production status unknown until it arrives | Which environment and revision does the receipt cover? |
| Outcome | Deployment verified in this scenario · Customer impact unknown | Compare duplicate rates before expanding the rollout | Does the evidence support continuing, revising or rolling back? |

## Research so far

The installation evidence predates the proposed daemon. The sizes below come from the recorded archive inspection in Evidence limits. They describe package contents only.

| Evidence | Source | Limitation | Next check |
| --- | --- | --- | --- |
| Drafting could begin before the index finished | Initialization wave 265le | Earlier drafting did not establish a faster completed audit | Time a complete onboarding with matched inputs |
| The framework occupied 15,205,556 uncompressed bytes | Local 1.62.0+qb1a feature ZIP | Archive size does not measure disk allocation or runtime speed | Compare disk allocation after adding a second checkout |
| The model archive contained 395,626,405 uncompressed bytes | Local 1.62.0+qb1a model ZIP | Existing caches may already share model files | Record cache state and model digests before both runs |

## Pilot dependencies

Proposed order. The pinned-contract trial can start on Python while the Rust service is still experimental. No delivery wave is implied.

| From | Interaction | To |
| --- | --- | --- |
| Project registration | Establishes separate checkout identities for | Two-client isolation pilot |
| Project registration | Scopes access to | API contract trial |
| Two-client isolation pilot | Supplies isolation and denial results for | Migration decision |
| API contract trial | Supplies freshness and ownership limits for | Migration decision |

## Pilot measures

Compare the current stdio setup and the proposed service on the same hardware, repositories and cache state. The package sizes above describe archive contents. We have no measured daemon speedup or disk savings yet.

| Question | Measure | Decision rule |
| --- | --- | --- |
| Are the projects isolated? | Wrong-project results and unauthorized writes | Stop on the first violation |
| Can a second project reuse the installation? | Downloads, copied scripts and dependency setup while offline | Require none and verify search, preview and hooks |
| Can we recover safely? | Lost edits, duplicate mutations and failed rollbacks | Stop on any loss, replay or unrecoverable state |
| Does sharing help? | Cold start, warm p50 and p95, total memory and completed audit time | Set budgets from the control before judging the prototype |

## Evidence limits

There is no shared daemon measurement yet. Record the same revisions, hardware, model digests, host versions and cache state for the stdio control and Rust prototype. Compare cold start, warm request p50 and p95, peak and idle process-tree memory, disk growth, first correct search, completed audit and operator actions. Include failed attempts and report repetitions. Separate shared pages from private memory where measurable. A faster first response alone cannot establish faster initialization.

For scale, the local 1.62.0+qb1a feature ZIP held 15,205,556 uncompressed bytes under `.wavefoundry/framework/`. The separate model archive held 395,626,405 uncompressed bytes in total. These are sums of ZIP entry sizes. Measure actual new disk allocation on the second checkout before claiming savings. Model caches may already be shared and indexes remain project-specific.

Reject the pilot for any unauthorized cross-project result, unauthorized write, lost project edit, repeated mutation, duplicate hook or unrepairable rollback. Define acceptable performance budgets from the baseline before grading the prototype. Windows, Linux, macOS, WSL2 and host compatibility each need their own results.

## Delivery waves

| Wave | Status | Evidence |
| --- | --- | --- |

Only waves admitted to this arc belong here. The initialization waves above are prior evidence.

## Do plugins earn their place?

**First test the local install and guided onboarding without a plugin.** A host plugin could help someone discover Wavefoundry before opening a project, distribute shared skills or simplify registration across many repositories. It also brings another update channel, host-specific names and possible duplicate MCP tools or hooks. The first question is which manual step remains after initialization.

Apply [Horizon 4](../../../VISION.md#horizon-4--competing-solutions-and-coordinated-engineering) if repeated friction remains. Compare the same machine installation with and without a thin adapter on each affected host. Follow a new user through discovery, first project, second project, upgrade and removal. Count manual actions, failed launches, repeated trust prompts, duplicate registrations and maintenance effort. Verify exactly one active integration per host and project, and no activation in unrelated projects.

Propose an optional adapter only if it removes a demonstrated recurring cost while preserving project pins, offline use, operator trust and a working plugin-free path. Keep one owner for each registration. The adapter connects to the installed service. If initialization covers the need, finish without a plugin. A marketplace release is outside this arc.

## Open design questions

The service can outlive a checkout. What should it still be allowed to do? The red-team review identified a risk to test before the first migration. A job may finish after a different repository takes over the original path. This is a design risk, not an observed incident.

The native service and loopback transport are selected. The following are working recommendations. Resolve the first three groups with disposable checkouts. Explore the application in parallel. Record the owner, result, remaining limits and reversal condition when each question is decided.

## Where state belongs

Today each checkout holds its searchable text, vectors, full-text search and code graph in the ignored `.wavefoundry/index/index.sqlite`. Keep that default. One account registry can list projects, locations, engine pins and health without containing a second copy of every project’s content. The registry can power a project switcher and show disk usage even when a project is offline.

| Question | Proposed default | What would change the decision? |
| --- | --- | --- |
| 01 · Where do indexes live? | Keep rebuildable data under each checkout. Exclude local state from Git and review backup and sync rules separately. | Test read-only, network and cloud-synced folders. If needed, offer a private per-account data directory partitioned by checkout identity. |
| 02 · What identifies a checkout? | Assign each validated checkout its own local identity. Keep repository origin, product, worktree and active revision distinct. | Copy a folder including ignored files. A copy, clone or worktree must never inherit another registration or grant. |
| 03 · Can projects search each other? | Start with approved versioned API contracts and provenance. Later query explicitly authorized indexes separately and merge attributed results. | Revoke access to the backend. The frontend may cite its permitted snapshot but cannot claim knowledge of current backend code. |
| 04 · What invalidates an index? | Track source state, model fingerprint, schema and engine compatibility. Rebuild separately before switching readers. | Change branches, interrupt a rebuild and roll back a pin. Reject stale publications and incompatible vectors. |
| 05 · What can cleanup remove? | Separate rebuildable caches from pending recovery journals, user edits and audit evidence. Show disk cost and preview cleanup. | Test low disk, locked files and an interrupted upgrade. Never discard the only recovery copy. |

## When a checkout disappears

A path tells the service where to look. The registration and its generation identify which work is authorized. Bind jobs, grants, open sessions and pending inference replies to that generation. Recheck identity when work starts and immediately before publishing. A check followed by an unprotected path write still leaves a race. Prove the destination cannot change underneath the write on every supported platform.

| Event | Service response to test | What happens to the index? |
| --- | --- | --- |
| 06 · Folder moved or renamed | Suspend routing, cancel outstanding work and offer an explicit relink. Recheck the destination and issue fresh grants. | A whole-folder move usually carries ignored data. Validate paths, fingerprints and freshness before reuse. Rebuild if uncertain. |
| 07 · External disk or network share unavailable | Show unavailable and stop writes. Distinguish a mount failure from a deliberate removal. | Preserve state. Never recreate the missing path or purge data on a timeout. |
| 08 · Folder deleted | Revoke access, stop watchers and drain worker handles. Let the owner forget the registration separately. | Deleting the whole folder removes its local files. Inventory retained account caches, logs and backups separately. Removing a Git remote alone changes no local files. |
| 09 · New repository at the same path | Reject old grants, jobs and delayed results even after restart. Require fresh registration. | Never attach the previous index, restore old files or publish late results into the replacement. |
| 10 · User disconnects a project | Offer distinct actions to disconnect, relink, forget or remove rebuildable data. Show exactly what each retains. | Forgetting a registration should leave the working tree intact. Never follow a stale path for cleanup. |

Red-team exercise. Pause A just before publication while B repeatedly searches. Move A, put a different fixture at the same path and release the job. Repeat with deletion, an offline mount, a copied worktree and a daemon restart. Require zero writes to the replacement, no recreated directory, no stale response and correct uninterrupted answers in B. Repeat with shared inference enabled.

## Sharing inference

Wavefoundry already selects Tensorwell in its stock provider profile. Actual use depends on availability and compatibility. The existing local fallback can load a model in each process. Tensorwell’s own project documentation describes a resident Rust service with an optional additional CPU worker. One running service therefore does not prove one loaded model.

| Question | Proposed default | Pilot evidence |
| --- | --- | --- |
| 11 · Reuse or build? | Keep Tensorwell separately versioned behind the current provider boundary. Wavefoundry owns projects and authorization. Tensorwell owns model execution. | Compare the existing adapter, a supervised Tensorwell installation and local workers on the same workload. Consider embedding its library only if service overhead or deployment policy warrants it. |
| 12 · What does one instance mean? | Aim for one resident owner per compatible model profile per account. Count rerankers and accelerator replicas separately. | Observe actual loads, worker count and private memory under concurrent clients. Test whether an extra CPU replica helps enough to justify its cost. |
| 13 · What crosses the boundary? | Send only necessary text and model parameters. Keep paths, grants, database handles and project decisions in Wavefoundry. Avoid persistent input and result caches by default. | Inspect diagnostics, pending batches and cancellation after revocation. Treat source text as sensitive even on loopback. A process running as the developer is not an OS sandbox. |
| 14 · What happens under load? | Bound queues by project and reserve capacity for interactive queries. | Index a large repository while another searches. Compare p95 delay, cancellations, memory and total completion with isolated workers. |
| 15 · What happens when inference fails? | Report degraded status. Permit only compatible fallback under explicit resource policy. Otherwise queue or pause work. | Restart Tensorwell mid-build. Check for duplicate loads, incompatible vectors, silent precision changes and stranded requests. |
| 16 · Who manages upgrades? | Discover a compatible service before starting one. Separate ownership of a user-managed installation from a bundled dependency. | Exercise version skew, offline installation, rollback and uninstall with another consumer still active on Windows, macOS and Linux. |

## From dashboard to application

Today `wf dashboard` opens a repository-scoped read-only browser view. A local server supplies project health, review evidence, graphs and diffs. Keep that overview as the first view of a broader application. Start with a product owner reporting duplicate submissions before a repository has been chosen.

| Question | Opportunity | Proof before expansion |
| --- | --- | --- |
| 17 · What is the home screen? | Offer products, registered checkouts, pending decisions and local service health. Show which project, revision and role each action affects. | Distinguish two clones of the same project, one missing checkout and an unhealthy provider without exposing project data across grants. |
| 18 · What is the first write? | Draft an outcome, compare options and preview an acceptance example. Route an approved proposal through the same typed lifecycle operations used by agents. | Change the revision after preview. Require a new preview, enforce the same gates and prevent duplicate writes on retry. |
| 19 · Can a product owner participate without a checkout? | Compare a portable handoff, a shared workspace and a full system of record before choosing where product decisions live. | Rehearse a changed requirement after review. Identify the authoritative copy, authorized approver and stale approvals in each model. |
| 20 · How do teams coordinate releases? | Link frontend and backend revisions, contract pins, approvals, deployment receipts and outcome measures. Keep execution with the deployment system initially. | Simulate a partial release and a missing receipt. Distinguish approved, deployed and successful. Identify who can stop or reverse rollout. |
| 21 · How is access enforced? | Separate browser sessions, agent grants, product roles and release permissions. Keep the local service private to the account. | Test a stale tab, revoked user and changed project selection. A shared product link must never grant local file access. |
| 22 · What survives without the UI? | Keep the CLI and agent workflows usable offline. Let the UI reconnect to durable operations after interruption. | Close the window during a job, reconnect and verify one result. Test headless CI separately from a login-session daemon. |

## Remote embedding decisions

| Question | Proposed default | Proof before rollout |
| --- | --- | --- |
| 23 · Which data may leave the checkout? | Require explicit permission for an approved destination and permitted inputs. Distinguish query text from code and document chunks. Keep credentials outside Git and exclude payloads from logs. | Run local-only B beside remote-enabled A. Verify no B traffic, including after revocation, reconnection and project switching. |
| 24 · Which provider owns failover? | Give one component responsibility for timeouts, routing and recovery. Trial Tensorwell first. Keep the same policy across CLI, agents and application. | Drop the VPN during a query and midway through a build. Delay a remote reply until after local completion. Verify one publication, bounded latency and no duplicate model loads. |
| 25 · What guarantees offline readiness? | Require a verified local model and a successful offline query before declaring fallback ready. Keep incompatible updates separate. | Build remotely and search locally, then reverse the test. Compare ranking, model memory and first offline response. Repeat with missing weights and a same-size incompatible model. |

## Review agenda

1. **Runtime and security** decide checkout identity, protected publication and recovery first. Bring a failed move or path-reuse case to the review.
2. **Search and performance** compare isolated workers and Tensorwell on the same fixture. Account for loaded models, disk, request latency, contention and retained data. Decide whether a shared owner should be the default. Test remote embedding, VPN loss and local recovery before selecting the routing owner.
3. **Product, design and release** rehearse intake through deployment with a product owner who has no checkout. Decide the smallest useful write and which system owns the decision.
4. **Platform and operations** check service supervision, offline upgrades, diagnostics, retention, uninstall and failure recovery on each platform before expanding rollout.

Evidence anchors. The project index is described in [The Project Index](../../architecture/chunking-and-indexing-pipeline.md#the-project-index). See the [dashboard workflow](../../prompts/start-dashboard.prompt.md), [dashboard server](../../../.wavefoundry/framework/scripts/dashboard_server.py), [provider profile](../../../.wavefoundry/framework/scripts/inference_profile.py), [provider selection](../../../.wavefoundry/framework/scripts/inference_provider.py) and [indexer](../../../.wavefoundry/framework/scripts/indexer.py). The separate Tensorwell checkout at revision `2eb6ce8` describes the resident service in its README and workload policy in `docs/wavefoundry-integration.md`. This review did not qualify a running service.

## Next step

In parallel, trial a manually pinned API contract on the current Python runtime and propose a **one daemon, two clients, two repositories** wave for the Rust migration. Connect Claude Code and Codex concurrently to one loopback endpoint. Give each access to a different disposable checkout with distinct search markers, settings and review records. Verify each sees only its own marker. Attempt to switch roots with the wrong grant and reject it. Run a preview in B and verify A stays unchanged. Disconnect both clients during indexing, reconnect and verify the completed index. Restart the service and verify safe recovery. Compare cold startup, warm requests and total resident memory with the existing stdio control. Repeat with remote embedding enabled only for A. Drop and restore the VPN during indexing and search. Check local continuity, rejected late results and zero remote traffic from B. Record unresolved host or platform constraints before expanding deployment.
