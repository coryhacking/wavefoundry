// generated — do not edit directly
// Typed design token constants generated from the DTCG source.

export type TokenMode = "dark" | "light";
export type TokenName =
  | "color.accent.base"
  | "color.accent.brand"
  | "color.accent.crestbase"
  | "color.accent.cresttip"
  | "color.accent.footer"
  | "color.accent.mid"
  | "color.accent.soft"
  | "color.action.hover"
  | "color.action.onprimary"
  | "color.action.primary"
  | "color.feedback.danger"
  | "color.feedback.dangersoft"
  | "color.feedback.draft"
  | "color.feedback.draftsoft"
  | "color.feedback.neutral"
  | "color.feedback.neutralsoft"
  | "color.feedback.review"
  | "color.feedback.reviewsoft"
  | "color.feedback.success"
  | "color.feedback.successsoft"
  | "color.feedback.warn"
  | "color.feedback.warnsoft"
  | "color.focus.ring"
  | "color.ink.muted"
  | "color.ink.primary"
  | "color.series.acs"
  | "color.series.changes"
  | "color.series.files"
  | "color.series.index"
  | "color.series.tasks"
  | "color.series.waves"
  | "color.surface.border"
  | "color.surface.page"
  | "color.surface.panel"
  | "color.surface.rail"
  | "color.surface.railborder"
  | "elevation.base"
  | "elevation.lg"
  | "elevation.sm"
  | "font.body"
  | "font.heading"
  | "font.mono"
  | "radius.lg"
  | "radius.md"
  | "radius.sm"
  | "space.1"
  | "space.2"
  | "space.3"
  | "space.4"
  | "space.5"
  | "space.6"
  | "space.7";

export type TokenMap = Record<TokenName, string>;

export const tokens: TokenMap = {
  "color.accent.base": "#006D91",
  "color.accent.brand": "#064766",
  "color.accent.crestbase": "#064766",
  "color.accent.cresttip": "#008383",
  "color.accent.footer": "#064766",
  "color.accent.mid": "#75868B",
  "color.accent.soft": "#E9F1F3",
  "color.action.hover": "#064766",
  "color.action.onprimary": "#FFFFFF",
  "color.action.primary": "#006D91",
  "color.feedback.danger": "#AA362D",
  "color.feedback.dangersoft": "#F9F1F0",
  "color.feedback.draft": "#5744A1",
  "color.feedback.draftsoft": "#F3F2F8",
  "color.feedback.neutral": "#50616A",
  "color.feedback.neutralsoft": "#F3F4F5",
  "color.feedback.review": "#5744A1",
  "color.feedback.reviewsoft": "#F3F2F8",
  "color.feedback.success": "#006A59",
  "color.feedback.successsoft": "#EDF5F3",
  "color.feedback.warn": "#884900",
  "color.feedback.warnsoft": "#F7F2ED",
  "color.focus.ring": "#5744A1",
  "color.ink.muted": "#50616A",
  "color.ink.primary": "#151515",
  "color.series.acs": "#087D67",
  "color.series.changes": "#7855B6",
  "color.series.files": "#B04773",
  "color.series.index": "#00758B",
  "color.series.tasks": "#A25B04",
  "color.series.waves": "#3975B9",
  "color.surface.border": "#CDD9DC",
  "color.surface.page": "#F7F7F2",
  "color.surface.panel": "#FFFFFF",
  "color.surface.rail": "#FFFFFF",
  "color.surface.railborder": "#CDD9DC",
  "elevation.base": "0 1px 4px rgba(33, 37, 41, 0.12), 0 2px 8px rgba(33, 37, 41, 0.07)",
  "elevation.lg": "0 4px 16px rgba(33, 37, 41, 0.14), 0 1px 4px rgba(33, 37, 41, 0.08)",
  "elevation.sm": "0 1px 3px rgba(33, 37, 41, 0.10)",
  "font.body": "system-ui,-apple-system,\"Segoe UI\",sans-serif",
  "font.heading": "system-ui,-apple-system,\"Segoe UI\",sans-serif",
  "font.mono": "ui-monospace,Consolas,monospace",
  "radius.lg": "16px",
  "radius.md": "8px",
  "radius.sm": "4px",
  "space.1": "0.25rem",
  "space.2": "0.5rem",
  "space.3": "0.75rem",
  "space.4": "1rem",
  "space.5": "1.5rem",
  "space.6": "2rem",
  "space.7": "3rem",
};

