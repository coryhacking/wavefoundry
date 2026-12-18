# Design system validation

Owner: Engineering
Status: active
Last verified: 2026-12-17

The [contrast report](accessibility/contrast-report.json) covers 104 token pairs, including the Crest gradient endpoints, across light and dark themes. Recomputed against the Midnight panel and updated dark palette on 2026-12-17. All passed their thresholds. Minimum text contrast was 5.10 to 1 and minimum non-text contrast was 3.528 to 1.

The dashboard overview was checked in Chrome with keyboard focus and theme switching. At 375 pixels the file totals split inside numbers. The revised cards stack through 420 pixels and allow wrapping between totals. Checks at 320, 390, 460 and 1280 pixels found no page overflow or split totals.

These checks cover the overview and token pairs. Screen reader behavior remains unverified.

## Interactive guide

Chrome rendered all 53 examples across 16 components in light mode at 320 pixels and dark mode at 1280 pixels. The dependency example produced an SVG. Filtering icons by “graph” returned one result and filtering semantic tokens by “radius” returned three. Escape dismissed the sample modal and restored focus to its launch button after unmount. Focus restoration is provided by the example wrapper.


### Neutral dark mode and offline preview

Chrome rendered all 53 selections from the checkout at 1350 pixels in light mode and 1280 pixels in dark mode. A standalone copy rendered all 53 in dark mode at 320 pixels, including the dependency graph. The sticky desktop outline sits to the left of the content. Hover lifted the first tile, Panel expanded inline and Escape dismissed Dialog. A separate WebKit check with file access limited to the guide confirmed dark mode, the active badge, five icons, three elevation examples and an open dialog.

The five icon centerlines matched their label centers at 320 and 1100 pixels in light and dark mode. The lowest measured badge border contrast was 3.72 to 1 across the six displayed states and both modes. The compact table occupied 340 × 97 pixels in a 136-pixel-high preview on desktop. The icon study switched between four lifts at 320 and 1100 pixels without page overflow.
