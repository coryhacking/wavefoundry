# Crest adoption by component

Owner: Engineering
Status: active
Last verified: 2026-12-17

Wave 26cj5 applies the [visual guide](../wavefoundry-design-system.html) to the [WFDS inventory](_index.json). These decisions apply in both modes. Retained components inherit the new palette and type through their existing roles.

| Component | Decision | Appearance and behavior |
|---|---|---|
| [icon](icon/spec.json) | Replace mark | Keep WaveMark as the API for Crest. Use the Coastal Blue to Deep Water gradient on light surfaces and Foam to Surf on dark surfaces. Utility glyphs inherit text color. |
| [theme-toggle](theme-toggle/spec.json) | Restyle | Use a medium control with an accent focus ring. The moon offers dark mode and the sun offers light mode. |
| [badge](badge/spec.json) | Remap | Name the state and outline its tinted fill in the same color family. Use Kelp for success, Amber for attention, Coral for blocked and Iris for review or draft. |
| [pill](pill/spec.json) | Retain | Keep Git metadata neutral with a subtle border. Show ahead and behind in text. |
| [chip](chip/spec.json) | Retain | Keep compact tags at the small radius. Use a readable ink label even on tinted backgrounds. |
| [progress-bar](progress-bar/spec.json) | Restyle | Use the matching series color on a soft track. Pair it with the fraction and preserve zero-total handling. |
| [sparkline](sparkline/spec.json) | Restyle | Match the progress track and fill. Keep the accessible done and total counts. |
| [card](card/spec.json) | Retain | Use the panel surface, border and large radius. Reserve medium corners for nested metrics. |
| [dialog](dialog/spec.json) | Retain | Keep native dismissal, a visible close control and large panel corners. Use overlay elevation. |
| [table](table/spec.json) | Restyle | Keep short label and status pairs together with table--compact. Use full width for longer records. |
| [file-tree](file-tree/spec.json) | Remap | Pair Kelp and Coral with signed counts. Keep paths readable in primary ink. |
| [diff-view](diff-view/spec.json) | Remap | Keep + and − prefixes on Kelp additions and Coral removals. Set code in mono. |
| [empty-state](empty-state/spec.json) | Restyle | Use muted copy in a medium frame. Distinguish no results from unavailable data. |
| [section-label](section-label/spec.json) | Retain | Keep short uppercase labels in muted system type. Follow with a descriptive heading. |
| [nav-sidebar](nav-sidebar/spec.json) | Restyle | Show Crest in both widths. Pair active tint with a persistent indicator and current-page semantics. |
| [prose](prose/spec.json) | Retain | Use system text, mono code and underlined accent links. Preserve heading order. |
