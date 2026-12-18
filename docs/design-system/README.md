# Wavefoundry design system

Owner: Engineering
Status: active
Last verified: 2026-12-17

Open the [visual guide](wavefoundry-design-system.html) locally to switch themes, try controls and export the Crest. Jump to the [component explorer](wavefoundry-design-system.html#library), [icons](wavefoundry-design-system.html#glyphs), [layout recipes](wavefoundry-design-system.html#patterns) or [token reference](wavefoundry-design-system.html#reference). The guide loads dashboard files directly from the checkout. A standalone copy includes the same CSS, WFDS and vendored libraries for offline previews. Links to other files still require the checkout.

Run `docs/design-system/bin/build-guide` after changing the dashboard, icon registry, component specs or token exports. It refreshes the offline bundle and embedded reference data. Verify with `docs/design-system/bin/build-guide --check`. Add a live example when registering a new component.

The [icon studies](wavefoundry-icon-studies.html) preserve the alternatives for comparison.

Use the 6 / 6 Crest with the Coastal Blue to Deep Water gradient for the mark, Ink for reading and Open Ocean for primary actions. On Graphite pages and Charcoal panels, use the Foam to Surf gradient for the mark and Sea Spray for actions. Pair each status color with a label.

Start with the [component audit](components/README.md) and [design index](index.md). After changing tokens, run `docs/design-system/bin/build-tokens` from the repository root and verify with `docs/design-system/bin/build-tokens --check`. The packaged dashboard carries its own CSS. Check both themes there whenever the palette changes.
