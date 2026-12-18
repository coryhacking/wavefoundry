# Accessibility

Owner: Engineering
Status: active
Last verified: 2026-12-17

The [contrast report](contrast-report.json) checks resolved semantic colors from both themes. Each row names the foreground and background keys in [the JSON export](../exports/json/tokens.json). The manifest counts these checks.

Normal text needs 4.5∶1. Focus rings and control boundaries need 3∶1 against adjacent surfaces. Reserve `color.surface.border` for decorative dividers. Use `color.accent.mid` for control edges on page and panel surfaces.

These calculations cover opaque token pairs. Check rendered states, keyboard navigation and screen reader output separately.
