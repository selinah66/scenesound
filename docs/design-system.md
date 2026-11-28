# SceneSound Design System v1.0

Hand-off for Codex. Build the SceneSound UI from this document, `tokens.css`, and the existing prototype `SceneSound-editor.html` (the source of truth for the metal wordmark).

**Direction:** clean, calm, future-metallic. White page, deep ink text, restrained colour. The liquid-metal wordmark is the one expressive moment on a page; everything else stays quiet so it can shine.

**Locked decisions**

| Decision | Value |
|---|---|
| Title font | Michroma (400 only) |
| Text font | Manrope |
| Mono font | IBM Plex Mono |
| Palette | Pearl Blue |
| Metal wordmark | Colour mix 0.9 · Flow 0.35 · Fluidity 1 · Melt 1 |
| Page background | White `#ffffff` (light theme only in v1) |

---

## 1. Rules for the implementer

1. All values come from `tokens.css`. No hard-coded colours, sizes, radii or durations in components.
2. Do not rewrite the metal effect. Port the shader and pointer logic from `SceneSound-editor.html` into a reusable `MetalWordmark` component (section 7).
3. The metal gradient is decoration. Never put text on it, never use it as a button fill or page background.
4. Michroma is for the wordmark, H1 and H2 only. Never for body text, buttons, labels or anything under 20px.
5. Semantic HTML first (`button`, `a`, `nav`, `main`, `label`). No clickable `div`s.
6. Every interactive element needs visible hover, focus, active and disabled states.

---

## 2. Colour

### Core palette (Pearl Blue)

| Token | Hex | Use | Contrast |
|---|---|---|---|
| `--color-bg` | `#ffffff` | Page background | n/a |
| `--color-surface` | `#f5f7fc` | Cards, panels, tags, inputs on white | n/a |
| `--color-ink` | `#0f1222` | Headings, body text, primary button | 18.6:1 on bg |
| `--color-muted` | `#5b6075` | Secondary text, placeholders, captions | 6.2:1 on bg, 5.8:1 on surface |
| `--color-line` | `#e4e7f1` | Decorative dividers and card borders only | 1.2:1, never the only cue |
| `--color-line-strong` | `#838aa1` | Form control borders | 3.4:1 on bg, 3.2:1 on surface |
| `--color-accent` | `#4563f2` | Links, focus ring, progress, selection | 4.9:1 on bg, 4.5:1 on surface |
| `--color-accent-ink` | `#2f49c9` | Small accent text on tinted backgrounds | 7.2:1 on bg |

### Status

| Role | Text/icon | Background | Contrast |
|---|---|---|---|
| Success | `#117a3d` | `#e8f6ee` | 5.4:1 on white, 4.9:1 on tint |
| Error | `#b3261e` | `#fdecea` | 6.5:1 on white, 5.7:1 on tint |
| Warning | `#8a5300` | `#fff4e0` | 6.3:1 on white, 5.8:1 on tint |

Status is never colour alone: always pair with an icon and a text message.

### Metal gradient

`#4563f2` 0% → `#ef73b4` 25% → `#8fdfff` 58% → `#ffffff` 100%

- **Allowed:** the wordmark, the 3px hairline on top of cards, icon chips, album or cover art, the logo dot, thin divider bars.
- **Not allowed:** behind text, button fills, page or section backgrounds, borders thicker than 3px.
- Max two gradient areas visible per screen besides the wordmark.

---

## 3. Typography

### Families and roles

| Role | Family | Weights | Used for |
|---|---|---|---|
| Display | Michroma | 400 | Wordmark, H1, H2, CTA band title |
| Text | Manrope | 400, 500, 600, 700, 800 | Everything else: H3 and below, body, buttons, nav, inputs |
| Mono | IBM Plex Mono | 400, 500 | Kicker labels, tags, timestamps, BPM, captions with numbers |

### Scale

