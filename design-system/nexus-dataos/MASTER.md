# Design System Master File — NEXUS DataOS v2

> **LOGIC:** When building a specific page, first check `design-system/pages/[page-name].md`.
> If that file exists, its rules **override** this Master file.
> If not, strictly follow the rules below.

**Project:** NEXUS DataOS · **Category:** AI data-ops console · **Style:** Data-Dense Dashboard, evolved
**Direction note:** the skill's Cyberpunk/matrix-green recommendation was evaluated and
**rejected** — neon clichés, no light mode, and brand clash. Brand stays blue/amber + Fira,
light + dark, restrained technical premium.

**Round-3 redesign (2026-10, frontend-design skill, binding):**
- Skill loaded post-install (skill tool needs restart; workflow followed from SKILL.md
  content). Brief wins: brand blue/amber + Fira kept, distinctiveness from composition
  and motion, not new hues.
- Self-critique fixes: kickers are sentence-case/untracked/rule-free (tracked-out
  ALL-CAPS eyebrow was template chrome); "→" dropped from link text; entrance
  motion restricted to async/on-action content (page-enter fade covers static grids);
  mono kept for machine output only (justified by engineering subject).
- Boldness in one place: animated pipeline-flow background (3 dash-flow curves,
  global via root layout, all pages) + single hero typewriter moment (37ch steps,
  caret settles, static wrap <560px, decorative aria-hidden).
- Motion rule: motion where data appears or answers action (SSE timeline, counters,
  meters, LiveProgress, drill-downs); static content renders instantly.

**Round-2 redesign decisions (2026-10, binding):**
- Fresh `--design-system` query returned "AI-Native UI" (purple #7C3AED + cyan,
  Space Grotesk/DM Sans). Palette + fonts **rejected** — brand switch would break
  logo, all pages, video identity for change-for-change-sake. Adopted instead:
  streaming-response guidance (SSE LiveProgress already streams; add staged skeleton +
  `aria-busy` live region), stagger motion tier, chart a11y rules (series never
  hue-only — table fallbacks already present), pre-delivery checklist.
- Visual direction: "instrument console" — eyebrows per section (Ask/Operate/Govern/
  Observe/System), hairline dividers, tabular numerals, meter bars, terminal-style
  hero card, status dots. Controlled variation only: home gets bento feature grid,
  Ask keeps composer-first, dashboards keep KPI-first.
- Contrast fix (binding): `--color-secondary/success/warning` fail 4.5:1 as small
  text on light surfaces → added `--color-*-ink` tokens; text usages (eyebrow,
  info/success/warning badges) must use ink tokens.

---

## Tokens (`frontend/app/globals.css` is the single source)

### Color (light / dark via `[data-theme]`)
background(-elevated), foreground, card(+foreground), surface-hover/active/muted,
muted(+foreground), text-secondary/disabled, border(-subtle/-strong),
primary/secondary/accent(+on-*), success/warning/destructive/info, ring, input,
code-bg/code-fg. **Ink tokens** (`--color-info-ink/success-ink/warning-ink`) are
mandatory for small text on light surfaces; raw secondary/success/warning are
graphics-only. Never hardcode hex in pages — use `var(--color-*)`.

### Type
- Display/page H1: Fira Sans 700, clamp(22–28px), -0.01em, balanced wrap
- Section H2/H3: 17px/16px semibold · Body 15px/1.55 · Muted 13px
- Mono: Fira Code for SQL, numbers, hashes, timings (`td.num`, tabular-nums)

### Spacing / radius / elevation
8px rhythm (`--space-*`); radius sm 6 / 10 / lg 14 / xl 20; shadows
sm/card/lg/xl; cards use `--shadow-card`, dialogs/drawers `--shadow-xl`.

### Motion (meaningful only; `prefers-reduced-motion` renders final state)
micro 120ms · fast 180ms · normal 280ms · slow 450ms, `ease-out` cubic.
Hover lift ≤2px, no layout-shifting transforms. Stagger ≤80ms steps.
Skeleton shimmer, pulse dots only for live/running states.

### Z-index
sticky 20 · dropdown 40 · drawer 50 · dialog 60 · toast 70 · palette 80.

### Breakpoints
375 / 640 / 768 / 1024 / 1440 / 1920. Sidebar ≥1024, topbar nav 768–1024,
drawer + icon actions <1024, KPI 2-col <430px, tables collapse `.opt` <640px.

### Background system
Fixed layers (pointer-events none): radial glow + 44px grid (masked) + SVG grain.
Decorative only; content contrast unchanged. Disabled under reduced motion (static).

---

## Components (`frontend/components/ui.tsx`, `icons.tsx`)

Button (4 kinds, sm) · IconButton (aria-label) · Field (label/hint/error, aria-invalid) ·
Badge (text+dot, never color-only) · StatusIndicator (pulse = live only) ·
Card (+lift/flat) · StatCard · PageHeader/SectionHeader · DataTable (sortable via
buttons with aria-sort, paginated, responsive, ReactNode cells) · Pagination ·
Tabs (tablist semantics) · Dialog (focus-first, Esc, scrim click) · Tooltip (CSS,
hover+focus) · Toasts (aria-live, auto-dismiss) · Timeline (expandable steps,
done/active/failed states) · Sparkline (with text fallback) · AnimatedCounter
(reduced-motion aware) · Reveal (IntersectionObserver) · CopyButton (feedback) ·
EmptyState/LoadingState/ErrorState · Code (mono, copyable) · Alert (4 kinds + icon).

Icons: Lucide only, 2px stroke, token sizes 14/18/22, decorative aria-hidden.
Sort indicators use chevU/chevD (direction must differ); decorative table-sort
icons must never repeat the same glyph for both directions.

### New primitives (round 2)
Meter (label + bar + value, `role="img"` + aria-label — replaces all inline
progress-bar divs) · PageHeader `eyebrow` (section kicker: Ask/Operate/Govern/
Observe/System) · `.nx-search` (icon-inside input wrapper) · `.nx-details`
(styled disclosure) · global `kbd` style · `.nx-stepper` (pipelines flow) ·
risk-accent approval cards (`data-risk`) · role quick-pick on login (state-only,
same behavior as the select).

---

## Page patterns

Ask (composer + SSE live Timeline + answer + chart + results + evidence) ·
Dashboard (animated KPIs + accuracy sparkline from eval history + status bars) ·
Run (Timeline with tokens/cost + SQL + lineage chain) · Approvals (hash cards +
toasts) · Catalog (search + PII badges) · Semantic (certified cards + YAML) ·
Eval (history chart + per-run category drill-down + failures + smoke runner) ·
Audit (text + decision-tab filters) · Pipelines (10-step flow + generate/approve/deploy
with toasts) · Connections (sources + CSV validation) · Login (role hints) ·
About (creed, flow, principles, measured numbers) · Home (hero orb, live stats,
proof strip, flow, cards).

## Anti-patterns (binding)

No emojis as icons · no mixed icon families · cursor-pointer everywhere ·
150–300ms transitions · 4.5:1 text contrast both themes · visible focus ·
no color-only status · tables never break mobile · no perpetual/decorative motion.

## Pre-delivery checklist

tsc clean · next build clean (all routes) · screenshots desktop+mobile reviewed ·
keyboard-only pass · both themes inspected · reduced-motion verified ·
backend suite untouched and green.
