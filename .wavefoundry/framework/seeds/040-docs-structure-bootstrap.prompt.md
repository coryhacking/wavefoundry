# 040 - Docs Structure Bootstrap

Intent:

- Create or normalize the canonical docs and generated-artifact structure needed by the Wave Framework.

Tasks:

1. Create or update the canonical `docs/` structure. Preserve existing project documents at their current paths. Create `docs/README.md` only when absent; an existing project landing page satisfies its presence requirement. Propose any navigation additions before editing it, and never replace its content with a framework template. Respect optional `docs/lint-rules.toml` exclusions established before the first install audit (seed-011/012); they exempt only generic metadata/outgoing-link checks and grant no rewrite or relocation authority. Do not generate an empty rules file. Report other framework-path collisions before modifying existing content.
2. Ensure architecture, plans, behavior contracts, references, reports, wave artifacts, agent memory records, prompt manifests, and contributing docs have clear topical homes.
3. Ensure the target project has the expected canonical folder set in the repository, including as applicable:
   - `docs/architecture/`
   - `docs/architecture/decisions/`
   - `docs/contributing/`
   - `docs/design-system/`
   - `docs/plans/`
   - `docs/architecture/contracts/` on fresh installs (task 15)
   - `docs/references/`
   - `docs/agents/`
   - `docs/waves/`
4. Create or update machine-generated folders used by the Wave Framework:
   - `docs/waves/`
5. Ensure `docs/prompts/prompt-surface-manifest.json` exists as the machine-readable prompt-surface artifact.
6. Ensure `docs/agents/session-handoff.md` exists as the paused-work snapshot artifact.
7. Ensure `docs/agents/personas/` exists for synthesized persona docs.
8. Ensure `docs/references/project-overview.md` exists as the seeded project-orientation doc.
   Preserve the managed review-policy section when writing the overview. If it was removed, run `wf render-surfaces` to restore it. The policy check recognizes `delivery_mode`, `review policy` or `review-policy`.
8a. Do **not** create `docs/index.md` here. The Backstage/TechDocs landing page is generated missing-only by `wf_techdocs_baseline` (CLI fallback `wf techdocs-baseline`, invoked by **Refresh TechDocs** at install row 2.13.5, and on demand afterwards) once `docs/references/project-overview.md`, `docs/ARCHITECTURE.md`, and `docs/prompts/index.md` exist, together with the root `catalog-info.yaml` and `mkdocs.yml`; each generated file carries a one-line generated-by stamp. A project-authored `docs/index.md` is legitimate and is preserved byte-for-byte by that command.
9. Ensure `docs/references/roles.md` exists and defines how canonical docs use metadata fields such as `Owner:`, `Status:`, and `Last verified:` (so `AGENTS.md` **Start Here** and `docs/contributing/docs-maintenance.md`, when seeded, can point at one definition).
10. Ensure `docs/references/project-context-memory.md` and other refreshable docs live in topical homes with clear regeneration semantics.
10a. Note `docs/references/codebase-map.md` as a generated orientation artifact (wave 1p5tl): a graceful-scaling, read-only map of the target project's own codebase, produced offline by `.wavefoundry/framework/scripts/gen_codebase_map.py` from persisted graph + community-cluster artifacts. It is the **index to the index** — it routes agents to the right area, then hands off to the `code_*` tools (`code_graph_community` via a stable `hub_node_id`, `code_outline` on key files) for depth. The seeded `docs/references/project-overview.md` orientation section and `AGENTS.md` **Start Here** should point at it so agents consult the map first. Do not hand-edit the generated file. It refreshes during create-mode prepare-and-open/close, upgrade, forced `index_build(content="map")`, the direct change-only `wf codebase-map` / generator CLI, or the map resource's missing-file fallback. Ordinary index builds, ready-only/dry-run lifecycle modes, and reads of an existing map do not regenerate it.
11. Verify `docs/plans/plan-template.md` is present; Phase 1 surface rendering materializes it missing-only from `.wavefoundry/framework/install/plan-template.md`. If it is absent, copy that shipped file verbatim and replace its `{{generated_at}}` placeholder with today's `YYYY-MM-DD` date — never author a thin template from the section list below. Existing templates are operator-owned and must not be overwritten; tailor only project-specific wording when a merge-safe update is needed. Any example path in the template must remain inside a fenced block so the scaffold itself declares zero review targets. After any edit, run the docs gate and verify `serialization_point_paths` reports no targets for the template. The shipped template and any project copy must use the consolidated single-document model:
    - `Spec ID:` using the `<id-prefix>-change <slug>` format from the MCP `wf_new_spec` tool when available, with `wf lifecycle-id --kind change --slug <slug>` as the CLI fallback
    - `## Rationale` — why the change is needed; must state a specific motivation a reviewer can understand without additional context
    - `## Requirements` — numbered behavioral requirements; each must be specific enough for an implementer to act on unambiguously
    - `## Scope` — problem statement, in-scope, out-of-scope
    - `## Acceptance Criteria` — testable outcomes written as stable checkbox items (`- [ ] AC-1: ...`)
    - `## AC Priority` — one row per Acceptance Criteria item with required / important / nice-to-have / not-this-scope; the template must direct a plan-time fill (populated with the ACs, before the prepare council runs) rather than a Prepare-time fill, because this table is requirement-bearing and stays in the review-policy digest, so filling it after readiness is recorded supersedes the receipt and lapses the approvals just collected
    - `## Tasks` — inline implementation checklist written as checkboxes (`- [ ] step`)
    - `## Agent Execution Graph` — workstream table with owners and dependencies
    - `## Serialization Points` — shared files and integration gates, AND the machine-readable review-target declaration, in one of two forms: a bullet whose content is entirely repo-relative paths, each backtick-quoted, for example `` - `src/app/handler.py`, `docs/architecture/contracts/` ``; or an explicit `**Review targets (repo-relative paths):**` block whose backtick-quoted entries may contain spaces. Prepare selects automatic review lanes from those declared paths and from nothing else — never from Scope, Rationale, or other narrative, and never from prose. A bullet declares only when it is entirely targets: one stray English word makes the whole bullet prose, in either form, and a bullet whose text wraps onto a continuation line is prose in its entirety. A declared path token has at least one `/`, so a root-level file (a changelog, a readme) is never a token in either form, and a bullet declares all or nothing in either form, so one such token turns the whole bullet into prose and every other path in it goes undeclared with it. In a bullet a `*` disqualifies the token too; inside the explicit block a span is kept only when its last segment carries an extension or the span ends in `/`, so there a `*` span is accepted as a phantom (a `*.json`, a `dir/*/`) that matches no file and recruits a lane only through a trigger token it happens to carry (a directory prefix, an extension, or a trigger basename), a block holding only phantoms leaves the document declared with whatever roster those triggers recruit (empty when none is a trigger), and any other `*` span turns its bullet into prose. Put a root-level file in its own prose bullet, and declare the directory that holds globbed files. Adoption is decided per document, so a spec that declares no path keeps legacy whole-document scoring and coverage is never silently lost, but it forfeits the precision. Path scoring is a floor: any lane may additionally be requested by judgment in the wave record's `Requested review lanes`, and architecture, security and performance risk are usually judgment calls that no path can express
    - `## Affected architecture docs` — which hub or `docs/architecture/*` children this change may update (or `N/A` with rationale); names should align with `domain-map.md` when that file exists
    - `## Progress Log` — date/update/evidence table
    - `## Decision Log` — date/decision/reason/alternatives table
    - `## Session Handoff` — pointer to `docs/agents/session-handoff.md`
    - `## Risks` — risk and mitigation list
    - do NOT include a `## Spec Refs` section pointing at a separate `docs/specs/changes/` package