| Style | Font | Size | Weight | Line height | Tracking |
|---|---|---|---|---|---|
| H1 | Michroma | `clamp(32px, 5vw, 56px)` | 400 | 1.15 | +0.005em |
| H2 | Michroma | `clamp(22px, 3vw, 34px)` | 400 | 1.25 | +0.005em |
| H3 | Manrope | `clamp(19px, 2vw, 22px)` | 700 | 1.25 | -0.015em |
| H4 | Manrope | 17px | 700 | 1.3 | -0.01em |
| Lead | Manrope | `clamp(18px, 1.6vw, 20px)` | 500 | 1.5 | 0 |
| Body | Manrope | 17px (16px under 480px) | 400 | 1.6 | 0 |
| Small | Manrope | 15px | 400 | 1.5 | 0 |
| Caption | Manrope | 13px | 500 | 1.4 | 0 |
| Label | IBM Plex Mono | 12px | 500 | 1.3 | +0.08em, uppercase |

### Rules

- Michroma is very wide: keep H1/H2 to roughly 6 words per line. If a title wraps to three lines, shorten the copy before reducing the size.
- Headings in Michroma are sentence case. Mono labels are uppercase.
- Body text colour is `--color-ink`; secondary text `--color-muted`. Never lighter than muted.
- No italics in Michroma. No bold in Michroma (single weight; do not fake it).

---

## 4. Layout

### Line width (measure)

| Context | Width |
|---|---|
| Body paragraphs | `max-width: 65ch` (acceptable range 60 to 72ch) |
| Lead / intro paragraph | `max-width: 620px` |
| Long-form reading column | `max-width: 680px` |
| Hero tagline block | `max-width: 640px`, centred |
| Form | `max-width: 420px` per field group |

### Containers and grid

| Token | Value | Use |
|---|---|---|
| `--container` | 1120px | Default sections |
| `--container-wide` | 1280px | Hero, full-bleed bands |
| `--page-pad` | 24px (16px under 760px) | Horizontal page padding |
| Columns | 12 desktop, 8 tablet, 4 mobile | |
| `--grid-gap` | 24px | Between columns and cards |

### Breakpoints

| Name | Min width | Behaviour |
|---|---|---|
| base | 0 | 1 column, 16px padding |
| sm | 480px | Body text 17px |
| md | 760px | Nav links appear, 24px padding, 2 to 3 columns |
| lg | 1024px | Section spacing 88px, split layouts |
| xl | 1280px | Wide container |

### Spacing

4px base scale: 4, 8, 12, 16, 24, 32, 48, 64, 88, 120.

| Use | Value |
|---|---|
| Between sections | 88px (64px under 1024, 48px under 760) |
| Section kicker to title | 14px |
| Title to lead | 16px |
| Lead to content | 44px |
| Card padding | 28px (20px on mobile) |
| Between related items | 8 to 16px |

---

## 5. Components

### Button

| Property | Value |
|---|---|
| Height | 44px default · 36px small (nav only; use 44px on touch devices) · 52px large |
| Padding | 0 22px (0 16px small, 0 28px large) |
| Radius | `--radius-full` |
| Font | Manrope 600, 15px (14px small) |
| Min width | 96px |

| Variant | Background | Text | Border |
|---|---|---|---|
| Primary | `--color-ink` | `--color-bg` | none |
| Secondary | transparent | `--color-ink` | 1px `--color-line` |
| Text link button | none | `--color-accent` | none, underline on hover |

States:
- **Hover:** primary lifts `translateY(-1px)` and gets `--shadow-md`; secondary border becomes `--color-ink`.
- **Active:** `translateY(0)` and `scale(.98)`.
- **Focus-visible:** `--focus-ring`.
- **Disabled:** opacity .4, `cursor: default`, no hover effects.
- **Loading:** replace label with a 16px spinner, keep width, set `aria-busy`.
- Max one primary button per section.

### Input

