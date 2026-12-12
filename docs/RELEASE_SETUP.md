# Local setup and deployment

## Local development

Run commands from the repository root using the existing requirements. CI is configured for Python 3.11/3.12.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

Windows PowerShell: `.venv\Scripts\Activate.ps1`. Install FFmpeg and FFprobe using the machine's package manager. `brew install ffmpeg` supplies the media tools on the team's macOS setup. Verify both commands resolve before rendering media.

Copy `.streamlit/secrets.toml.example` to `.streamlit/secrets.toml` and replace placeholders privately. The development example sets `SCENESOUND_DAILY_GENERATION_LIMIT` to 0 to pause submissions. For the four-per-user UTC daily limit, set it to 4 or omit the override. Check the effective value on the Render web service after deploying. Existing hosted secrets should be retained, not overwritten with placeholders.

Firebase must have Email/Password Authentication, Firestore and the configured private bucket available. The web API key and service account must belong to the intended project. The Python backend verifies identity/ownership and accesses Firestore/Storage server-side; the supplied direct-client rules deny direct access. Do not change rules to public access to troubleshoot missing UI/imports. App-admin profile roles are separate from Firebase/Google Cloud console permissions.

```bash
python tools/check_project.py
python tests/check_merge_dependencies.py
python -m streamlit run app.py
```

Home displays Sign in/Create account, sends and enforces Firebase email verification before sign-in, and, after verified sign-in, shows inline project creation/opening. Private studio routes return to Home when no session/project is selected. The Stable Audio key is required for provider generation/status operations. It is not required for local text preparation or existing-audio playback. Current code does not require a Gemini key. The Render deployment uses the [HttpOnly cookie gateway](HTTPONLY_COOKIE_AUTH.md).

## Render deployment and demo budget

The [Blueprint](../render.yaml) defines the web and FFmpeg worker services. The web container starts the UI, Nginx and the authentication gateway. Confirm the deployed revision for each service in Render. Use the worker origin as the GitHub Actions worker URL. Configure GitHub delivery separately for each service that sends runtime alerts.

Before enabling paid demo generations, the account owner should confirm the available provider credits and the team's approved spend. Record the check privately. The per-user allowance applies across that user's projects. A shared sign-in shares one allowance. Additional accounts draw from the same provider balance. Use the provider account's spending controls or a dedicated prepaid balance for the agreed total budget. Set the web service's daily limit to zero to pause new submissions. Previously accepted jobs can still finish and incur charges. See [hosted acceptance](ACCEPTANCE_RESULTS.md) for the staging sign-off.

## Configuration boundaries

- Root public setup files: `requirements.txt`, `packages.txt`, `.streamlit/config.toml` and the placeholder secrets example.
- Private files: real secrets, service-account JSON, user uploads and project backups.
- `.gitignore` prevents newly untracked matching files from being added; it does not remove files already tracked.
- The existing `.devcontainer` is optional. Its current startup differs from the normal launch command and disables CORS/XSRF protections; review that template separately before using it for a shared development environment. It is not the Community Cloud deployment configuration.
- Preserve complete `studio_pages`, `editing_workspace`, `mvp` and `ui` folders when copying updates. Merge changed files into existing folders; do not replace a full package with a partial folder.

### Render monitoring

The GitHub Actions workflow checks Streamlit, the auth gateway and the preview worker at minutes 07 and 37 UTC. Each unhealthy endpoint gets a second probe. Probes can wake free Render services. Scheduled runs start after the workflow reaches the default branch.

1. Enable Issues in the repository. In **Settings → Secrets and variables → Actions → Variables**, set `SCENESOUND_WORKER_URL` to the public preview worker origin. Set `SCENESOUND_APP_URL` if the web origin differs from `https://scenesound-jy4e.onrender.com`.
2. Set `SCENESOUND_ALERT_MENTIONS` to the GitHub usernames to notify, separated by spaces or commas. Without recipients the workflow still opens an issue. Each teammate who wants email should enable email for participating conversations in their GitHub notification settings.
3. The workflow uses its built-in token with `issues: write`. A failed check opens one issue naming the affected services and linking to the run. Further failures keep that issue open. The next fully healthy run closes it. A missing worker URL also opens an alert. An issue delivery error fails the workflow.