12. Create or refresh `docs/architecture/decisions/README.md` and its linked `template.md`. Preserve project guidance, existing decisions and their index links. Bootstrap creates no ADR and allocates no ID. Refer incompatible layouts to the owner. On a fresh install give the README exactly one index with this empty table:

    ```markdown
    ## Index

    | ADR | Title | Status |
    |-----|-------|--------|
    ```

    Start the template with `# <id>-adr — Title`. Put `Owner:`, `Status:` and `Last verified:` on separate plain lines. Set the project owner, `Status: proposed` and the actual verification date (`YYYY-MM-DD`). Require substantive text under `## Context`, `## Decision`, `## Consequences` and `## Alternatives Considered`. Include the following guidance in the README and as a removable author note in the template:

    > After the operator interview and feasibility check, choose a kebab-case slug. Keep the ID and path on revision and update the row in place. For a new ADR, complete a separate UTF-8 draft from `template.md`. Retain `<id>` in `# <id>-adr — Title`. Use a plain title without `[`, `]`, `<`, `>`, `|`, `*`, a backtick or a backslash. Replace `Title`, choose one status (`proposed`, `accepted`, `deprecated` or `superseded`) and verify the date. Complete every section and remove the note and unused fields.
    >
    > 1. Preview with `wf_new_adr(slug, markdown, mode="dry_run")`. The default reserves nothing. Check the proposed path, audience and status against the operator's decision. Check for one `## Index` table in the README with the header `| ADR | Title | Status |`.
    > 2. With write authority, call `wf_new_adr(slug, markdown, mode="create")`. Use the returned `id` and `path`, which may differ from the preview. Follow the single README link and check the heading, title and status. Maintain the architecture hub link separately.
    > 3. If the call stops or returns an error with `partial=true`, inspect the page and index. Retry create with the same slug and byte-for-byte identical draft, including `<id>`. An exact retry adds only a missing row or changes nothing if complete. Stop on differences or duplicate links. For missing, unsupported or ambiguous indexes, have the owner resolve the layout before manual indexing. Never bypass a refusal with the CLI.
    >
    > If MCP is unavailable, `wf lifecycle-id --kind adr --slug <slug>` previews a stem. From the repository root, pipe the finished Markdown to `wf lifecycle-id --kind adr --slug <slug> --create-in docs/architecture/decisions`. Use the final stem printed on success to locate `docs/architecture/decisions/<prefix>-adr <slug>.md`. Add the README index row yourself using `%20` for the space. After interruption, check the page and index first. Repair a missing link without creating another page.
    >
    > For inline links in prose, enclose the whole destination in angle brackets or encode each space as `%20`. For example, from `docs/architecture/`, `[Decision](<decisions/123ab-adr storage.md#context> "Storage")` and `[Decision](decisions/123ab-adr%20storage.md#context "Storage")` point to the same section. The same rule applies to contract links such as `[API](<contracts/123ac-contract public-api.md>)` and `[API](contracts/123ac-contract%20public-api.md)`. Keep any title outside the brackets.
