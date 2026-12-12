# Known limitations

- Video content is not automatically analyzed. The written description controls generated sound.
- The 12-entry retrieval collection is illustrative text, not recorded sound data or a trained semantic search system. TF-IDF can miss synonyms and mishandle exclusions; review selected ideas.
- Mood suggestions and revision interpretation are local heuristics/rules, not a separate frontier language model. Stable Audio supplies pretrained generative audio.
- The main generation form permits 5–20 seconds; prepared playback/editor/main previews use up to 30 seconds. A result is a creative starting point, not automatically synchronized final film sound.
- Shorter audio can leave silence in longer previews. Original audio is replaced unless kept in mix settings. Preview controls and editor exports have distinct settings.
- The unfinished multitrack arrangement is browser/session state. Use Create version to render and automatically save a completed mix, or download it before logout, project switching or reload. Saved project metadata does not imply every local media byte is saved.
- Project library and version history lists are bounded. Backend ZIP backup/import helpers remain available to developers, but the active user interface has no Advanced backup panel.
- Saved-file lists are not fully paginated. Some model/provider failures leave an uncertain job and require a deliberate recovery choice; forgetting is not provider cancellation.
- Media conversion/rendering uses server CPU/memory and can be slow. Preview cache helps repeated matching renders; service interruption can still affect retrieval/persistence.
- The repository defines role/ownership checks and email-verification enforcement, but the deployed Firebase IAM, bucket access and actual cross-user behavior require acceptance testing.
- Plain Streamlit Community Cloud cannot emit `Set-Cookie: ...; HttpOnly; Secure` headers natively, so same-tab reload uses `window.sessionStorage` there; enforcing `HttpOnly` + `Secure` cookies requires hosting behind a same-origin HTTPS auth proxy as described in [HttpOnly + Secure cookie authentication](HTTPONLY_COOKIE_AUTH.md).
- Screenshots currently included at the root screenshots folder show the earlier MVP. Final desktop/mobile screenshots, prototype links and some asset provenance remain team tasks.
