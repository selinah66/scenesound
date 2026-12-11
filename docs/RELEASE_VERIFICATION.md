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

The reviewed manually dispatched live-health workflow checks Streamlit HTTP liveness only. A successful HTTP response does not verify authentication, project reads/writes, Storage permissions, sound, or generation recovery.

Before presenting or releasing:

1. Confirm the deployed branch/commit and check its GitHub Actions results.
2. Complete the browser checklist in [user flow](USER_FLOW.md), including sign-in/registration, reopening projects, same-tab reload, playback, revisions, video export, and saved versions.
3. Verify separate-account ownership and client/admin permission boundaries with permitted test accounts. Reuse existing audio for these checks.
4. Test the deployed URL and QR code on the presentation laptop and a phone. Prepare the recorded fallback described in the [demo checklist](TEAM_DEMO_CHECKLIST.md).
5. If a real provider check is authorized, make one short explicit request and retrieve/reopen that same job. Record it separately from mocked or emulator results.
6. Record date, revision, device/browser, and PASS/FAIL/NOT RUN outcomes in [acceptance results](ACCEPTANCE_RESULTS.md). Exclude passwords, keys, tokens, and private user data from evidence.

## Repair verification for the supplied December 11 snapshot

After updating test fixture roots for the `tests/` layout, the documented offline subset ran **125 tests successfully** in the authoring environment. Test assertions were preserved. The complete application source passed Python parsing, the readiness check passed **43 checks**, and the relocated merge-compatibility check passed. The documented editor/wordmark JavaScript syntax checks, browser-session event simulation, and audio-player event simulation also passed. Markdown targets were checked, and existing test assertions were unchanged.

This does not certify hosted Firebase access, real browser rendering, or the full pytest/AppTest/emulator suite. No paid generation or private credentials were used.

## Historical evidence and limits

Earlier review notes recorded different offline totals as coverage grew: 66 tests after the initial repository repair, 91 with Home/session changes, 105 with autosave/playback changes, and 116 with comparison/sidebar cleanup. These are successive historical snapshots, not independent totals to add together or claims about the current checkout.

Those reviews distinguished source/mock/event/local-media checks from hosted acceptance. They did not verify the current remote Actions status or the full SDK/AppTest/emulator suite in the authoring environment, and did not use real credentials or paid generation. Preserve separately attributed teammate test reports when available; do not relabel them as a new run.
