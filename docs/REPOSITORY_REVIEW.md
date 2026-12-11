# Repository organization review

## Scope and result

Reviewed the uploaded `scenesound-main.zip`, not a fresh remote checkout or live Actions/deployment session. It contained 139 archive entries, approximately 42.6 MiB uncompressed. The final entry point is root app.py. The studio pages and editor folder are complete in this upload.

The current layout is workable. Keep its runtime paths stable and use READMEs to explain responsibilities. There is no need to move all Python files into a new backend/src folder to prepare the presentation; that would require a coordinated import, fixture, asset and deployment refactor.

## Included fixes

| Finding | Included change |
| --- | --- |
| Main README linked to four nonexistent setup/checklist/acceptance/verification guides. | Added those guides and a documentation index; validated local Markdown targets. |
| Main README said no registration and no complete revision UI. | Rewrote it to describe current registration and the plain-language revision flow. |
| Technical notes described session-only generation, the old sample button and no original-audio mixing/editor. | Updated stable_audio.md and video-preview.md to the actual durable job and final-preview contracts. |
| Historical docs looked like current setup instructions and one linked a missing backend handoff. | Added historical banners and repaired the missing link. Preserved the notes and their attributed historical evidence. |
| No clear separation between active modules and prototype-era names. | Added READMEs for mvp/, prototype3_comparison/ and archive/, and a fill-in historical prototype index. |
| Examples README/complete media roles and credits were missing. | Added a per-file manifest, preserved Scott Buckley attribution and marked missing provenance honestly. |
| No placeholder secrets file. | Added .streamlit/secrets.toml.example; real configuration remains private and untouched. |
| Offline suite had five failures after the UI update. | Fixed the project-tools export mock and empty-slot support in test_studio_pages.py. Existing assertions remain. |
| Readiness could miss an absent editor initializer or missing exported page function. | Added editor initializer/function and page-renderer validation to health_checks.py. |
| Editor CSS imported ../../app/static/tokens.css, which does not exist. | Changed to local tokens.css, supplied the embedded served copy and a sync tool, and made readiness detect missing/out-of-sync copies. static/tokens.css remains canonical. |

No runtime modules, media or features were deleted. No source packages, tests, media folders or workflow files were moved/renamed. Existing .idea files remain in this reviewed copy pending the team's cleanup decision; the existing ignore rule already covers new IDE files.

## Optional cleanup — review before deleting

| File/folder | Recommendation |
| --- | --- |
| .idea/ | Remove from Git tracking; each developer can retain local IDE settings. It is already ignored, but ignore rules do not untrack committed files. From a clean review branch, `git rm -r --cached .idea` stages removal from the repository while preserving local copies. |
| sample-wave.png and ui/sample-wave.png | Both are byte-identical to static/feature-wave.png. No source-code reference to the sample-wave filename was found. Candidate duplicates to delete after team confirmation; keep static/feature-wave.png, which the app loads. |
| docs/studio-desktop.png | The current design document links the WebP. Keep the PNG only if the team wants a higher-quality source; no code/Markdown dependency on the PNG was found. |
| docs/member-5-handoff.md, studio-pages.md, studio-flow-update.md | Now labeled historical. Optionally move them under docs/history/ after updating their relative links; do not treat them as current setup instructions. |
| mvp/stable_audio.py | Labeled legacy; active app uses mvp/audio.py. Candidate for later archival once all historical deliverables are pinned. |
| mvp/preview.py | Used by archive/app.py and imports PyAV. Keep with historical reproducibility unless intentionally retiring the archived entry point. |
| firebase_backend_demo.py, firebase_connection_check.py, admin_access_check.py, check_merge_dependencies.py | Useful developer utilities. A later move under tools/ or demos/ needs import/root-path updates; simply dragging the files can break execution. |
| Root test_*.py files | Keep for now: fixtures refer to repository-root files and import one another. A move into tests/ requires coordinated fixture/path updates. |
| .github/workflows/gemini.yml | Functionally a SceneSound CI workflow, not Gemini. Optional later rename to ci.yml; no workflow edit is needed to run the app, and GitHub credentials may require workflow permissions to change it. |
| Large historical example media | scenesound_test.mp3 and scenesound_test_preview.mp4 total about 34.7 MiB. The song is used by test fixtures, and the video is cited historical evidence. Do not remove them as a generic size cleanup without replacing references/evidence and retaining attribution. |

## Must retain as active runtime paths

- app.py, complete studio_pages/ and editing_workspace/ folders.
- mvp/: the final app still imports its NLP, generation, usage and cache modules.
- prototype3_comparison/player.py: imported by comparison_ui.py and comparison tests.
- ui/, static/, data/ and the demo media referenced by the app/tests.
- firebase_backend.py, firebase_ui.py, cloud_storage.py, project state/backup helpers, generation and media modules.
- requirements.txt, packages.txt and .streamlit/config.toml for the current deployment.

## Team work still needed

1. Fill immutable MVP/prototype commit/tag/release links and exact commands in PROTOTYPE_INDEX.md. The ZIP does not contain separate complete copies of all three prototypes.
2. Add actual current final-page/mobile screenshots. Existing screenshot captures are historical; do not relabel them as current.
3. Record original footage and remaining A/B/feature-asset sources/permissions in examples/README.md.
4. Run the complete pytest suite with installed dependencies and inspect the real PR checks. The review environment ran the documented offline unittest subset, not the full SDK/emulator collection.
5. Verify the deployed branch/commit and fill ACCEPTANCE_RESULTS.md with real tester results. Source review does not establish hosted auth/Storage/usage/ownership behavior.
6. Agree on any code license file with all contributors; keep sample-media license/credit information separate.

## Verification receipt for this review

- Original upload: 32 readiness checks and merge-dependency validation passed, but 66 offline tests had five routing errors.
- Reviewed copy: **66 offline tests passed**, **34 readiness checks passed**, merge-dependency validation passed, and three JavaScript files passed Node syntax checks.
- Negative readiness checks: missing editor initializer, empty editor initializer, page with no render function and changed editor token copy were each detected.
- Local Markdown file targets and the placeholder TOML were validated. Media durations/stream types were inspected using FFprobe.
- Not verified: remote GitHub Actions status, full pytest/real SDK/emulator suite, current hosted browser operation, real account creation or paid generation. No credentials or real user records were used.

## Apply the review without losing folders

The downloadable repository is complete, unlike previous changed-file patches. Open it separately first or merge it file-by-file into the existing Git checkout. Preserve your local .git directory and private Streamlit secrets; neither is included. Do not delete your working repository or replace newer teammate edits wholesale. See CHANGED_FILES.md at the repository root for the exact differences.