Run `python -m unittest discover -s tests -p test_render_monitoring.py -v` for a local drill. It uses disposable HTTP endpoints for the health probes and the GitHub Issues API. After deployment, use an isolated test repository with a staging worker that returns HTTP 503, dispatch **Render health checks**, and ask a mentioned teammate to confirm receipt. Restore the staging worker and run the check again to verify the issue closes.

To receive individual generation and preview failures while the site is healthy, create a dedicated GitHub issue and subscribe the team members who should receive alerts. On the **Render web service and preview worker**, set `SCENESOUND_ERROR_GITHUB_ISSUE` to `owner/repo#number` and set `SCENESOUND_USAGE_GITHUB_TOKEN` to a server-side token with Issues read/write access to that repository. The web service can share its token with the usage dashboard. Enable these settings on the worker separately.

A generation error comment contains the failure category and the Firestore attempt ID. Worker comments identify the type of preview failure. If GitHub delivery is rejected or unconfirmed, the service logs a warning. Runtime alerts are best-effort and do not automatically repost or retry generation. Leaving the error issue unset selects the existing `SCENESOUND_ALERT_WEBHOOK_URL` integration when configured. The scheduled health workflow manages its own outage issues independently.

### API usage dashboard

Sign in to SceneSound with a verified app-admin account and choose **Home → Generation dashboard**. From inside a project, select **Show generation dashboard** in the studio sidebar. If neither control appears, ask an existing SceneSound admin to check your profile role under **Account management**. The admin role also grants account-management permissions.

#### Read usage for a project

Choose an **Ending date (UTC)** and a **Reporting window** of 1, 7, or 30 days. When the window contains recorded calls, use **Project** to select a project ID or leave **All projects** selected. The daily quota summary at the top always shows the current UTC day. The filters apply to the API usage metrics, charts, and request history below it.

| Dashboard view | How to read it |
| --- | --- |
| **Usage over time** | Select **API calls** to see submissions and status checks, or **Estimated credits** to see when completed audio was first received. A one-day window uses hourly bars. Longer windows use daily bars. |
| **Provider responses** | See how many calls produced each outcome. For a timeout or rejection, find the corresponding call in **Request history**. |
| **Request history** | Use the **Attempt** ID to follow one generation across calls. Each row has its own **Usage event** ID, timestamp, outcome, requested duration, credit estimate, and GitHub delivery status. |

For example, one successful submission followed by two status checks produces **three API calls for one generation**. The dashboard records its **8-credit estimate** once, on the first receipt of finished audio. Opening saved audio or refreshing the dashboard adds zero API calls. A blank credit value means the charge is unknown. Stable Audio does not return token counts in these responses. Use the provider account to confirm the actual balance and charges, especially if a recording outage left gaps. Check the published rate before updating `SUCCESS_CREDITS`. [Stable Audio endpoint and pricing](https://docs.stability.ai/api-reference/stable-audio/text-to-audio)

#### Send usage updates to GitHub

Create a dedicated GitHub issue. On the **Render web service**, set `SCENESOUND_USAGE_GITHUB_ISSUE` to `owner/repo#number` and store `SCENESOUND_USAGE_GITHUB_TOKEN` as a secret. Use a fine-grained token restricted to that repository with Issues read/write access. Teammates can subscribe to the issue and choose email delivery in their GitHub notification settings.

Each recorded call triggers a comment delivery attempt when configured. The comment includes the operation, outcome, requested duration, estimated credits when known, token availability, and usage event ID. Match that ID to **Request history** to confirm delivery. Prompts, audio, and user, project, and provider job IDs stay private.

For `pending` or `failed` deliveries, choose **Send pending GitHub updates (up to 10)** to resend comments from the filtered results. This action uses no generation credits. For `unconfirmed` or stalled `sending` entries, search the issue for the usage event ID first because GitHub may already have accepted the comment.

Usage records live in the private Firestore collection `provider_usage_events`. The `provider_usage_completions` collection tracks which attempts already received a credit estimate. To run the local usage tests, set `FIRESTORE_EMULATOR_HOST` to a running loopback emulator and run `python -m unittest discover -s tests -p test_provider_usage.py -v`. [Recorded verification results](RELEASE_VERIFICATION.md)
