# Contributing to SceneSound

SceneSound is a shared TAC 459 capstone. Use feature branches and pull requests, and keep the deployed branch ready for demonstration.

## Start safely

From the repository root:

```bash
git status -sb
git fetch origin
```

Commit or deliberately preserve uncommitted work before switching branches. Finish or intentionally abort an unfinished merge/rebase before switching. Do not force-push shared main to bypass a rejected push.

When the working tree is clean, start a new task:

```bash
git switch main
git pull --ff-only origin main
git switch -c feature/your-task
```

Choose a descriptive branch name. If main cannot fast-forward, inspect the divergent commits before reconciling them.

## Preserve package and document locations

- Launch the final product from root `app.py`.
- Keep `studio_pages/__init__.py` and all page modules together.
- Keep the complete `editing_workspace/` package and frontend assets together.
- Keep `mvp/` and `comparison_player/` in place; the final app actively imports them.
- Put tests in `tests/`, developer commands in `tools/`, and current guides in `docs/`.
- Root `README.md` introduces the product. `docs/README.md` indexes documentation. Root `CONTRIBUTING.md` is this guide.
- Merge matching files into existing folders. Do not replace a complete package with a partial update folder.

Tests that open app files use `Path(__file__).resolve().parents[1]` to locate the repository root. Several tests import shared fixtures from sibling test modules. Use the documented runner or pytest; do not move runtime modules into `tests/` to satisfy a fixture path.

Coordinate edits to `app.py`, `firebase_ui.py`, `project_state.py`, `generation_ui.py`, `comparison_ui.py`, and the editor frontend. Preserve ownership checks, explicit generation actions, recovery behavior, and version details when integrating features.

## Validate before a PR

Install the project requirements, then run:

```bash
python tools/check_project.py
python tests/check_merge_dependencies.py
python tools/run_offline_tests.py
```

For broader collection with development dependencies:

```bash
python -m pip install -r requirements.txt -r requirements-dev.txt
python -m pytest -q
```

Frontend changes also need the relevant Node checks in [release verification](docs/RELEASE_VERIFICATION.md). After changing `static/tokens.css`, run `python tools/sync_editor_tokens.py` to update the separately served editor copy.

Rehearse affected UI flows in the actual app. Attach readable screenshots or a short recording and check phone layout for control/navigation changes. Reuse existing media for ordinary testing. Distinguish offline mocks, local emulators, and real hosted checks; skipped tests are not passes. Do not retry a generation POST simply because a result or file save is slow.

## Commit and review

Stage intended files explicitly and inspect them:

```bash
git diff --cached --stat
git diff --cached
git status -sb
```

Commit, then push the current feature branch:

```bash
git push -u origin HEAD
```

A PR should explain the resulting behavior, relevant technical decisions, checks actually performed, and remaining limitations. Review overlapping changes with the relevant teammate. Resolve conflicts by preserving the intended combined behavior, rather than blindly accepting an entire side.

The inherited `.github/workflows/gemini.yml` runs SceneSound checks. Its name does not mean the app requires a Gemini key. Workflow edits may require additional credential permissions; an unrelated rename is unnecessary for a demo fix.

## Keep credentials and user media private

Never commit real `.streamlit/secrets.toml`, service-account JSON, passwords, tokens, API keys, user uploads, or project-backup ZIPs. Keep example configuration as placeholders only. `.gitignore` does not remove files already tracked.

Use permitted curated media and retain its attribution. Keep example outputs separate from routine uploads. New SceneSound accounts still share the deployment's configured provider key and credit balance.

## Update docs and verify deployment

Update guides when behavior, paths, secret names, or limitations change:

- [README](README.md): product, setup, technical approach, and examples.
- [User flow](docs/USER_FLOW.md): navigation, revisions, saving, and sessions.
- [Verification](docs/RELEASE_VERIFICATION.md): commands and test scope.
- [Acceptance results](docs/ACCEPTANCE_RESULTS.md): actual outcomes, device, date, and deployed revision.
- [Prototype index](docs/PROTOTYPE_INDEX.md): reviewable historical checkpoints.

Merge the reviewed PR into the intended deployment branch, check its Actions result and hosted revision, and test sign-in/project opening plus the changed feature. A build or HTTP health check alone does not verify private saving, ownership, or sound. Avoid unrelated refactors after the final rehearsal.
