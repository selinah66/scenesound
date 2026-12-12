# SceneSound documentation

The root [README](../README.md) introduces the integrated final product and its repository structure. Use these guides for the current setup, user experience, technical behavior, and verification.

| Document | Purpose |
| --- | --- |
| [Product requirements (PRD)](PRD.md) | One-page plan (`Who / Problem / Does / Skips / Works`), functional/non-functional requirements, and AI/NLP design. |
| [Architecture](ARCHITECTURE.md) | Integrated system diagram, team component map, security flow, and Firestore/Storage data model. |
| [Architectural decisions](DECISIONS.md) | Chronological trade-offs and why SceneSound chose each core technology. |
| [AI tool rules (AGENTS.md)](../AGENTS.md) | Stack, commands, rules, and guardrails for AI coding tools (mirrored in [CLAUDE.md](../CLAUDE.md)). |
| [User flow](USER_FLOW.md) | Sign-in, email verification, projects, the three-step studio, optional editing/comparison, autosaving, login restoration, and browser checks. |
| [Release setup](RELEASE_SETUP.md) | Local installation, private configuration, and Streamlit/Render deployment. |
| [Firestore setup, changes & backups](FIRESTORE_SETUP.md) | Firestore initialization, collection schema, rules/index changes, and backup/restore verification. |
| [HttpOnly + Secure cookie guide](HTTPONLY_COOKIE_AUTH.md) | Why Streamlit Community Cloud uses `sessionStorage` and how to switch to `HttpOnly` + `Secure` cookies behind an HTTPS auth proxy. |
| [Release verification](RELEASE_VERIFICATION.md) | Offline checks, broader pytest coverage, emulator setup, and verification limits. |
| [Demo checklist](TEAM_DEMO_CHECKLIST.md) | Website/phone rehearsal, QR access, and recorded fallback preparation. |
| [Acceptance results](ACCEPTANCE_RESULTS.md) | Actual tester outcomes, deployed revision, date, and device/browser. |
| [Stable Audio integration](stable_audio.md) | Prompt submission, durable generation jobs, usage limits, and recovery. |
| [Video preview and export](video-preview.md) | Audio/video assembly, mix settings, caching, editing, and exports. |
| [Known limitations](KNOWN_LIMITATIONS.md) | Current scope and remaining technical constraints. |
| [Prototype index](PROTOTYPE_INDEX.md) | Entry points and immutable links for the shared MVP, three prototypes, and final product. |
| [Design system](design-system.md) | Visual identity, interface principles, and design review criteria. |
| [Example media and credits](../examples/README.md) | Example-file roles and available media attribution. |
| [After-presentation checklist](POST_PRESENTATION_CHECKLIST.md) | Remaining prototype links, actual test evidence, media credits, final captures, and recording links. |
| [Contributing](../CONTRIBUTING.md) | Team branches, pull requests, code review, and safe collaboration. |

## Documentation maintenance

`USER_FLOW.md` replaces `HOME_AND_PROMPT_FLOW.md`, `REVIEWER_UPDATE.md`, and `LIBRARY_AND_SAVE_CLEANUP.md`. Update remaining references before removing those superseded documents.

Earlier installation notes, handoffs, repository reviews, and ZIP-application instructions may be retained as historical records, but are not required for following the current guides. This index does not depend on those files or assume that they have been moved to a particular archive folder.

The design system's desktop reference is historical. Label final screenshots accurately, complete prototype links with real revisions, and record actual acceptance results without copying older pass counts or exposing credentials.
