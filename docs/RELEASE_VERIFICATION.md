# Release verification

Run checks from the repository root. Use [release setup](RELEASE_SETUP.md) for dependencies and configuration, [user flow](USER_FLOW.md) for expected behavior and browser checks, and [acceptance results](ACCEPTANCE_RESULTS.md) to record actual hosted outcomes.

This guide consolidates verification instructions from earlier repository reviews. Updating this document does not establish a new test run or confirm the current deployed revision.

## Source and asset readiness

```bash
python tools/check_project.py
python tests/check_merge_dependencies.py
```

These checks detect missing source/assets, selected compatibility problems, syntax errors, and media-tool availability. They do not establish Firebase permissions, successful sign-in, playable browser media, or live provider generation.

## Offline regression checks

The following documented subset covers backend authorization, version details, audio reliability, page routing, registration/project state, Home/session behavior, autosave, comparison duplicates, sidebar consistency, and revisions:

```bash
python tools/run_offline_tests.py
```

The runner adds both the repository root and `tests/` to its import paths. Keep the current filenames and locations unless paths/imports are deliberately updated. The backup-rendering tests also provide shared test helpers and check that the removed backup UI stays absent; their name is not a reason to delete them.

The subset uses simulated Firebase/HTTP/UI boundaries and local media checks where available. A passing result does not certify live Firebase access or real-browser interaction. Inspect failures and skips separately; skipped tests are not passes. If the current checkout has renamed tests, update the command to match that checkout rather than restoring obsolete application files to satisfy it.

## JavaScript checks

With Node installed, check syntax and the documented browser-session/audio-player event simulations:

```bash
node --check editing_workspace/frontend/workspace.js
node --check editing_workspace/frontend/audio.js
node --check ui/metal-wordmark.js
node tools/check_browser_session.js
node tools/check_audio_player.js
```

The event checks simulate browser messages and media events. They do not replace playback, navigation, or session-restoration testing in the deployed browser.

## Broader pytest suite

Install the runtime and development requirements, then run pytest from the repository root:

```bash
python -m pip install -r requirements.txt -r requirements-dev.txt
python -m pytest -q
```

Automated tests now live in `tests/`. Pytest also collects function-style tests and Streamlit AppTest cases that the offline runner does not select. `python -m unittest discover -s tests` ignores pytest-style function tests, so it is not a substitute for the broader pytest run.

### Local Firebase integration tests

Generation-recovery and media-flow tests use local Firebase emulators and simulated Stable Audio responses. Recovery tests require the Firestore emulator; the complete media-flow cases require Auth, Firestore, and Storage. FFmpeg and FFprobe must be available for actual media rendering.

Start the emulators for the disposable project `demo-scenesound`, then use the ports configured on your machine. The following are example local endpoints:

```bash
FIRESTORE_EMULATOR_HOST=127.0.0.1:8080 \
FIREBASE_AUTH_EMULATOR_HOST=127.0.0.1:9099 \
STORAGE_EMULATOR_HOST=http://127.0.0.1:9199 \
python -m pytest -q
```

These cases create disposable local accounts/projects and perform local writes. Never point them at production user data. Missing emulator endpoints cause the relevant cases to skip; a skipped integration test does not verify a live service. Do not submit a paid generation merely to run these regression checks.

## CI and hosted acceptance

The reviewed repository used `.github/workflows/gemini.yml` for PR/main checks on Python 3.11/3.12, with generation disabled through an allowance of zero. The inherited workflow filename does not imply a required Gemini model call. Inspect the actual workflow and Actions result for the commit being deployed; historical configuration is not evidence that the latest PR passed.

