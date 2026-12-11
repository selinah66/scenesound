# SceneSound — Visual Design and Interface Specification

**Scope:** shared MVP branding and interface design, with reusable guidance for the three prototypes.

## Purpose and implementation status

SceneSound uses a light interface with a metallic wordmark, dark rounded buttons, blue selection accents, and softly tinted panels. The visual hierarchy keeps the scene brief and creative controls prominent while making generation status and downloads easy to find.

This document records the original design direction and its application to the MVP. Specifications below are design targets, not a claim that every component, font, animation, breakpoint, or accessibility criterion has been implemented or independently verified.

| Status | What it covers |
| --- | --- |
| Visible in supplied captures | Metallic SceneSound branding, white background, tinted panels, rounded controls, scene inputs, generation status, media players, and download actions. |
| Original design targets | Typography roles, palette, spacing, responsive layouts, interactive states, and accessibility behavior. |
| Requires code or browser verification | Exact token use, font loading, shader implementation, keyboard behavior, mobile breakpoints, contrast across all states, and reduced-motion support. |

## Reference interface capture

![SceneSound desktop design reference showing the metallic wordmark, scene-direction inputs, and beginning of the picture-monitor panel](studio-desktop.webp)

**Figure 1. Desktop design reference.** The supplied capture shows the visual identity and an earlier arrangement of scene and video controls. Current MVP screenshots in the main README document the generation and preview workflow. Labels and layout may differ between versions; this reference is not a claim that the current app matches every detail.

## User experience principles

1. **Keep the creative task clear.** Ask users to describe the sound they want and review the prompt before generation.
2. **Show progress and preserve work.** Distinguish pending requests, completed audio, and errors. Keep the last completed result available while a new request is pending.
3. **Make generation deliberate.** Use a clearly labeled generation action and explain that previews and downloads reuse existing audio.
4. **Keep status understandable.** Combine text with icons and color; do not rely on color alone.
5. **Support simple exploration.** Provide sample playback so users can try the interface without generation credits.

## Color and branding

The original palette is **Pearl Blue**, with a white page and deep ink text. Where `tokens.css` is part of the implementation, use its shared values to keep components consistent.

| Role | Original value | Intended use |
| --- | --- | --- |
| Background | `#ffffff` | Main page. |
| Surface | `#f5f7fc` | Cards, groups, and supporting panels. |
| Ink | `#0f1222` | Primary text and primary button fill. |
| Muted text | `#5b6075` | Secondary explanations and captions. |
| Decorative line | `#e4e7f1` | Dividers and nonessential borders. |
| Strong line | `#838aa1` | Visible form-control boundaries. |
| Accent | `#4563f2` | Focus, selection, progress, and links. |
| Accent text | `#2f49c9` | Small accent text on light surfaces. |
| Success | `#117a3d` on `#e8f6ee` | Completion and confirmation. |
| Error | `#b3261e` on `#fdecea` | Failed actions and validation. |
| Warning | `#8a5300` on `#fff4e0` | Cost or recovery explanations. |

The decorative metal gradient uses blue `#4563f2`, pink `#ef73b4`, pale cyan `#8fdfff`, and white. Reserve it primarily for branding and small accents. Use solid, readable surfaces behind instructions and controls.

These values are specifications. Contrast must be measured against the actual rendered backgrounds, opacity, font size, and control states before claiming accessibility compliance.

## Typography

| Role | Original typeface target | Guidance |
| --- | --- | --- |
| Display and wordmark | Michroma, regular | Use sparingly for branding and short display headings. Do not synthesize a bold weight. |
| Interface and body | Manrope | Use readable weights for instructions, labels, navigation, and buttons. |
| Technical labels | IBM Plex Mono | Use sparingly for small labels, durations, and technical metadata. |

Body text should remain approximately 16–17 px, with comfortable line spacing. Input text should be at least 16 px on mobile. Prefer short headings and visible labels rather than shrinking text to force a fit. Supply readable fallback fonts if custom fonts fail to load.

The Streamlit implementation may use framework typography where custom styling cannot reliably apply. Describe such differences as implementation choices rather than assuming the target typefaces are active everywhere.

## Layout and responsive behavior

