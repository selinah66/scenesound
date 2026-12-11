# Active application modules

The `mvp` name is historical. The integrated final app still imports this package; do not delete or rename it merely because the MVP phase is finished.

- `nlp.py`, `prompts.py`, `mood.py`, `refinement.py`, `iteration.py`: local retrieval, prompt construction, mood suggestion and revision/preference code.
- `audio.py`: active Stable Audio HTTP adapter.
- `generation_jobs.py`, `generation_usage.py`: durable jobs, reservations, quotas and admin reporting.
- `preview_cache.py`: private combined-video cache.
- `preview.py`: legacy PyAV preview helper used by the archived entry point.
- `stable_audio.py`: explicitly labeled legacy generation implementation; current app uses audio.py.

Changing the package name requires updating and testing imports, fixtures, documentation and readiness checks together. Preserve the historical submission separately using the [prototype index](../docs/PROTOTYPE_INDEX.md).