13. Seed `docs/design-system/design-language.md` when `docs/repo-profile.json` `design_system.design_evidence.detected` is `true`. The file must use the following stack-neutral canonical structure:
   - **Title and metadata** — `# Design Language` header; `Owner:`, `Status:`, `Last verified:` metadata fields
   - **Overview** — one-paragraph project design philosophy statement; note the HIG fallback rule: when the project design language is silent on a decision, the platform's authoritative standard governs (Apple HIG for macOS/iOS, Material Design for Android, Material Design 3 for Flutter, for web: WCAG 2.1 AA + the detected component library's own design principles when a library is detected, or the project's own Component Patterns conventions documented in this file when no library is detected; platform-specific accessibility guidelines otherwise); intentional departures from the platform standard must be documented in the Platform/Framework Conventions section with explicit rationale
   - **Color Palette** — semantic color tokens grouped by role (primary, surface, state, accent, status); reference token files if `has_design_tokens` is `true`; for each color, include name, hex/RGB/semantic value, and usage context
   - **Typography Scale** — type ramp defining each role (heading, body, secondary, label, detail, monospaced) with size, weight, and usage guidance; derived from `typography_source` when `has_typography_system` is `true`
   - **Spacing and Layout** — spacing units, grid or layout rules, breakpoints (web) or safe-area / density-independent units (native); infer from the detected component library or project conventions
   - **Component Patterns** — if `has_storybook` is `true`, reference the Storybook catalog rather than enumerating components inline; otherwise enumerate key reusable component patterns with visual description, variant matrix, and usage notes; each pattern must include an HIG alignment note ("Follows HIG: [principle]") or a departure note ("Departure from HIG: [rationale]")
   - **Motion and Animation** — easing curves, duration scale, reduced-motion behavior; omit section (or stub with `N/A`) when the project has no animation system
   - **Platform/Framework Conventions** — one subsection per detected platform or framework (macOS/iOS, Android, Web, Flutter, etc.); each subsection must include:
     - the authoritative platform standard applied (e.g. "Apple Human Interface Guidelines 2024")
     - any documented departures from that standard with rationale
     - this is where intentional HIG departures are recorded — the HIG fallback rule makes this section mandatory whenever design language guidance is present
   - **Accessibility** — baseline accessibility contracts (color contrast target, minimum tap/click target size, VoiceOver/TalkBack support level); for web, state WCAG conformance level
   - **Document Maintenance** — when to update this file, who owns it, how it relates to `docs/repo-profile.json` `design_system` block
   When seeding, populate each section from the `design_evidence` output produced by `seed-030` and from direct inspection of the detected `ui_roots` source files. Record discovered values rather than generic placeholders wherever evidence exists. When evidence is absent for a section, write `TBD` with a one-line note explaining where to find the information.
   When `has_storybook` is `true`, add a cross-reference from the Component Patterns section to the Storybook catalog path and do not enumerate individual component specifications inline — the Storybook catalog is the single source of truth for component details; design-language.md documents design intent and token usage, not implementation details.
   Ensure `docs/design-system/index.md` exists and lists `design-language.md` with its status and purpose. Update `docs/README.md` to include a `docs/design-system/` row referencing "design language system" in its purpose field when `docs/design-system/design-language.md` is seeded.
   When seeding `docs/design-system/design-language.md`, also ensure `docs/workflow-config.json` includes a `design_review_triggers` list (with at least: `ui-surface-change`, `new-color-token`, `new-component-pattern`, `typography-change`, `hig-departure`) and a `require_design_review_for_ui_surface_changes: true` flag so the trigger contract is machine-readable without opening the design doc. The file already exists after Phase 1: setup Step 0 provisions `lifecycle_id_policy` and the seven framework-required sections. These two project-evidence design keys are intentionally not defaults; add them directly to `docs/workflow-config.json` in this task without changing existing operator values.