| Property | Value |
|---|---|
| Height | 44px |
| Radius | `--radius-full` for single-line; `--radius-md` for textarea and select |
| Border | 1px `--color-line-strong` |
| Padding | 0 16px |
| Font | Manrope 400, 16px minimum (prevents mobile zoom) |
| Placeholder | `--color-muted` |

- Label sits above the field: Manrope 600, 14px, 8px gap.
- Helper text below: 13px `--color-muted`.
- Focus: border `--color-accent` plus `--focus-ring`.
- Error: border `--color-error`, message in `--color-error` with an icon, linked by `aria-describedby`.
- Never use placeholder as the label.

### Tag / chip

Pill, `--color-surface` fill, 1px `--color-line` border, padding 6px 12px, IBM Plex Mono 12px, `--color-ink` text. Selected: ink border, 2px.

### Card

| Property | Value |
|---|---|
| Fill | `--color-surface` |
| Border | 1px `--color-line` |
| Radius | `--radius-lg` (20px) |
| Padding | 28px |
| Signature | 3px `--gradient-metal` hairline across the top edge |
| Hover (if clickable) | `translateY(-2px)` + `--shadow-card`, `--duration-2` |

Content order: icon chip (46px, gradient fill, 14px radius) → H3 → body text in muted.

### Navigation

- Height 64px, sticky, `z-index: --z-nav`.
- Background `rgba(255,255,255,.82)` with `backdrop-filter: saturate(1.6) blur(14px)`; bottom border `--color-line`.
- Left: logo (12px gradient dot + "SceneSound" in Michroma 14px).
- Centre: links, Manrope 500 15px, `--color-muted`, hover `--color-ink` on a `--color-surface` pill.
- Right: one small primary button.
- Under 760px: links collapse into a menu button (44px target) opening a full-width sheet.
- Current page link: `--color-ink` with `aria-current="page"`.

### Section header

Kicker (mono label, muted) → H2 (Michroma) → lead (Manrope, muted, 620px max). Left-aligned by default; hero is centred.

### Player card

Max 380px, `--color-surface`, 1px line, radius 28px, padding 18px, `--shadow-float`. Cover art square with gradient fill and a soft white radial highlight at 28% 22%. Title Manrope 700 20px, artist 15px muted, progress track 4px `--color-line` with `--color-accent` fill, mono timestamps, controls row: previous, play (54px ink circle), next.

### CTA band

Max width `container - 48px`, `--color-surface`, radius 28px, padding 56px 40px, centred, 4px gradient hairline on top. Michroma H2 (20 to 30px), muted paragraph, one primary button.

### Footer

Container width, mono 12px uppercase labels in `--color-muted`, links turn ink on hover. Padding 56px top, 40px bottom.

---

## 6. Page structure

### Hero (first screen)

1. Metal wordmark, centred, canvas width up to 80% of container.
2. Tagline block overlaps the bottom 20% of the canvas (negative top margin of `0.2 × canvas height`).
3. Pill badge (mono) → H-level tagline in Manrope 600 `clamp(24px, 3.2vw, 36px)` → muted paragraph → two buttons (primary + secondary).
4. Hero top padding 48px, bottom 40px.

### Sections

Order: Hero → Features (3-column cards) → In use (split: text + player card) → CTA band → Footer.
- Features grid: 3 columns above 900px, 1 column below, gap 20 to 24px.
- Split layout: `1.1fr / .9fr`, gap 56px, collapses to 1 column below 900px.

---

## 7. Metal wordmark spec

Reference implementation: `SceneSound-editor.html` (fragment shader `#fs`, pointer logic in `frame()`). Port as a component, keep the maths unchanged.

### Component API

```
MetalWordmark {
  text:       "SceneSound"
  fontFamily: "Michroma"
  fontWeight: 400
  tracking:   0.005          // em
  stops:      [[0,"#4563f2"],[0.25,"#ef73b4"],[0.58,"#8fdfff"],[1,"#ffffff"]]
  colorMix:   0.9            // 0 silver chrome → 1 full gradient
  flow:       0.35           // 0 gradient follows shading → 1 spreads across the word
  fluidity:   1              // distortion strength multiplier
  melt:       1              // swelling and merging multiplier
  theme:      "light"        // "dark" sets rim 0.85 and shadow 0
}
```

