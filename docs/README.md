# SceneSound documentation

The root [README](../README.md) introduces the integrated final product and its repository structure. Use these guides for the current setup, user experience, technical behavior, and verification.

| Document | Purpose |
| --- | --- |
| [Product requirements (PRD)](PRD.md) | One-page plan (`Who / Problem / Does / Skips / Works`), functional/non-functional requirements, and AI/NLP design. |
| [Architecture](ARCHITECTURE.md) | Integrated system diagram, team component map, security flow, and Firestore/Storage data model. |
| [Architectural decisions](DECISIONS.md) | Chronological trade-offs and why SceneSound chose each core technology. |
| [Final product roadmap](ROADMAP.md) | Two-page final roadmap covering product motivation, target users, solution design, success metrics, go-to-market/risks, and technical NLP/FFmpeg design. |
| [AI tool rules (AGENTS.md)](../AGENTS.md) | Stack, commands, product behavior, UI style, and API guidance for AI coding tools. |
| [User flow](USER_FLOW.md) | Sign-in, email verification, projects, the three-step studio, optional editing/comparison, autosaving, login restoration, and browser checks. |
| [Release setup](RELEASE_SETUP.md) | Local installation, private configuration, and Streamlit/Render deployment. |
| [Firestore setup, changes & backups](FIRESTORE_SETUP.md) | Firestore initialization, collection schema, rules/index changes, and backup/restore verification. |
| [HttpOnly + Secure cookie guide](HTTPONLY_COOKIE_AUTH.md) | Why Streamlit Community Cloud uses `sessionStorage` and how to switch to `HttpOnly` + `Secure` cookies behind an HTTPS auth proxy. |
| [Release verification](RELEASE_VERIFICATION.md) | Offline checks, broader pytest coverage, emulator setup, and verification limits. |
| [Acceptance results](ACCEPTANCE_RESULTS.md) | Actual tester outcomes, deployed revision, date, and device/browser. |
| [Prototype index](PROTOTYPE_INDEX.md) | Entry points and immutable links for the shared MVP, three prototypes, and final product. |
| [Design system](design-system.md) | Visual identity, interface principles, and design review criteria. |
| [Example media and credits](../examples/README.md) | Example-file roles and available media attribution. |
| [Contributing](../CONTRIBUTING.md) | Team contribution and pull requests, code review, and safe collaboration. |
