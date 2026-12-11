# Verification scope

## Uploaded repository review

The supplied archive contained all eight studio page modules and the full five-file editor. Its original readiness check passed 32 checks, and merge-dependency validation passed. However, the following exact offline command ran 66 tests with five routing errors because the test substitute for project_tools_ui lacked show_restore_tools:

```bash
python -m unittest -q test_firebase_backend.py test_audio_metadata.py test_audio_reliability.py test_studio_pages.py test_release_backend.py
```

The reviewed copy updates that substitute and its empty-slot UI support while preserving the assertions. It also adds the editor initializer/function and page-renderer checks to the readiness validator. See the final review receipt in REPOSITORY_REVIEW.md for the executed results.

## Repeatable local checks

```bash
python tools/check_project.py
python check_merge_dependencies.py
python -m unittest -q test_firebase_backend.py test_audio_metadata.py test_audio_reliability.py test_studio_pages.py test_release_backend.py
```

The offline tests use simulated Firebase/HTTP/UI boundaries, plus actual local FFmpeg media checks where available. They do not certify browser interaction or a live Firebase deployment. Some Node/media cases can skip if their tools are absent; inspect output rather than counting skipped checks as passes.

With Node installed, check existing scripts:

```bash
node --check editing_workspace/frontend/workspace.js
node --check editing_workspace/frontend/audio.js
node --check ui/metal-wordmark.js
```

## Broader pytest suite

Install both requirement files and use pytest from the repository root:

```bash
python -m pip install -r requirements.txt -r requirements-dev.txt
python -m pytest -q
```

The root test files and tests/ currently use different dependency boundaries. `python -m unittest discover -s tests` omits the root release tests and pytest-style function tests; do not present it as the complete suite.

`tests/test_member5_media_flow.py` needs all three local Firebase emulators to execute its integration cases. Its skip condition is not a live-service pass. See the historical [infrastructure handoff](member-5-handoff.md) for loopback configuration; do not point integration tests at production user data.

## CI and hosted acceptance

`.github/workflows/gemini.yml` defines PR/main checks on Python 3.11/3.12 and sets the allowance to zero. The filename is inherited; no Gemini model call is required. The reviewer did not inspect the current remote Actions run status or execute the broader pytest suite because pytest/the real service SDK stack were unavailable in the review environment.

The manually dispatched live-health workflow only checks Streamlit HTTP liveness using the configured repository variable. It does not verify auth, project reads/writes, Storage access, playback or paid generation. Record those in [acceptance results](ACCEPTANCE_RESULTS.md).

## Combined reviewer update

See [REVIEWER_UPDATE.md](REVIEWER_UPDATE.md) for the 105-test offline result, JavaScript event checks and 43-check readiness result. The broader pytest/AppTest suite was not run in this authoring environment. Complete its browser acceptance steps on the deployed app.
