# Team contribution workflow

1. Start from the intended shared branch and a clean working tree; preserve uncommitted work before switching or pulling.
2. Use a feature/fix branch and a PR. Describe the behavior changed and checks performed; coordinate edits to app.py, firebase_ui.py and shared state with teammates.
3. Keep the runtime/package and asset paths intact. Do not replace complete folders with partial changed-file folders. Retain studio_pages/__init__.py, all page modules, editing_workspace/__init__.py and the complete editor frontend.
4. Update the relevant README when a flow, entry point, file path, secret name or limitation changes.
5. Run [verification](docs/RELEASE_VERIFICATION.md) and attach real UI evidence for visual/interaction changes. Do not label mocked/offline tests as live acceptance.
6. Stage intended files explicitly and inspect git diff --cached --stat before committing. Keep real keys, private user media, backups and virtual environments out of commits/ZIPs.
7. Merge the reviewed PR into the deployed branch, then verify the hosted revision. Do not force-push shared main to work around a rejected push.

The historical workflow filename `.github/workflows/gemini.yml` currently runs SceneSound checks. Renaming/editing workflow files may require additional GitHub credential permissions; that housekeeping is optional and not needed to run the app.