| Area | Design target |
| --- | --- |
| Content width | Center the main content; original container target is approximately 1120 px. |
| Page padding | Approximately 24 px on desktop and 16 px on small screens. |
| Panels | Group related actions in light surfaces with clear headings and rounded corners. |
| Desktop controls | Place related settings side by side when labels remain readable. |
| Mobile controls | Stack fields and media vertically; retain clear reading and action order. |
| Spacing | Use a consistent scale based on 4 px, with more space between stages than within a field group. |
| Media | Keep players within the content width and preserve the footage’s aspect ratio. |

Original responsive reference points are approximately 480, 760, 1024, and 1280 px. These guide layout review; they are not evidence that every width has been tested. Keep the website usable at narrow phone widths without horizontal scrolling.

## Components and states

| Component | Design guidance |
| --- | --- |
| Primary button | Dark ink fill, white label, rounded shape; emphasize the main action within a group. |
| Secondary button | Light or transparent fill, visible boundary, clear text. |
| Inputs | Persistent labels, readable content, visible boundaries, and helpful guidance. |
| Panels | Clear heading and consistent padding; avoid decorative complexity around the task. |
| Status messages | Explain what happened and the next action; pair color with text and, where useful, an icon. |
| Audio/video players | Keep playback and download actions near the relevant result. |
| Navigation | Use short labels for actual sections; keep important actions reachable on smaller screens. |

Controls should communicate normal, hover, focus, active, disabled, loading, and error states where applicable. Touch targets should aim for at least 44 × 44 px. Disabled actions should have a nearby explanation when their reason is not obvious.

Some controls are native Streamlit widgets. Preserve their semantics and keyboard behavior when applying custom CSS. The original framework-independent component specification is a reference, not a requirement to replace working widgets with custom HTML.

## Workflow hierarchy

The original shared MVP workflow was:

1. Describe the scene and choose audio settings.
2. Retrieve and select relevant descriptions.
3. Build and review the editable prompt.
4. Generate audio and check the saved request’s status.
5. Play, preview with footage, and download.

The comparison prototype adds two alternatives and a selection step. These additional controls belong to that prototype; they are not baseline MVP features.

## Metallic wordmark and motion

The current app loads the wordmark implementation from `ui/metal-wordmark.js` and shared design tokens from `static/tokens.css` through `ui/components.py`. The previously mentioned `SceneSound-editor.html` is not included and is not a required runtime file. The editor has its own frontend styles. See the main README for the current three-step flow and optional tools.

Original wordmark settings were **color mix 0.9**, **flow 0.35**, **fluidity 1**, and **melt 1**. They document the visual exploration and do not establish that the Streamlit version contains the original WebGL shader or pointer interaction. A static asset or simpler rendering can carry the same brand identity.

If an animated wordmark is implemented, provide readable fallback text, an accessible name, reduced-motion behavior, and sensible rendering limits. Decorative animation should not delay or obstruct the scene workflow. Do not claim these behaviors without checking the implementation.

## Accessibility and usability review

The following are review criteria, not completed certifications:

- Readable text with measured contrast on actual backgrounds.
- Visible keyboard focus and a logical tab order.
- Programmatic labels for form fields and meaningful button names.
- Status/error information conveyed with text, not color alone.
- Controls usable on touch screens and at narrow widths.
- No keyboard traps in custom components or embedded media.
- Meaningful image alternatives and accessible branding.
- Reduced-motion support for any custom animation.
- Media controls and download options that remain understandable without autoplay.

No Lighthouse score or accessibility conformance level is claimed by this document. The supplied screenshots show desktop appearance; mobile and keyboard behavior require live testing.

## Scope and known design limitations

- The current visual direction is light mode; dark mode is outside this specification.
- Exact consistency across Streamlit widgets and embedded components depends on the implementation and framework version.
- The supplied desktop reference predates some workflow changes.
- The original color and font targets should be reconciled with actual code before being described as universally applied.
- Source footage and sample recordings are demonstration content rather than evidence of automatic video understanding.

The main MVP README contains the current user flow, architecture, setup, screenshots, example outputs, and media credits. This file supplements it with design rationale and review criteria.

## Embedded-editor asset path

The editor frontend is served separately from the main app. `static/tokens.css` is canonical; `editing_workspace/frontend/tokens.css` is its served copy, imported locally by workspace.css. After changing tokens, run `python tools/sync_editor_tokens.py`. The readiness check detects missing or out-of-sync copies. This replaces the broken older import pointing to a nonexistent app/static directory.