14. **Design-system extraction contract.** Seed the machine-readable extraction contract under `docs/design-system/` as part of any install or upgrade that touches `docs/design-system/`. This is distinct from the narrative `design-language.md` (task 13): that file is operator-owned narrative; the extraction contract is a machine-readable surface agents read during UI implementation. The extraction contract must coexist with `design-language.md` — never overwrite its body.

    **Role of `DESIGN.md`:** `docs/design-system/DESIGN.md` is the agent-optimized Google Labs DESIGN.md distillation — under 400 lines, YAML front-matter holds token references, markdown body holds rationale distilled for agents. It is regeneratable. `design-language.md` is the operator-owned narrative and is never regenerated.

    **Core tree (create these paths during install/upgrade when absent; never overwrite if present):**
    ```text
    docs/design-system/
    ├── README.md                        # human entry; explains extraction tree and Storybook exclusion
    ├── DESIGN.md                        # agent-optimized distillation (regeneratable); NOT design-language.md
    ├── AGENTS.md                        # agent contract (see content rules below)
    ├── manifest.json                    # machine-readable extraction index
    ├── VALIDATION.md                    # checks run / outcomes
    ├── gaps.md                          # required gap log
    ├── tokens/
    │   ├── primitives.tokens.json       # DTCG raw values
    │   ├── semantic.tokens.json         # DTCG intent → primitive references
    │   ├── components.tokens.json       # optional convenience layer (label clearly)
    │   ├── modes/
    │   │   ├── light.tokens.json
    │   │   └── dark.tokens.json
    │   └── README.md
    ├── build.config.json                # token-build pipeline contract (tool/version/targets)
    ├── bin/
    │   └── build-tokens                 # wrapper: reads build.config.json, runs the configured tool
    ├── exports/
    │   ├── README.md                    # generated; explains subdirs + links to token-build pipeline
    │   ├── css/                         # generated by token-build pipeline (tokens.css)
    │   ├── tailwind/                    # generated (theme.config.js)
    │   ├── ts/                          # generated (tokens.ts)
    │   └── json/                        # generated (tokens.json)
    ├── components/
    │   ├── _index.json
    │   └── <component-name>/
    │       ├── spec.json
    │       ├── README.md
    │       ├── anatomy.md
    │       ├── tokens.json
    │       └── visuals/
    ├── foundations/
    │   ├── color.md
    │   ├── typography.md
    │   ├── spacing.md
    │   ├── radius.md
    │   ├── elevation.md
    │   └── motion.md
    ├── accessibility/
    │   ├── contrast-report.json
    │   └── README.md
    ├── version.json
    ├── source-map.json
    └── proposed-additions.md           # agent escape valve for new component proposals
    ```

    **Token naming convention (mandatory; enforced by `design_system_validators._DOT_PATH_RE`).** All token names must follow the `{category}.{subcategory}.{scale}.{variant}` dot-path schema. Every segment is lowercase. The first segment starts with a letter and continues with `a-z0-9`; each later segment either starts with a letter and continues with `a-z0-9`, or is all digits. Thus `color.primary.500`, `color.action.primary.background`, `spacing.4`, and `radius.button` pass, while `size.2xl` and `size.4xl` fail. Hyphens and uppercase letters are never valid. Normalize source names by splitting camelCase and hyphen boundaries into additional dot segments (`fontSize` → `font.size`, `kpi-card` → `kpi.card`, `in-review` → `in.review`), and record the original source name in `source-map.json` under `normalizedFrom`.

    **`manifest.json` core schema.** Required fields: `schemaVersion` (semver string, e.g. `"1.0.0"`), `extractionVersion`, `extractedAt` (ISO-8601), `canonicalRoot` (must equal `"docs/design-system"` — **fixed for all modes**, including `external-reference`; see the three-mode model below), `sourceStrategy` (enum: `figma-extract`, `repo-evidence-only`, `visual-bootstrap`, `hybrid`, `external-reference`), `evidenceTypes` (array), `artifactCounts`, `modes` (must include `"light"` and `"dark"`), `validationSummary`. Reserved for Split C (accept but not require): `targetSurfaces`, `platformStandards`, `deprecations`. Required only under `sourceStrategy: external-reference`: `externalReference` (see the three-mode model below).

    **Three-mode model — bootstrap / extract-mirror / adopt (wave `1p799`).** Before emitting the tree, select the mode from `docs/repo-profile.json` `design_system.mode` (set by `seed-030` from `classify_design_system_mode(design_evidence)` — see `seed-031` § Design and UI surface for the evidence bar). Do **not** re-decide by judgment; consume the recorded verdict.

    - **bootstrap** — no design system found (no evidence) → emit the standard nulls skeleton (current behavior; the no-design-system path above).
    - **extract-mirror** — in-repo design *evidence* (CSS custom properties, stylesheet tokens, in-repo theme files) but **no** maintained external system with its own source-of-truth/build → extract the full DTCG tree into `docs/design-system/` (current behavior). **Self-hosting guard:** Wavefoundry's own dashboard (in-repo `dashboard.css`, no external token package) stays `extract-mirror`, never `adopt`.
    - **adopt / `external-reference`** — a **declared source of truth with its own build** (a published/packaged token package, a Style-Dictionary/DTCG source dir + build, or Figma library links — **not** merely CSS custom properties or a stray Tailwind theme) → emit the **thin reference index**; do **not** re-extract a parallel mirror.
    - **ambiguous** — genuinely weak / mixed signals → **ask the operator** before proceeding (`seed-010` install / `seed-160` upgrade handle the prompt). Never silently adopt *or* mirror on weak evidence.

    Never overwrite or duplicate an existing system: when the target already owns a mature design system, adopt-in-place defers to it rather than imposing the extracted shape.

    **`canonicalRoot` stays fixed for all modes (interrogation C1).** `canonicalRoot` always equals `"docs/design-system"` — it means *where the contract/index lives*, which consumers (the validator, the `AGENTS.md` docs-map pointer, the semantic index) rely on. The external source location is expressed **only** via `externalReference.tokenSource`; never relax `canonicalRoot` to name the external root.

    **Thin reference tree (decline the full mirror).** Under `external-reference` the contract degrades to a thin index — only `manifest.json` (with `externalReference`), `source-map.json` (pointers), `AGENTS.md` (consumption guidance pointing at the real source), `gaps.md`, and `README.md` are required. The full `tokens/` + `exports/` mirror (and `DESIGN.md` / `VALIDATION.md` / `version.json` / `proposed-additions.md`) are **not** required. The design-system validator treats absent `tokens/`/`exports/` as not-an-error **only when a resolvable `externalReference` is present** — an unresolvable/absent pointer keeps the full requirement set so `external-reference` cannot silence a genuinely-missing token tree.

    **`externalReference` schema (required under `sourceStrategy: external-reference`).** An object with:
    - `tokenSource` (**required**) — path or URI to the real source of truth. The validator requires it to be **resolvable**: a path must exist in the repo; a URI must be well-formed (`scheme://…`). Missing/empty/unresolvable → validation failure.
    - `buildCommand` (optional) — how the project builds its tokens (e.g. `npm run build:tokens`).
    - `namingConvention` / `varPrefix` — the project's real token/var convention agents must use (e.g. `kebab-case`, `--brand`).
    - `consumptionDoc` — where agents read usage guidance for the existing system.
    - `notes` — free-form context.

    Mirror the same pointer into `source-map.json`: under `external-reference`, `source-map.json` records reference entries pointing at the external source (`sourceType: "external"`, `sourceRef` = `externalReference.tokenSource`, with `confidence`) instead of extracted token entries — never a parallel extracted token tree.

    **Derived `AGENTS.md` guidance under reference mode (interrogation C7).** The seeded `docs/design-system/AGENTS.md` consumption guidance must be **templated from** `externalReference` (`varPrefix`, `consumptionDoc`, `namingConvention`, `buildCommand`) and point at the project's `consumptionDoc` — never prescribe a mechanism (CSS-in-JS / SCSS / ThemeProvider are all valid) and never the `--ds-*` namespace or the `exports/` rules. The "never hard-code; consume tokens" rule is preserved but retargeted to *their* system and *their* var prefix.

    **`hybrid` composition with `external-reference`.** `hybrid` remains the multi-source enum value: when a project adopts an external source for most of its system but also has in-repo evidence the framework extracts, record `sourceStrategy: "hybrid"` and list all active sources in `evidenceTypes` — then both the extracted tree *and* an `externalReference` pointer may be present. `external-reference` is the *pure adopt* case (point-only, thin tree); `hybrid` is adopt-plus-extract (full tree allowed, pointer optional). Choose `external-reference` only when the system is fully external.

    **extract→adopt migration (operator-initiated only).** When migrating an existing `extract-mirror` project to `external-reference`, never silently delete the extracted tree: move the orphaned `tokens/` (and other extracted-mirror subtrees) to `docs/design-system/.backup/<ISO-date>/`, write a `meta`-category `gaps.md` entry recording the move, then emit the thin reference index. Auto-migrating a mirror to adopt is out of scope — the operator initiates it.

    **Component `spec.json` schema.** Identity fields (required): `id`, `name`, `category`, `status`, `description`, `figma`, `codeConnect`, `anatomy`, `variants`, `props`, `slots`, `tokens`, `doNotUse`, `preferOver`. Behavioral fields (reserved for Split B; emit as `null`): `states`, `responsive`, `motion`, `accessibility`, `content`. Never omit behavioral fields — Split B populates them additively.

    **`gaps.md` contract.** Required at install. Categories (core): `tokens`, `components`, `assets`, `content`, `accessibility`, `responsive`, `motion`, `states`, `meta`. Severities: `critical`, `important`, `nice-to-have`. Summary count block at the top of the file is required (one line per severity). Each entry must include: category, severity, source searched, missing item, recommended action.

    **`source-map.json` core schema.** Each entry: `id` (dot-path token name or `<category>/<item-id>`), `sourceType` (`figma`|`code`|`visual`|`inferred`|`external`), `confidence` (`high`|`medium`|`low`), `sourceRef` (URI, path, or null), `normalizedFrom` (omit if unchanged), `platformHint` (optional, for Split C). Under `sourceStrategy: external-reference` (wave `1p799`), entries use `sourceType: "external"` and set `sourceRef` to `externalReference.tokenSource` — the map *points at* the existing system rather than recording an extracted token tree.

    **Extract, don't invent.** Missing-source values must be explicit `null` plus a `gaps.md` entry. Low-confidence items must also produce a `gaps.md` entry.

    **Two-phase gap policy.** Gaps are addressed in two phases — never in one undifferentiated pass:

    - **Phase 1 — strict extraction.** Record the real state of evidence. Every missing value becomes a `null` plus a `gaps.md` entry. No invented values; no best-practice substitutions. Low-confidence inferences are flagged. The output of Phase 1 is an honest extraction skeleton.
    - **Phase 2 — guided remediation.** Each `gaps.md` entry may include: (a) a *source-first fix* describing where the missing value could be found or authored (e.g. "Figma library — define primary color token"); (b) a *best-practice bootstrap option*, clearly labeled `proposed-from-best-practices`, that an operator can choose to adopt; (c) a *validation target* (WCAG AA contrast, 4.5:1 minimum for body text) when a gap has a testable quality bar; (d) a *dark-mode quality target* when the gap affects a token that has both light and dark variants.

    **Proposal guard.** Proposals from Phase 2 must never be silently merged into `semantic.tokens.json` or `components/_index.json`. They live in `gaps.md` or `docs/design-system/proposed-additions.md` until an operator explicitly promotes them. The `source-map.json` entry for any promoted item must record `confidence: low` until the operator raises it after verification.

    **`AGENTS.md` content contract.** The seeded `docs/design-system/AGENTS.md` must contain — not just exist:
    - Before building any UI component: check `components/_index.json`; use existing; if no match, append to `proposed-additions.md`.
    - Before writing any hard-coded value: reference semantic tokens only; never primitives, raw hex, raw px, raw z-index, raw duration.
    - Token naming follows dot-path convention.
    - **Referencing tokens in code (wave `12atj`):** consume the generated `exports/` — never hard-code values. CSS: `var(--ds-<token-path-dashed>)` (e.g. `var(--ds-color-action-primary)`). TypeScript: import `tokens` / `tokensByMode` from `exports/ts/tokens.ts`. Tailwind: extend from `exports/tailwind/theme.config.js` (`theme.extend` light, `theme.extendDark` dark variants). Flat JSON: `exports/json/tokens.json`. Run `docs/design-system/bin/build-tokens` after editing any `tokens/*.json` source file; `exports/` is generated and must not be hand-edited.
    - Under 200 lines. Mark which sections Split B will extend (microcopy, icon lookup).

    **`docs/design-system/README.md` must state** that Storybook-specific outputs (`stories.meta.json`, MDX catalogs) are not part of this contract and are opt-in follow-ups.

    **`exports/README.md` must state** that the subdirectory contents are generated by the token-build pipeline (`docs/design-system/bin/build-tokens`, wave `12atj-feat design-token-build-pipeline`) and must not be hand-edited. Subdirectories are stubs until `bin/build-tokens` is run.

    **Token-build pipeline setup (wave `12atj`).** Seed the pipeline contract so the operator can generate `exports/` from the DTCG token source:

    - **`docs/design-system/build.config.json`** — tool-agnostic contract. Detect an existing `build.config.json` first; **emit the default stub only when absent** (never overwrite an operator's config). The stub:

      ```json
      {
        "tool": "style-dictionary",
        "version": "1.0.0",
        "targets": [
          { "format": "css", "outputDir": "exports/css", "options": { "prefix": "ds", "selector": ":root" } },
          { "format": "tailwind", "outputDir": "exports/tailwind", "options": { "darkMode": "class" } },
          { "format": "ts", "outputDir": "exports/ts", "options": { "perMode": true } },
          { "format": "json", "outputDir": "exports/json", "options": { "resolveAliases": true } }
        ]
      }
      ```

      `tool` enum: `style-dictionary` (default; run `npm install -D style-dictionary`), `token-pipeline`, `custom` (requires a `command` field with the shell invocation), or `builtin` (the bundled pure-Python transform — no Node dependency, used when the target repo has no Node toolchain). `targets[]` entries are `{ format, outputDir, options }`.

    - **`docs/design-system/bin/build-tokens`** — wrapper script that reads `build.config.json` and invokes the configured tool. It must exit non-zero with actionable messages on a missing dependency (e.g. style-dictionary not installed) or a broken token reference at build time. Mark it executable.

    - **Default targets** emit (mode-aware, deterministic, idempotent, each with a `/* generated — do not edit directly */` header): CSS custom properties (`exports/css/tokens.css`, light base + dark override block), a Tailwind theme config (`exports/tailwind/theme.config.js`, with dark variants), typed TS constants (`exports/ts/tokens.ts`, per-mode maps), and a flat resolved JSON map (`exports/json/tokens.json`).

    - **`manifest.json` export parity** — after a successful build, `validationSummary` records `exportsGenerated: true`, `exportsAt` (ISO-8601), and `exportsStale` (true when the token source is newer than the exports). The design-system lint validator warns when `exportsStale` is `true`. Generating `exports/` for real is optional at install time (it needs the chosen tool installed); when the tool is absent, leave the `exports/` stubs and record `exportsGenerated: false`, then instruct the operator to run `bin/build-tokens` after installing the tool. Never hand-author export contents.

    **Coexistence rules (idempotent, apply on both install and upgrade):**
    - Append a cross-link row to `docs/design-system/index.md` listing new extraction artifacts with status `generated` — only when the row is not already present.
    - Add a `> See extracted contract: docs/design-system/manifest.json` pointer at the top of `design-language.md` when it does not already exist.
    - Never rewrite `design-language.md` or `docs/design-system/index.md` body content.

    **Rollback / clean re-extract path** (document in `docs/architecture/design-system.md` and in seed guidance):
    - Move existing `docs/design-system/<subtree>` to `docs/design-system/.backup/<ISO-date>/` before re-extracting.
    - Never auto-delete operator artifacts; always create the backup first.
    - Diff against the backup for operator review.
    - Write a `meta`-category gap entry when a backup is created.
    - Document backup cleanup guidance (backups are not auto-deleted; operators remove when satisfied).

    **`docs/workflow-config.json` extension.** When `design_review_triggers` is already present (seeded by task 13 for `design-language.md` changes), extend it to also include `token-file-change`, `manifest-change`, `spec-json-change` so that agent writes to `docs/design-system/**` trigger the same design-review gate.

    **Architecture doc.** Seed `docs/architecture/design-system.md` describing: extraction philosophy (machine-readable vs narrative), where `design-language.md` fits, when extraction regenerates vs operator edits, relationship between `docs/design-system/` and the semantic index, token-build pipeline stub and follow-on plan, rollback path, backup cleanup. Cross-link from `docs/ARCHITECTURE.md` and from `docs/design-system/index.md`.

    **Storybook exclusion statement** must appear in both `seed-040` guidance and in the generated `docs/design-system/README.md`.

    **Split B — pattern and surface depth (wave `12arn-enh design-system-pattern-and-surface-depth`).** Adds the following to the core tree. Create these paths when the Split B wave is admitted and implemented; all are merge-safe stubs:

    ```text
    docs/design-system/
    ├── patterns/
    │   ├── navigation/   _index.json + README.md
    │   ├── feedback/     _index.json + README.md
    │   ├── data/         _index.json + README.md
    │   └── trust/        _index.json + README.md
    ├── state-patterns/
    │   ├── _index.json + README.md
    │   └── {loading,empty,error,success}/  _index.json + README.md
    ├── validation-patterns/
    │   ├── _index.json + README.md
    │   └── required-field.md, format-validation.md, async-validation.md,
    │       error-display.md, success-confirmation.md
    ├── content/
    │   ├── README.md, voice.md, microcopy.json, formatting.md, i18n.md,
    │   │   rtl-layout.md, locale-formats.md, brand-legal.md
    ├── foundations/   (extend; add)
    │   └── shell.md, density.md, responsive.md, grid.md, z-index.md,
    │       iconography.md, data-visualization.md, media-motion.md
    ├── accessibility/ (extend; add)
    │   └── focus.md, keyboard.md, screen-reader.md
    ├── tokens/        (extend; add)
    │   └── borders.tokens.json, focus.tokens.json, z-index.tokens.json, motion.tokens.json
    ├── icons/         _index.json + README.md + svg/ + exports/
    ├── illustrations/ _index.json + README.md
    ├── logos/         _index.json + README.md
    ├── images/        _index.json + README.md + REVIEW.md + raw/
    └── skills/        README.md + {nine SKILL.md files}
    ```

    `spec.json` behavioral fields (`states`, `responsive`, `motion`, `accessibility`, `content`) are populated — not added — by Split B. The core seed emits them as `null`; Split B populates shapes where source evidence exists; keys are never removed.

    `gaps.md` extended categories (Split B adds): `patterns`, `navigation`, `shell`, `feedback`, `data`, `trust`, `i18n`, `locale`. A **Best-practice risks** section is also required — list patterns that violate design-system best practices (raw hex in components, missing reduced-motion, weak contrast, dark-mode as background-only swap, inconsistent validation timing, ad-hoc microcopy, raw z-index escalation, chart colors inaccessible for color-vision deficiencies, missing keyboard escape from overlays). Advisory unless directly blocking ACs.

    **Split B semantic validators** (implemented in `wave_lint_lib/design_system_surface_validators.py`): WCAG contrast check from `accessibility/contrast-report.json`; extended mode parity for new extended token files; reduced-motion check when `motion.tokens.json` has non-null duration tokens; icon sanity (square viewBox, `currentColor` unless multicolor); keyboard pattern presence check; state coverage check.

    **Split C — bootstrap and governance (wave `12arn-enh design-system-bootstrap-and-governance`).** Adds the following to the core tree:

    ```text
    docs/design-system/
    └── platforms/   README.md + per-surface subdirectories
    ```

    **`sourceStrategy` full semantics (Split C; `external-reference` added in `1p799`):** `figma-extract` — primary evidence is Figma variables/styles/components. `repo-evidence-only` — primary evidence is checked-in code. `visual-bootstrap` — primary evidence is screenshots/reference URLs/decks (no-DS path; outputs are non-normative until explicit operator promotion). `hybrid` — combination; `evidenceTypes` lists all active sources. `external-reference` — the canonical system lives elsewhere (a declared external source-of-truth with its own build); the contract emits the thin reference index that points at it via `externalReference` rather than extracting a parallel mirror (see the three-mode model above).

    **`manifest.json` Split C fields:** `targetSurfaces` (required; infer from `docs/repo-profile.json` ui_roots + native folder inspection; unknown surfaces → gaps); `platformStandards[]` (required per declared surface; fields: `surface`, `standard`, `referenceVersion` (required — freeform string for HIG drift tracking), `departures`); `deprecations` (optional array of `{kind, id, supersededBy?, sunset?, reason}`); `productClasses` (records not-applicable classes explicitly).

    **No-design-system bootstrap path (Split C):** when inventory finds no coherent design-system source, collect substitute evidence (screenshots, brand PDFs, reference URLs) under `docs/design-system/images/raw/` or referenced in `manifest.json.provenance`. Emit the standard skeleton with all semantic files as explicit `null`. Non-normative proposals appear in `gaps.md` or an appendix, clearly tagged `proposed-from-best-practices`. Never merge proposals into `semantic.tokens.json` without explicit operator promotion. `docs/design-system/README.md` must state that visual-bootstrap outputs require human sign-off before implementation waves treat tokens as normative.

    **Bootstrap evidence confidence:** all items from `visual-bootstrap` sources default to `low` confidence in `source-map.json`. Low-confidence items require a `gaps.md` entry. To present bootstrap items as higher-trust, the operator must add an acknowledgment line in `manifest.json.provenance.acknowledgments`.

    **Per-surface deltas:** token or component differences by surface live in `platforms/<surface>/` with markdown + optional token overrides. `manifest.json.platformStandards[].overrides` points to the per-surface path. The subtree holds narrative; the manifest entry is the machine index.

    **Deprecation fields — `components/_index.json`:** each entry may include `deprecated: true`, `supersedes: <id>`, `sunset: <ISO-8601 date>`. Extraction must preserve these across runs — never strip them.

    **Conditional product-class extensions (Split C; only when inventory signals the class):**
    - Email-heavy: `patterns/email/_index.json` with `maxWidth`, `safeFonts`, `darkModeStrategy`, `supportedClients`, `imageHandling`.
    - Print/PDF: `patterns/print/_index.json` with `pageSize`, `margins`, `colorMode`, `bleed`, `fontEmbedding`.
    - Offline-first: `patterns/offline/_index.json` with `offlineIndicator`, `conflictResolution`, `syncStates`, `cacheStrategy`.
    - Notification-heavy: `patterns/notifications/_index.json` with `channels`, `priorityLevels`, `groupingRules`, `sounds`, `badgeBehavior`.

    **Split C governance validators** (implemented in `wave_lint_lib/design_system_governance_validators.py`): `sourceStrategy` enum (incl. `external-reference`); `targetSurfaces` non-empty; `platformStandards[].referenceVersion` present per surface; visual-bootstrap proposal guard (no `proposed-from-best-practices` in `semantic.tokens.json`); deprecated component must have `supersededBy` or `sunset`; `platformStandards[].overrides` paths exist. The module also exposes the pure `classify_design_system_mode(design_evidence)` helper (wave `1p799`) the seeds consume to set `design_system.mode`. **Surface/manifest validator** (`design_system_validators.py`): under `external-reference` it accepts the thin tree (absent `tokens/`/`exports/`), requires the `externalReference` block, and rejects a missing/empty/unresolvable `externalReference.tokenSource` — `canonicalRoot == "docs/design-system"` stays enforced across all modes.

15. On a fresh install, create `docs/architecture/contracts/index.md` by copying `.wavefoundry/framework/install/behavior-contracts-index.template.md`. Set its owner and verification date. Add a short entry for each verified contract within the intended audience, linking to the maintained source even when it lives elsewhere. Keep project-authored indexes and pages on rerun.
    - Keep one `## Adding a contract` heading. Place each contract link in a bullet before it. For `wf_new_contract`, exactly one matching `index.md` must serve the existing collection from that directory up to its allowed root. Refer missing, custom or ambiguous layouts to the owner for manual indexing. Preserve the template's preview, create, retry and CLI guidance.
    - Follow seed 230 for finished contract drafts. Use a plain title such as `# Checkout API`, one plain line each for `Owner:`, `Status:` and `Last verified:`, substantive `## Behavior` and `## Evidence` with `Source:` and `Tests:` references.
    - Inventory existing contract collections, indexes, links and publication rules first. Where an established collection already exists, including `docs/specs/`, preserve it in place. If both homes exist, retain their contents and report conflicting ownership or destinations. Use the upgrade preview before relocating any page or widening what the site exposes.
    - Keep a change spec in the configured plans root until admission moves it into its wave. Exclude historical change packages under `docs/specs/changes/` from contract inventories. Record durable design choices in `docs/architecture/decisions/`.
16. Ensure seeded workflow and policy docs have canonical homes that distinguish durable operating policy from refreshable state snapshots.
17. When creating or refreshing `docs/contributing/build-and-verification.md`, include a **Wave framework pack upgrade verification** section (use that exact heading or an equivalent clearly titled subsection under **Verification**). The section must be actionable for any repository that vendors `.wavefoundry/framework/` and must document, at minimum:
    - **Bring the pack in:** either (a) place a semver `wavefoundry-MAJOR.MINOR.PATCH.<build>.zip` at the **repository root**, in `~/.wavefoundry/`, or in `~/.wavefoundry/dist/` (from **Package Wavefoundry** — `docs/prompts/package-wavefoundry.prompt.md` when that prompt exists) and run **Upgrade Wavefoundry** (legacy: **Upgrade wave framework** / **Upgrade wave context**) so `seed-160` **step 0** adopts the highest semver zip, stages it under `.wavefoundry/framework/`, runs `wf render-surfaces`, and continues full reconciliation; or (b) merge or copy into `.wavefoundry/framework/` then run **Upgrade Wavefoundry** (legacy: **Upgrade wave framework** / **Upgrade wave context**) without relying on an adopted zip.
    - **What step 0 ignores:** archives with non-matching names and zips outside the repository root / `~/.wavefoundry/` / `~/.wavefoundry/dist/` search paths do not trigger automatic unpack — manual steps required when those are used.

    - **Docs gate:** **Agents:** prefer MCP **`wf_garden_docs`** (when metadata needs refresh) then **`wf_validate_docs`**. **Operators / CI / no MCP:** `wf docs-gardener && wf docs-lint` (or the repo’s equivalent docs verification commands discovered from checked-in scripts).
    - **Review:** diff review of pack, hooks (`.claude/`, `.cursor/`, `.github/hooks/`, etc.), `docs/prompts/`, manifests — then commit.
    - **Cross-links:** point to `docs/prompts/upgrade-wavefoundry.prompt.md` and `.wavefoundry/framework/seeds/160-upgrade-wavefoundry.prompt.md` for full behavior, edge cases (multiple zips and multi-location semver selection), and version guard; point to `docs/prompts/package-wavefoundry.prompt.md` when packaging is in scope.
    - **Product build scope:** state that product compile/format gates (for example `./debug`, `./reformat`) are not required solely for pack-only adoption unless implementation sources changed.
    - **`scripts/build_pack.py` semantics** (must match the checked-in script; document in `docs/prompts/package-wavefoundry.prompt.md` when that prompt exists): `--version MAJOR.MINOR.PATCH` is required and packaging is blocked below `1.0.0`; the zip filename is `wavefoundry-MAJOR.MINOR.PATCH.<build>.zip` in `~/.wavefoundry/dist/` by default unless `--output` is passed; `<build>` is a standalone 4-character base36 pure-time build suffix (5-minute buckets on a pinned build epoch, independent of the lifecycle-ID policy); immediately before writing the archive, the script overwrites `framework/VERSION` with `MAJOR.MINOR.PATCH+<build>`, requires manifest `framework_revision` consistency unless `--skip-manifest-check` is used, then writes the source-only archive. No framework index is built or shipped — the framework's seeds and README fold into each project's docs index at setup/upgrade.
    - **Bidirectional linking:** when seeding or refreshing `docs/prompts/upgrade-wavefoundry.prompt.md`, include a **Verification checklist** (or equivalent) subsection pointing back to this **Wave framework pack upgrade verification** section so operators have one ordered command list in `build-and-verification.md` and narrative detail in the upgrade prompt.
    - In `docs/contributing/build-and-verification.md`, include a **Git commits** subsection aligned with `AGENTS.md` → **Git commits (operator-owned)** from seed 050. Agents must present or confirm the exact scope and must not run `git commit` unless the operator explicitly instructs them to finalize that reviewed scope in the **current** request. Approval to implement does not authorize a commit. Backfill missing guidance and preserve project additions.

Required target-repo outputs:

- canonical docs index structure, including `docs/architecture/contracts/index.md` for fresh installations
- wave, memory, prompt-manifest, and other refreshable artifact homes
- persona directory
- project overview reference doc
- `docs/references/roles.md` for doc metadata conventions
- `docs/architecture/decisions/template.md` when decisions/README is in scope
- execution-plan and refreshable-artifact anchor files
- canonical homes for project-specific workflow, review, verification, and operational procedure docs
- `docs/contributing/build-and-verification.md` including **Git commits** (operator-owned policy per task 17) and **Wave framework pack upgrade verification** when the repository vendors the wave-context framework pack (task 17)
- `docs/design-system/design-language.md` seeded from `design_evidence` when `docs/repo-profile.json` `design_system.design_evidence.detected` is `true` (task 13)
- `docs/design-system/index.md` listing design artifacts with status and purpose (task 13)
- `docs/design-system/` extraction contract tree (task 14): `manifest.json`, `AGENTS.md`, `DESIGN.md`, `gaps.md`, `VALIDATION.md`, `README.md`, token files, exports stubs + README, component index, foundations, accessibility, `docs/design-system/` meta files
- `docs/architecture/design-system.md` hub doc (task 14)

Guardrails:

- Durable seeded docs should live in the topical folder that matches their role under `docs/`.
- Place refreshable artifacts in the topical folder that matches their role instead of a dedicated generated directory.
- Make regeneration expectations explicit in the artifact doc or nearby canonical docs when a file is refreshed by tooling.
- Do not encode project behavior only in refreshable artifacts when it should live in canonical docs.
- The seeded `docs/references/project-overview.md` should explain the project workflow, the major canonical docs, the generic agents or roles in use, any synthesized project personas, and how those participants collaborate across planning, implementation, review, and handoff.
- Do not treat docs seeding as satisfied by folder creation alone; ensure canonical policy/procedure docs are expected to hold actionable project-specific guidance.
- Do not create `docs/specs/changes/` — it is the old in-flight spec workspace and is superseded by the consolidated spec model. If it already exists in the repository, treat it as legacy material for baseline capture.
- The plan-template is the single source of truth for new specs; do not seed any template that requires a separate spec package alongside the plan.