export const tokensByMode: Record<TokenMode, TokenMap> = {
  "dark": {
    "color.accent.base": "#66D3ED",
    "color.accent.brand": "#91CBE7",
    "color.accent.crestbase": "#50AEFA",
    "color.accent.cresttip": "#80F4DB",
    "color.accent.footer": "#91CBE7",
    "color.accent.mid": "#8FA9BF",
    "color.accent.soft": "#233F59",
    "color.action.hover": "#A6EBF8",
    "color.action.onprimary": "#101010",
    "color.action.primary": "#66D3ED",
    "color.feedback.danger": "#FF998F",
    "color.feedback.dangersoft": "#2E2625",
    "color.feedback.draft": "#C6B9FF",
    "color.feedback.draftsoft": "#2A292E",
    "color.feedback.neutral": "#B7CADA",
    "color.feedback.neutralsoft": "#19324B",
    "color.feedback.review": "#C6B9FF",
    "color.feedback.reviewsoft": "#2A292E",
    "color.feedback.success": "#70DFC0",
    "color.feedback.successsoft": "#232C29",
    "color.feedback.warn": "#FFC36B",
    "color.feedback.warnsoft": "#2E2922",
    "color.focus.ring": "#C6B9FF",
    "color.ink.muted": "#B7CADA",
    "color.ink.primary": "#F5F5F5",
    "color.series.acs": "#56DBB6",
    "color.series.changes": "#BAA0FF",
    "color.series.files": "#FF91BB",
    "color.series.index": "#63DDEA",
    "color.series.tasks": "#FFBE60",
    "color.series.waves": "#65B6FF",
    "color.surface.border": "#36526C",
    "color.surface.page": "#101010",
    "color.surface.panel": "#102337",
    "color.surface.rail": "#102337",
    "color.surface.railborder": "#36526C",
    "elevation.base": "0 8px 24px rgba(0, 0, 0, 0.50), 0 1px 3px rgba(0, 0, 0, 0.30)",
    "elevation.lg": "0 20px 48px rgba(0, 0, 0, 0.65), 0 2px 8px rgba(0, 0, 0, 0.40)",
    "elevation.sm": "0 2px 8px rgba(0, 0, 0, 0.35)",
    "font.body": "system-ui,-apple-system,\"Segoe UI\",sans-serif",
    "font.heading": "system-ui,-apple-system,\"Segoe UI\",sans-serif",
    "font.mono": "ui-monospace,Consolas,monospace",
    "radius.lg": "16px",
    "radius.md": "8px",
    "radius.sm": "4px",
    "space.1": "0.25rem",
    "space.2": "0.5rem",
    "space.3": "0.75rem",
    "space.4": "1rem",
    "space.5": "1.5rem",
    "space.6": "2rem",
    "space.7": "3rem",
  },
  "light": {
    "color.accent.base": "#006D91",
    "color.accent.brand": "#064766",
    "color.accent.crestbase": "#064766",
    "color.accent.cresttip": "#008383",
    "color.accent.footer": "#064766",
    "color.accent.mid": "#75868B",
    "color.accent.soft": "#E9F1F3",
    "color.action.hover": "#064766",
    "color.action.onprimary": "#FFFFFF",
    "color.action.primary": "#006D91",
    "color.feedback.danger": "#AA362D",
    "color.feedback.dangersoft": "#F9F1F0",
    "color.feedback.draft": "#5744A1",
    "color.feedback.draftsoft": "#F3F2F8",
    "color.feedback.neutral": "#50616A",
    "color.feedback.neutralsoft": "#F3F4F5",
    "color.feedback.review": "#5744A1",
    "color.feedback.reviewsoft": "#F3F2F8",
    "color.feedback.success": "#006A59",
    "color.feedback.successsoft": "#EDF5F3",
    "color.feedback.warn": "#884900",
    "color.feedback.warnsoft": "#F7F2ED",
    "color.focus.ring": "#5744A1",
    "color.ink.muted": "#50616A",
    "color.ink.primary": "#151515",
    "color.series.acs": "#087D67",
    "color.series.changes": "#7855B6",
    "color.series.files": "#B04773",
    "color.series.index": "#00758B",
    "color.series.tasks": "#A25B04",
    "color.series.waves": "#3975B9",
    "color.surface.border": "#CDD9DC",
    "color.surface.page": "#F7F7F2",
    "color.surface.panel": "#FFFFFF",
    "color.surface.rail": "#FFFFFF",
    "color.surface.railborder": "#CDD9DC",
    "elevation.base": "0 1px 4px rgba(33, 37, 41, 0.12), 0 2px 8px rgba(33, 37, 41, 0.07)",
    "elevation.lg": "0 4px 16px rgba(33, 37, 41, 0.14), 0 1px 4px rgba(33, 37, 41, 0.08)",
    "elevation.sm": "0 1px 3px rgba(33, 37, 41, 0.10)",
    "font.body": "system-ui,-apple-system,\"Segoe UI\",sans-serif",
    "font.heading": "system-ui,-apple-system,\"Segoe UI\",sans-serif",
    "font.mono": "ui-monospace,Consolas,monospace",
    "radius.lg": "16px",
    "radius.md": "8px",
    "radius.sm": "4px",
    "space.1": "0.25rem",
    "space.2": "0.5rem",
    "space.3": "0.75rem",
    "space.4": "1rem",
    "space.5": "1.5rem",
    "space.6": "2rem",
    "space.7": "3rem",
  },
};