### Behaviour

| Parameter | Value |
|---|---|
| Renderer | WebGL 1, transparent canvas, premultiplied alpha, no antialias |
| Canvas size | width = container, height = 2.6 × font size; font size = min(80% of width ÷ text width, 190px) |
| Pixel ratio | cap at 1.5 |
| Pointer spring | stiffness 58, damping 9 (slightly underdamped) |
| Trail | 20 points, one every 0.05s, life 1.2s, velocity scale 0.04, clamped to 0.16 × font size |
| Idle behaviour | After 2.6s without pointer movement, a ghost pointer drifts through the word (x: `0.5 + 0.4 sin(0.55t)`, y: `0.5 + 0.34 sin(0.83t + 1.2) + 0.08 sin(1.9t)`) |
| Click / tap | Ripple, front speed 3.2 × font size per second, amplitude 0.09 × font size, decays over about 3s |
| Shadow | Soft drop shadow at 24% opacity on light pages, 0 on dark |
| Gradient | 256×1 lookup texture built from the stops |

### Fallbacks and accessibility

- No WebGL or shader failure: render the text as a CSS gradient (`background-clip: text`) in Michroma using `--gradient-metal`.
- `prefers-reduced-motion`: ghost pointer pinned to centre, fluidity halved. Keep the pointer response (it is user-initiated).
- Canvas has `role="img"` and an `aria-label`; the page still contains a real `<h1>` (visually hidden) with the text.
- Pause rendering when the canvas is off-screen or the tab is hidden.
- Wait for the Michroma font to load before building the mask texture; rebuild on resize (debounced 160ms).
- Use the wordmark once per page, in the hero only.

---

## 8. Motion

| Use | Duration | Easing |
|---|---|---|
| Hover, press | 150ms | `--ease` |
| Colour, panel, card lift | 250ms | `--ease` |
| Page-level transitions | 400ms | `--ease` |

- Animate only `transform`, `opacity`, `box-shadow`, `background-color`, `border-color`.
- With `prefers-reduced-motion: reduce`, durations collapse to ~0 and lifts are removed.

---

## 9. Accessibility checklist

- [ ] Text contrast at least 4.5:1 (body) and 3:1 (large text 24px+, UI borders).
- [ ] All interactive targets at least 44×44px on touch devices.
- [ ] Visible focus ring on every interactive element; never remove outlines without replacement.
- [ ] Keyboard: logical tab order, no traps, Escape closes menus and modals.
- [ ] Form fields have programmatic labels; errors are announced and not colour alone.
- [ ] Icon-only buttons have `aria-label`; decorative SVG is `aria-hidden`.
- [ ] The page has one `h1`, headings in order, landmarks `header`, `nav`, `main`, `footer`.
- [ ] Layout works from 320px wide with no horizontal scroll.
- [ ] Reduced-motion preference respected.

---

## 10. Acceptance criteria for the build

1. `tokens.css` is imported once and every style references tokens.
2. Hero shows the metal wordmark with the locked settings and the tagline overlapping its lower edge.
3. Manrope and IBM Plex Mono render in body, buttons, nav and labels; Michroma appears only in the wordmark, H1, H2 and the logo.
4. Buttons, inputs, cards, tags, nav, player card, CTA band and footer match section 5, with all states.
5. Layout holds at 320, 480, 760, 1024 and 1280px widths.
6. Metal wordmark falls back to a CSS gradient when WebGL is unavailable.
7. Lighthouse accessibility score of 95 or higher.

## 11. Not defined yet (decide before building)

- Dark theme (a Midnight palette exists in the prototype editor but is not part of v1).
- Iconography set, illustration and photo style.
- Modal, toast, dropdown, tabs and table components.
- Real copy and page list.
