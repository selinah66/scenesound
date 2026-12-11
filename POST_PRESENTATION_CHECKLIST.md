# After-presentation completion checklist

This inventory is based on the supplied `scenesound-main(1).zip` and the documentation/test-path repair. It identifies literal placeholders and missing final evidence. It does not claim that the live website was tested or that a teammate has not completed work elsewhere.

The root README and CONTRIBUTING guide in this update contain no unfinished project fields. Leave deliberate sample configuration and example commands as examples.

## 1. Hosted acceptance evidence

**File:** `docs/ACCEPTANCE_RESULTS.md`  
**Suggested owner:** test/demo lead, with backend and generation owners for their checks

Fill the five metadata fields:

- [ ] Tester name or an appropriate non-sensitive identifier.
- [ ] Test date, time, and timezone.
- [ ] Exact deployed Git commit and branch.
- [ ] Device and browser.
- [ ] Account role (client/admin), without credentials or private account details.

For each of the following 11 scenarios, record the actual **PASS / FAIL / NOT RUN** outcome and evidence or issue. These are 22 result/evidence cells in addition to the five metadata fields above.

| Scenario | Evidence to add |
| --- | --- |
| Public Home and mobile layout | Current screenshot/device, page behavior, and expected media sound. The current Home example is silent footage, not the old combined soundtrack preview. |
| Registration, sign-in, and logout | Tested flow and whether account creation/login/logout behaved as expected. |
| Create/open project and prompt restoration | Project reopen/reload outcome and any saved-details error. |
| Local sound ideas and editable prompt | Query used, useful text matches, and prompt review. |
| Existing audio playback/download | Initial player position, audible playback, replay, and downloaded-file check. |
| Revision parent/history | What changed, what constraints remained, and whether earlier versions reopened. |
| Real API request and same-job recovery | Actual request/retrieval outcome and recovery evidence, separate from mocked tests. Do not make an extra paid call only to fill a table if evidence already exists. |
| Video combination and export | Footage/audio used, relevant mix settings, and playback of the downloaded MP4. |
| Editor and comparison | Completed edited version, selection/export, and reopen behavior. |
| Ownership and admin checks | Separate-account allow/deny outcomes and admin-report access, without exposing private media. |
| QR and recorded fallback | Phone/laptop access and the location of the prerecorded class fallback. |

The backup row is already marked **REMOVED FROM UI**. It does not need to become a pass or require rebuilding that feature. Update the document's top status to describe the actual scope completed, retaining NOT RUN for anything genuinely untested.

## 2. MVP and prototype checkpoints

**File:** `docs/PROTOTYPE_INDEX.md`  
**Suggested owner:** each prototype pair, coordinated by the repository owner

The table contains **13 literal FILL IN fields**:

| Checkpoint | Fields still needed |
| --- | --- |
| Shared MVP | Exact commit/tag/release URL; entry point and launch command; README/design-evidence link. |
| Prototype 1 | Exact commit/tag/release URL; entry point and launch command; README/design-evidence link. |
| Prototype 2 | Exact commit/tag/release URL; entry point and launch command; README/design-evidence link. |
| Prototype 3 | Exact commit/tag/release URL; entry point and launch command; README/design-evidence link. |
| Final product | Exact final revision URL. The run command and main README link are already present. |

- [ ] Confirm the direction descriptions match what each pair actually built/submitted.
- [ ] Use immutable commits/tags/releases where possible, rather than a moving branch alone.
- [ ] Test each documented launch command in its corresponding checkout.
- [ ] Explain which prototype provided the final foundation and how features from the other prototypes were integrated. Do not label the active `mvp/` helper package or `comparison_player/` module as a complete historical deliverable.

## 3. Media sources and permissions

**File:** `examples/README.md`  
**Suggested owner:** whoever supplied each media asset, coordinated by the documentation owner

Five FILL IN locations cover these assets:

| Asset | Information to supply |
| --- | --- |
| `examples/demo_video.mp4` | Original source/creator, source URL where available, and license or permission. |
| `examples/demo_audio_A.m4a` | Whether generated or externally sourced, model/source, relevant prompt/run details if available, and applicable permission/terms. |
| `examples/demo_audio_B.m4a` | The equivalent information for version B. |
| `static/home-demo.mp4` | Source/credit for both the audio and footage in this retained historical combined fixture. It is not the current Home default. |
| `static/feature-wave.png`, `static/feature-filmstrip.jpg`, `static/comparison-scene.jpg` | Creator/source and permission for each asset individually, even though they share one current placeholder line. |

