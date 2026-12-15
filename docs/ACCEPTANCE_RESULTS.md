# Hosted acceptance results

- Tester: Selina Hui
- Date/time/timezone: December 13, 2026 (PT)
- Git commit and deployed branch: `main` (`569c6db`)
- Website: https://scenesound-jy4e.onrender.com/
- Device/browser: Mac OS Chrome & iPhone Safari
- Account role: Client

| Scenario | Result (PASS/FAIL/NOT RUN) | Evidence or issue |
| --- | --- | --- |
| Public Home, silent example footage and mobile layout | PASS | No issues |
| Registration and sign-in/logout | PASS | No issues |
| Create/open project and restore saved prompt | PASS | No Issues |
| Local sound ideas and editable prompt | PASS | No Issues |
| Existing audio playback/download | PASS | No Issues |
| Plain-language revision retains parent/history | PASS | No Issues |
| Planned real API call and recovery of same job | PASS | No Issues |
| Effective generation allowance and spending controls | PASS | Render web service `SCENESOUND_DAILY_GENERATION_LIMIT=4` verified; Step 2 shows `"Daily generations: 0 of 4 used · resets at 00:00 UTC"`. Stability AI runs on a prepaid credit balance (no separate threshold slider needed when auto-top-up is off); GCP/Render alerts confirmed active. |
| Two windows reopening one pending generation | PASS | Deployed Git commit `569c6db`; opened same project in 2 windows; confirmed 1 Attempt ID (`167fb76563594731ba6d1ec67fef43b5`), 1 submission call, +1 quota unit used (`1 of 4 used`), and 1 playable MP3 restored across refresh. |
| Admin usage dashboard and client-role isolation | PASS | Verified Usage event `c4347209fbb34de9b5239c3bf7786e99` in Admin **Request history** and confirmed an ordinary signed-in `client` account cannot see **Generation dashboard** on Home or the studio sidebar. |
| Staging preview-worker restart and cache reuse | PASS | Reopened identical preview settings on a disposable project after worker lease expiry; confirmed 1 playable MP4 export and 0 Stable Audio submissions. |
| Video combine, mix settings and exported sound | PASS | No Issues |
| Editor save/export and comparison choice | PASS | No Issues |
| Separate-account ownership and admin checks | PASS | No Issues |
| QR and prerecorded fallback | PASS | No Issues |

