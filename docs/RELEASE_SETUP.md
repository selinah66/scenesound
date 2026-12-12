# Local setup and deployment

## Local development

Run commands from the repository root using the existing requirements. CI is configured for Python 3.11/3.12.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

Windows PowerShell: `.venv\Scripts\Activate.ps1`. Install FFmpeg and FFprobe using the machine's package manager. `brew install ffmpeg` supplies the media tools on the team's macOS setup. Verify both commands resolve before rendering media.

Copy `.streamlit/secrets.toml.example` to `.streamlit/secrets.toml` and replace placeholders privately. The development example sets `SCENESOUND_DAILY_GENERATION_LIMIT` to 0 to pause submissions. For unlimited daily generation, remove the setting or change it to `"unlimited"`. This also applies to a deployment that previously set it to 4. Existing hosted secrets should be retained, not overwritten with placeholders.

Firebase must have Email/Password Authentication, Firestore and the configured private bucket available. The web API key and service account must belong to the intended project. The Python backend verifies identity/ownership and accesses Firestore/Storage server-side; the supplied direct-client rules deny direct access. Do not change rules to public access to troubleshoot missing UI/imports. App-admin profile roles are separate from Firebase/Google Cloud console permissions.

```bash
python tools/check_project.py
python tests/check_merge_dependencies.py
python -m streamlit run app.py
```

Home displays Sign in/Create account, sends and enforces Firebase email verification before sign-in, and, after verified sign-in, shows inline project creation/opening. Private studio routes return to Home when no session/project is selected. The Stable Audio key is required for provider generation/status operations. It is not required for local text preparation or existing-audio playback. Current code does not require a Gemini key. See [HttpOnly + Secure cookie authentication](HTTPONLY_COOKIE_AUTH.md) if moving from Streamlit Community Cloud's tab `sessionStorage` bridge to an `HttpOnly` + `Secure` cookie proxy.

## Streamlit Community Cloud

Use the team's existing GitHub repository, intended deployment branch and root `app.py` entry point. The archive itself does not prove those live settings. Install Python dependencies from `requirements.txt`; `packages.txt` contains FFmpeg for the host's system-package step. Enter private configuration through the hosting settings rather than committing a real secrets file. Keep `[firebase]` settings together, with root Stability/allowance settings above that table.

After the intended PR is merged, check the deployed revision and rerun [browser acceptance](ACCEPTANCE_RESULTS.md). Restart/reboot the app when needed to pick up new configuration. A successful build or liveness result does not verify account creation, private saves or every page.

## Configuration boundaries

- Root public setup files: `requirements.txt`, `packages.txt`, `.streamlit/config.toml` and the placeholder secrets example.
- Private files: real secrets, service-account JSON, user uploads and project backups.
- `.gitignore` prevents newly untracked matching files from being added; it does not remove files already tracked.
- The existing `.devcontainer` is optional. Its current startup differs from the normal launch command and disables CORS/XSRF protections; review that template separately before using it for a shared development environment. It is not the Community Cloud deployment configuration.
- Preserve complete `studio_pages`, `editing_workspace`, `mvp` and `ui` folders when copying updates. Merge changed files into existing folders; do not replace a full package with a partial folder.
