# Design

The Phase 08 brief fixes this world. It is an operator console, not a marketing page.

## Mode

Operate.

## Color

| Token | Value | Use |
|---|---|---|
| canvas | `#F8FAFC` | Page background |
| surface | `#FFFFFF` | Panels and forms |
| sidebar | `#0F172A` | Navigation column |
| accent | `#059669` | Primary actions and the active nav item |
| link | `#2563EB` | Secondary actions and chart history |
| ink | `#0F172A` | Primary text |
| muted | `#64748B` | Secondary text on white |
| line | `#E2E8F0` | Borders |
| warning | `#D97706` | Pending and synthetic labels |
| danger | `#DC2626` | Errors |
| success | `#15803D` | Confirmed success |

Sidebar text is `#E2E8F0` on navy. Muted sidebar text is `#94A3B8`, which stays above 4.5:1 on `#0F172A`. Do not put `#64748B` on the sidebar.

## Type

Inter. Headings are semibold, 1.25–1.5rem. Body is 0.95rem. Tables use tabular numerals. No eyebrow labels above headings.

## Shell

A fixed navy sidebar lists the ten destinations. The content column is the slate canvas with white panels. Below 768px the sidebar collapses behind a menu button. Focus rings are 2px emerald.

## Charts

History is a solid blue line. Predictions are a dashed emerald line. A chart with only predictions says that actuals are not in the response. No decorative sparklines.

## States

Loading is a skeleton. Empty names the missing record and the action that would create it. Errors quote the API code and tell the person to retry.
