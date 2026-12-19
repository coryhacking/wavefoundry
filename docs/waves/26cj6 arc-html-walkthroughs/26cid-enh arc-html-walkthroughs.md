# Generate an offline walkthrough when planning an arc

Spec ID: `26cid-enh arc-html-walkthroughs`
Spec Status: `implemented`
Owner: Engineering
Status: implemented
Last verified: 2026-12-19
Wave: 26cj6 arc-html-walkthroughs

## Rationale

The [26916 prototype](../../arcs/26916%20install-once-initialize-anywhere/arc-install-once-initialize-anywhere.html) explains a design before its first wave. Maintaining separate status prose by hand risks drift. Existing bespoke reports must survive.

## Product Intent

A contributor opening any planned arc can explain its intended outcome, trace one consequential decision, distinguish shipped work from proposals and follow the evidence to the next decision. Support Horizon 3 handoffs.

## Requirements

1. Extend the canonical Plan arc seed and reconcile its prompt and skill guidance. On creation and authorized revision, write one sibling HTML companion and a relative backlink. Respect configured vocabulary, roots and legacy record identity. No writes on read-only requests.
2. Render intent, boundaries, decision rationale and alternatives, an accessible architecture or workflow diagram, an example, proposed path, delivery status, evidence limits and next step. Label simulation and planned behavior. Use a process diagram for nontechnical arcs. Omit unsupported claims.
3. Parse the arc into a typed view with a Markdown parser. Resolve explicit delivery links against configured record roots. Read current wave status from the linked record, flag conflicts with the arc summary and show unknown for missing or ambiguous records. Never count historical citations as delivery. Handle older free-form records with an explicit mapping preview.
4. Generate deterministic offline HTML from escaped data and bundled templates. Embed the source revision or digest and dates. Refresh affected companions on authorized wave status transitions and arc updates. Expose a read-only drift check and explicit rebuild for manual edits. Failed refresh leaves the previous page intact and reports recovery without changing lifecycle authority.
5. Provide preview-first backfill across existing arcs. Preserve custom reports, reject path escapes and linked destinations, replace only owned outputs atomically and show conflicts. Avoid remote assets, private transcripts and executable Markdown.

6. Give each section a stable anchor. Keep a sticky contents column beside the article, highlight the current section while scrolling and open collapsed destinations. On narrow screens use a compact sticky menu with keyboard navigation and unobscured targets.

## Scope

Plan arc, shared renderer, status refresh and backfill. No new approval gate, dashboard dependency or rewrite of project-owned guides.

## Acceptance Criteria

- [x] AC-1 A new arc with zero waves and a nontechnical arc both open offline with a legible diagram, decision and next action. A reader can distinguish proposals from completed work.
- [x] AC-2 A linked wave moves from planned to closed. The refreshed page reflects its record, flags a conflicting summary and excludes historical links. Missing records stay unknown.
- [x] AC-3 Repeat generation is byte stable. A manual edit triggers drift detection. Read-only and failed runs preserve existing files and approvals.
- [x] AC-4 Backfill previews legacy and renamed profiles without overwriting a custom page. Malicious markup and unsafe paths cannot execute or escape. Verify active contents links during scroll and deep linking, keyboard navigation, narrow screens, reduced motion, print and local links.

## Tasks

- [x] Inventory existing layouts and agree on the delivery mapping and diagram inputs.
- [x] Implement parser, offline renderer, refresh and recovery. Reconcile seed and consuming prompts.
- [x] Verify fixtures and preview backfill on this repository before any bulk write.

## Agent Execution Graph

1. Planner and technical writer define the reading sequence and examples.
2. Implementer owns generation and workflow integration. QA and security independently challenge freshness, accessibility and containment.

## Serialization Points

- `docs/prompts/plan-arc.prompt.md`
- `.wavefoundry/framework/scripts/record_paths.py`

## Affected Architecture Docs

[Architecture](../../ARCHITECTURE.md) and the Plan arc workflow.

## AC Priority

| AC | Priority | Rationale |
| --- | --- | --- |
| AC-1 | required | Useful handoff |
| AC-2 | required | Accurate status |
| AC-3 | required | Safe regeneration |
| AC-4 | required | Portable and safe delivery |

## Progress Log

- 2026-12-17 — Staged from the 26916 walkthrough request.

- 2026-12-17 — Compared 26916 with 2633g. The first has an empty Delivery waves table and earlier citations. The second mixes wave and evidence links in Progress and path. Preview the latter for manual mapping.

- 2026-12-17 — Added wf arc-html, the typed Markdown reader, offline renderer, and refresh after committed lifecycle transitions. Reconciled seed 171, the local prompt, skills and architecture. The preview identified four older arcs needing mapping and preserved the 26916 custom page. No backfill applied.
- 2026-12-17 — Verified zero and linked fixtures, conflict and unknown states, drift, repeatability, failed publication, custom pages, unsafe targets and renamed records. A real pause handler updated the linked page. QA and security probes led to regression tests for historical subheadings, free-form mapping, hidden comments, unmatched brackets and edits during publication.
- 2026-12-17 — Chrome opened the garden fixture offline. Checked scroll tracking, direct links, 1250 and 390 pixel layouts, keyboard menu selection, reduced motion, print-to-PDF and local navigation to the linked record.

- 2026-12-17 — Registered the modules for distribution and reload, documented byte-preserving backlink writes in the writer census and regenerated the Claude pre-edit digest. Full framework run wf-run:3d297d6353f14d7dab92636d054c8fe0 passed with 14,254 tests and 17 skips. The final read-check and rename are separate filesystem operations. No concurrent-writer guarantee in that last interval.

## Decision Log

- Count only the first column of a dedicated Delivery waves table, with configured vocabulary equivalents. Show older candidates for confirmation by editing Markdown. Use a constrained Markdown block and inline parser without evaluating embedded HTML. Render explicit diagram steps or a process fallback. Preserve custom pages and manual edits, with an explicit repair option for edited generated pages.
- Scope lifecycle refresh to owned pages referencing the changed record. Recompute from disk after committed transitions and report drift without reversing the transition.


- Build a self-contained snapshot so a checkout works without a server. Keep Markdown authoritative. The prototype uses a manual local reload while this enhancement adds lifecycle refresh.

## Risks

Free-form links may describe dependencies. Require explicit membership before counting them. Avoid a self-referential digest by hashing only source records.

## Session Handoff

Use wf arc-html --check for drift. Confirm legacy membership before writing. No bulk generation authorized. Restart existing MCP sessions to load the lifecycle integration.
