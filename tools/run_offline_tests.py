"""Run the documented offline regression subset; no live generation requests.

Usage: python tools/run_offline_tests.py
Install requirements.txt first. SDK/AppTest/emulator/pytest-style tests are separate.
"""
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
# Shared fixtures are sibling test modules; app modules must resolve at the root.
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
MODULES = (
    "test_firebase_backend", "test_audio_metadata", "test_audio_reliability",
    "test_studio_pages", "test_release_backend", "test_backup_rendering",
    "test_home_flow", "test_media_autosave", "test_comparison_duplicates",
    "test_library_sidebar", "test_revision_workflow", "test_download_ui", "test_editor_categories",
)


def main():
    suite = unittest.defaultTestLoader.loadTestsFromNames(MODULES)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    raise SystemExit(main())