Also resolve the original nighttime footage provenance mentioned at the end of the manifest, including the footage used in `examples/scenesound_test_preview.mp4`. The sample-song credit does not license the footage. Inspect the source/permission of retained `static/demo-preview.mp4` and `static/demo-audio.mp3` if they will be redistributed.

Keep the existing **Echoes by Scott Buckley / Chosic / CC BY 4.0** attribution for the sample song and preview containing it. Do not describe that song as a Stable Audio generation or claim all media came from one request.

## 4. Current product screenshots and design evidence

**Files:** `screenshots/`, `docs/design-system.md`, root `README.md`, `docs/KNOWN_LIMITATIONS.md`  
**Suggested owner:** UI/design owner and demo presenter

- [ ] Add actual final desktop captures for sign-in/projects, scene/prompt, generation/revision, video export, editor, and comparison as appropriate.
- [ ] Add at least a useful phone-layout capture and label its actual device/viewport.
- [ ] Keep historical MVP screenshots labeled historical; do not replace that label with a claim of current hosted acceptance.
- [ ] Update screenshot links/captions and remove the corresponding remaining-team-task note from KNOWN_LIMITATIONS only after completion.
- [ ] Reconcile design targets with actual implementation before claiming exact font use, contrast compliance, keyboard support, or mobile accessibility. These remain verification tasks rather than blank fields to guess.

## 5. Final presentation and recording links

**Files:** root `README.md` and the team's final submission package  
**Suggested owner:** presentation/documentation coordinator

- [ ] Add the final presentation PDF location/link when available.
- [ ] Add the updated two-page roadmap location/link for the final submission.
- [ ] Add the comprehensive **8–12-minute code/product walkthrough** link. This is separate from the approximately 90-second class demo/fallback.
- [ ] Add the short demo recording link if it will be shared with reviewers.
- [ ] Verify reviewer access to each linked recording/document, the website, QR, and repository.

These links are currently absent rather than represented by fake URLs. Add actual deliverables when ready. Record team contributions from the team's real division of work if requested by the submission.

## 6. Final verification receipt

**File:** `docs/RELEASE_VERIFICATION.md` and the matching GitHub Actions run  
**Suggested owner:** testing/infrastructure lead

- [ ] Run the repaired tests against the final merged revision and save the command, revision, result, and any skips.
- [ ] Run the broader pytest/AppTest suite with actual dependencies; start local emulators for integration cases if claiming those cases passed.
- [ ] Record the PR/main Actions result for the final commit. The offline subset is not the whole suite.
- [ ] Keep the authoring result (125 offline tests and 43 readiness checks for this repaired snapshot) separate from hosted and teammate/emulator evidence.
- [ ] Retain any real failing/untested condition as a limitation instead of replacing it with a historical pass count.

## 7. Course-code reference and release decisions

**Files:** `mvp/nlp.py`, documentation index, and repository root  
**Suggested owner:** NLP owner and repository coordinator

- [ ] The NLP module refers to `docs/class_code_reference.md`, which is not present in the supplied ZIP. Add a truthful mapping to the actual class notebooks/sections the team consulted, or remove/correct that stale reference. Do not invent notebook provenance.
- [ ] Agree with all contributors before adding a code LICENSE file. Keep the code license separate from media licensing.
- [ ] Review optional historical assets, diagnostic apps, and development-container settings later. These are maintenance decisions, not required new features for today's demo.

## Leave these placeholders private or intentional

`.streamlit/secrets.toml.example` deliberately contains `YOUR_STABILITY_API_KEY`, `YOUR_FIREBASE_WEB_API_KEY`, `YOUR_BUCKET_NAME_WITHOUT_GS_PREFIX`, and the service-account JSON marker. **Do not replace these with real values in Git.** Fill local/hosted private Secrets only. The example daily generation limit of 0 is intentional, not an unfinished public field.

Example branch names such as `feature/your-task`, example localhost emulator ports, and permission checks marked NOT RUN are not invitations to fabricate values or run paid requests automatically.
