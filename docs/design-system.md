# SceneSound studio design system

The desktop workspace keeps scene direction in the left column and the picture monitor, soundtrack and combined preview together on the right. On narrow screens those panels stack in workflow order.

## Type

| Family | Use |
| --- | --- |
| Barlow Condensed, semibold | Page title (46–80 px) and section tabs (20 px) |
| DM Sans, regular and semibold | Form labels, instructions and actions |
| IBM Plex Mono, medium | Media metadata and sample-track labels (10–12 px) |

Fonts load through Google Fonts. System sans-serif and monospace families provide fallbacks.

## Color

| Token | Hex | Role |
| --- | --- | --- |
| Canvas | #111315 | Workspace background |
| Panel | #191C20 | Control and monitoring surfaces |
| Divider | #393D43 | Boundaries and separators |
| Paper | #F3EFE8 | Primary text |
| Muted | #B0B4BC | Secondary text |
| Coral | #FF8580 | Scene direction, primary action and slider |
| Ice | #ABC8F6 | Picture tab and keyboard focus |
| Amber | #EDB558 | Soundtrack tab and waveform |

## Components

- **Section tab** — a colored title on a thin rule gives each work area a persistent identity. Every tab carries a text label.
- **Scene controls** — native Streamlit text fields, selects and slider. The filled coral button builds the editable prompt. Secondary actions use outlines.
- **Picture monitor** — a grid and concentric signal pattern indicate the empty slot. Uploading a clip replaces the artwork with a native player.
- **Track strip** — the bundled sample’s actual amplitude envelope sits on amber. Its label identifies the sample, including when generated audio is also available.
- **Preview action** — grouped with its source audio. The combined player appears below it when ready. Existing Streamlit status, recovery and download controls remain available.
- **Layout** — 18 px panel padding on desktop, 13 px on phones, 10 px panel radii and visible keyboard focus. Media players use the available width.

Shared tokens and component styles live in ui/studio.css. Streamlit widget and popup colors live in .streamlit/config.toml.
