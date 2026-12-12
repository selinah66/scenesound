"""Interactive CLI to verify live project backup export and restore into a new project.

Usage:
    python tools/verify_backup_restore.py
    python tools/verify_backup_restore.py --email tester@example.test --project-id <id>
"""
from __future__ import annotations

import argparse
from getpass import getpass
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from cloud_storage import list_media  # noqa: E402
from firebase_backend import BackendError, get_project, list_projects, sign_in  # noqa: E402
from project_backup import export_project, inspect_backup, restore_project  # noqa: E402
from project_state import load_document  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verify SceneSound project ZIP export and restore.")
    parser.add_argument("--email", help="Verified test account email.")
    parser.add_argument("--project-id", help="Source project ID to export (prompts if omitted).")
    parser.add_argument("--title", default="Backup Restore Verification", help="Title for restored test project.")
    args = parser.parse_args(argv)

    email = (args.email or input("Test account email: ")).strip()
    password = getpass("Password: ")
    try:
        session = sign_in(email, password)
        source_id = args.project_id
        if not source_id:
            projects = list_projects(session)
            if not projects:
                print("No projects found for this account.", file=sys.stderr)
                return 1
            for index, proj in enumerate(projects):
                print(f"[{index}] {proj['id']}  —  {proj.get('title', 'Untitled')}")
            choice = int(input("Pick project index to back up: ").strip())
            source_id = projects[choice]["id"]

        archive = export_project(session, source_id)
        manifest, files = inspect_backup(archive)
        if "owner_id" in manifest or "session" in manifest:
            print("ERROR: Export manifest unexpectedly contained identity/session fields.", file=sys.stderr)
            return 1

        restored_id = restore_project(session, archive, title=args.title)
        if restored_id == source_id:
            print("ERROR: Restore did not create a distinct project ID.", file=sys.stderr)
            return 1
        restored = get_project(session, restored_id)
        state, _ = load_document(session, restored_id)
        library, _ = load_document(session, restored_id, "library")
        media = list_media(session, restored_id)
    except (BackendError, ValueError, IndexError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1

    print(
        f"SUCCESS: source={source_id} -> restored={restored_id} ({restored.get('title')}), "
        f"archive_files={len(files)}, media={len(media)}, "
        f"history={len(state.get('history', []))}, bins={len(library.get('bins', []))}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