The scheduled and manually dispatched Render workflow probes Streamlit, the auth gateway and the preview worker. See [Render monitoring](RELEASE_SETUP.md#render-monitoring) for issue alerts and the delivery test. A successful HTTP response does not verify authentication, project reads/writes, Storage permissions, sound, or generation recovery.

Before presenting or releasing:

1. Confirm the deployed branch/commit and check its GitHub Actions results.
2. Complete the browser checklist in [user flow](USER_FLOW.md), including sign-in/registration, reopening projects, same-tab reload, playback, revisions, video export, and saved versions.
3. Verify separate-account ownership and client/admin permission boundaries with permitted test accounts. Reuse existing audio for these checks.
4. Test the deployed URL and QR code on the presentation laptop and a phone. Prepare the recorded fallback described in the [demo checklist](TEAM_DEMO_CHECKLIST.md).
5. If a real provider check is authorized, make one short explicit request and retrieve/reopen that same job. Record it separately from mocked or emulator results.
6. Record date, revision, device/browser, and PASS/FAIL/NOT RUN outcomes in [acceptance results](ACCEPTANCE_RESULTS.md). Exclude passwords, keys, tokens, and private user data from evidence.

## Member 5 integrated local checks · December 12, 2026

Tested the working tree of `codex/member-5-final-review` based on `main` commit `37bbbc0`. Used disposable Firebase Auth, Firestore and Storage emulators, real FFmpeg/FFprobe, and simulated Stable Audio and GitHub endpoints.

| Check | Result |
| --- | --- |
| Whole repository | Full pytest suite passed locally: 226 tests and 54 subtests. The offline runner passed 171 tests. Source, asset and media readiness passed 44 checks. |
| Repeated submission races | All 12 runs passed across two scenarios: duplicate submission for the same project and two projects competing for the same user’s last quota unit. |
| Cookie-mode refresh | Two isolated Chrome sessions signed in using the actual FastAPI cookie gateway on loopback. Both reopened the same project and played its saved ten-second audio after refresh. Firestore recorded one attempt, one submission, one lookup, one quota unit and one matching private media file. The gateway and UI ran on separate local ports. Render HTTPS still needs an end-to-end check. |
| Interrupted worker | During an accepted render we forced the web polling deadline, killed the disposable FastAPI worker, and restarted it. Retrying during the active lease was blocked. We advanced only the test lease to expiry. A retry produced a two-second MP4 with audible samples, one saved media record and zero generation quota used. A second open reused that output. |
| Health and application alerts | A simulated worker outage opened one GitHub issue and recovery closed it. With all probes healthy, a simulated provider timeout generated one error comment and did not submit a second job. A teammate's notification receipt requires a staging drill. |

To repeat the worker drill, set the three local emulator endpoints described above, install the web and worker test dependencies, and run `python -m pytest -q tests/test_media_flow.py::MediaFlowTests::test_worker_restart_recovers_preview_without_another_generation`. FFmpeg and FFprobe must both be on PATH. The drill uses an isolated child process and a fresh test project. For the worker choice and handoff to Members 4 and 6, see [architecture decisions](DECISIONS.md).

## Local generation and monitoring verification · December 12, 2026

Tested the working tree of `codex/member-5-render-monitoring` at base commit `46c0e6c`. The local project was `demo-scenesound`. GitHub and Stable Audio responses were simulated. The browser run used Chrome with separate browser contexts and local Firebase Auth, Firestore and Storage emulators.

| Check | Observed result |
| --- | --- |
| Usage dashboard and metering | The provider-usage suite passed, including usage events, credit estimates and GitHub delivery handling. The provider account balance and authorized demo budget still need team confirmation. |
| Scheduled health incident | With the web and auth probes healthy, the worker returned HTTP 503. The first failed run opened one issue, the repeated failure kept it open, and recovery closed it. |
| Generation failure while healthy | All three probes passed. A simulated submission timeout produced one GitHub error comment with the failure category and attempt ID. The job stayed uncertain, a repeat submit was blocked and one allowance unit was reserved. |
| Concurrent checks and refresh | Two Chrome contexts signed in to the same test project. Window A submitted once and reloaded while pending. Both windows checked the same job, reloaded, reopened the saved audio and played the ten-second clip. Both playback clocks advanced. |
| Saved records | Firestore showed one attempt, one submission event, one status-check event, one unit used and one saved media record. The ready job pointed to that same media ID. The browser harness observed no browser request to Stability. |

With `FIRESTORE_EMULATOR_HOST` set to a running loopback emulator, run the focused suites from the repository root:

```bash
PYTHONPATH=tests:. python -m unittest -v test_render_monitoring test_provider_usage test_generation_recovery
```

All **23 focused tests passed** with no skips. They also cover duplicate submissions, quota exhaustion, a lost database acknowledgement, expired check leases, interrupted media saves and explicit recovery after an uncertain submission.

For hosted sign-off, use the team’s test project and the deployed revision. Confirm a teammate receives a controlled staging issue notification and that health recovery closes the incident. Repeat the two-window playback check through Render’s HTTPS cookie gateway. For an approved paid generation, record the balance and spending allowance privately, inspect browser network traffic, and reconcile the attempt and usage records with the provider account.

## Repair verification for the supplied December 11 snapshot

After updating test fixture roots for the `tests/` layout, the documented offline subset ran **125 tests successfully** in the authoring environment. Test assertions were preserved. The complete application source passed Python parsing, the readiness check passed **43 checks**, and the relocated merge-compatibility check passed. The documented editor/wordmark JavaScript syntax checks, browser-session event simulation, and audio-player event simulation also passed. Markdown targets were checked, and existing test assertions were unchanged.

This does not certify hosted Firebase access, real browser rendering, or the full pytest/AppTest/emulator suite. No paid generation or private credentials were used.

## Historical evidence and limits

Earlier review notes recorded different offline totals as coverage grew: 66 tests after the initial repository repair, 91 with Home/session changes, 105 with autosave/playback changes, and 116 with comparison/sidebar cleanup. These are successive historical snapshots, not independent totals to add together or claims about the current checkout.

Those reviews distinguished source/mock/event/local-media checks from hosted acceptance. They did not verify the current remote Actions status or the full SDK/AppTest/emulator suite in the authoring environment, and did not use real credentials or paid generation. Preserve separately attributed teammate test reports when available; do not relabel them as a new run.
