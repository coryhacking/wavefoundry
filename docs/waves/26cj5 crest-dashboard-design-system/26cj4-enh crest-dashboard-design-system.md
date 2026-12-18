# Adopt Crest and ocean colors across the design system and dashboard

Spec ID: `26cj4-enh crest-dashboard-design-system`
Spec Status: `implemented`
Owner: Engineering
Status: implemented
Last verified: 2026-12-17
Wave: 26cj5 crest-dashboard-design-system

## Rationale

The approved Crest study and style guide live outside the design system. The shipped dashboard and its reference palette still use the earlier identity.

## Product Intent

Operators recognize the same mark, hierarchy and status meanings in the reference pages and working dashboard across both themes.

## Requirements

1. Move both HTML studies to the design system. Prefer Crest, Deep Water and Ink, with Open Ocean actions, Ice on dark, Sea Spray, Kelp, Amber, Coral and Iris.
2. Reconcile the component inventory, visual foundations, generated tokens and shipped assets. Preserve keyboard behavior and local operation.

## Scope

Design system documentation, token build outputs, dashboard assets and regression checks. No changes to operator permissions, data or server APIs.

## Acceptance Criteria

- [x] AC-1 Both local guides open from the design system, cross-link and show the same Crest defaults, swatches, typography and usable controls.
- [x] AC-2 Evaluate all indexed components and record dispositions. Align light and dark tokens, brand assets, foundations and regenerated exports. Check text contrast on actual surfaces.
- [x] AC-3 Dashboard shell, iconography, status states, charts and controls reflect the system in both themes. Check actual rendering, focus, narrow layouts and regressions. Color alone never identifies a status.

- [x] AC-4 README and suitable GitHub surfaces use accessible Crest artwork and matching colors. Stamp both legacy purple and Deep Water 064766 version badges in regression tests, preserving the selected color and unrelated badges. Preserve template behavior.

## Tasks

- [x] Relocate and reconcile HTML studies.
- [x] Audit component usage and rebuild design system assets.
- [x] Apply dashboard styling and verify both themes.

- [x] Update repository branding and verify links.

## Agent Execution Graph

1. Coordinate palette and Crest geometry before independent edits to documentation, reference pages and runtime surfaces.
2. Integrate changes and verify exports, dashboard and examples together.

## Serialization Points

- `docs/design-system/`
- `.wavefoundry/framework/dashboard/dashboard.css`
- `.wavefoundry/framework/dashboard/dashboard.html`
- `.wavefoundry/framework/dashboard/dashboard.js`
- `.wavefoundry/framework/dashboard/ds/wfds.js`

- `README.md`
- `.github/`

- `.wavefoundry/framework/scripts/build_pack.py`
- `.wavefoundry/framework/scripts/tests/test_build_pack.py`

## Affected Architecture Docs

[Design system](../../architecture/design-system.md)

## AC Priority

| AC | Priority | Rationale |
| --- | --- | --- |
| AC-1 | required | Discoverable examples |
| AC-2 | required | Consistent design contract |
| AC-3 | required | Usable shipped UI |
| AC-4 | required | Repository identity |

## Progress Log

- 2026-12-17 — Scoped the identity migration against 1.61.0.

- 2026-12-17 — Audited all 16 components and rebuilt exports. All 92 contrast pairs passed. Chrome exercised both guides at 320, 390 and 1280 pixels and the dashboard overview in both modes, including keyboard focus. Rechecked totals after fixing narrow wrapping. Verified the README stamp on a temporary copy and rendered the 1280 × 640 GitHub preview.

- 2026-12-17 — Fixed the same-origin favicon failure by serving /crest.svg and updated the dashboard assertions. Full framework rerun passed (14,235 tests, 17 skipped, wf-run:4212e0b5404e479a9c84f7174d2955b0).

- 2026-12-17 — Adopted neutral dark surfaces and tested a right-hand outline. Reproduced missing examples outside the checkout. Verified the embedded fallback, interactive elevation examples and local dashboard rendering. See the [validation notes](../../design-system/VALIDATION.md).

- 2026-12-17 — Restored the outline to the left, aligned icons, outlined badges and tightened two-column tables. The current Crest lifts the right stroke by six units. The icon study compares four lifts.

- 2026-12-17 — Selected 6 / 6 Crest with a continuous Coastal Blue to Deep Water gradient. Updated the canonical artwork, light dashboard, favicon, both HTML guides, token exports and offline bundle. Preserved Ice for dark surfaces. All 98 token contrast checks passed.

- 2026-12-17 — Framework verification passed with 14,236 tests and 17 skips (wf-run:ff4e7d3277a24e679862550ae4501479). The subsequent guide-only hero update puts the gradient mark on Paper and groups it with the label.

- 2026-12-17 — Replaced the tile in the guide hero with the wordmark and a wave illustration. Added Foam to Surf for the 6 / 6 mark on dark surfaces across SVG assets, preview, dashboard, favicon, README and both guides. Verified both gradient exports and four solid files. The contrast report now covers 104 pairs.

- 2026-12-17 — Kept the black canvas and changed dark panels to Midnight with raised blue cards. Added six metric colors to the design system and guide. Verified in Chrome that each of the four progress bars matches its card in both themes.

- 2026-12-17 — Restored category colors on the five lifecycle stages and agent groups. Checked both themes in Chrome and verified the Review agent and Prepare Wave dialog header accents in light mode.

## Decision Log

- Keep dashboard assets self-contained and verify parity with the design token source.

## Risks

Literal colors and cached assets may obscure theme drift. Exercise representative routes and compare both modes.

## Session Handoff

Retain earlier unrelated arc and report work.
