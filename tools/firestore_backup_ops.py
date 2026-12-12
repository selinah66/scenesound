"""Offline config checks and live CLI runbook helper for Firestore indexes & backups."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]


def validate_firebase_config(root: Path = ROOT) -> list[str]:
    """Verify firebase.json, rules files, and firestore.indexes.json exist and are valid."""
    errors: list[str] = []
    root = Path(root)

    fb_path = root / "firebase.json"
    if not fb_path.is_file():
        errors.append("Missing firebase.json.")
    else:
        try:
            fb = json.loads(fb_path.read_text(encoding="utf-8"))
            if fb.get("firestore", {}).get("rules") != "firestore.rules":
                errors.append("firebase.json must point firestore.rules to firestore.rules.")
            if fb.get("firestore", {}).get("indexes") != "firestore.indexes.json":
                errors.append("firebase.json must point firestore.indexes to firestore.indexes.json.")
            if fb.get("storage", {}).get("rules") != "storage.rules":
                errors.append("firebase.json must point storage.rules to storage.rules.")
        except (OSError, json.JSONDecodeError) as err:
            errors.append(f"Invalid firebase.json: {err}")

    idx_path = root / "firestore.indexes.json"
    if not idx_path.is_file():
        errors.append("Missing firestore.indexes.json.")
    else:
        try:
            idx = json.loads(idx_path.read_text(encoding="utf-8"))
            indexes = idx.get("indexes")
            if not isinstance(indexes, list) or not isinstance(idx.get("fieldOverrides"), list):
                errors.append("firestore.indexes.json must define 'indexes' and 'fieldOverrides' lists.")
            else:
                for entry in indexes:
                    if (
                        not isinstance(entry, dict)
                        or not entry.get("collectionGroup")
                        or not isinstance(entry.get("fields"), list)
                        or len(entry["fields"]) < 2
                    ):
                        errors.append(f"Invalid composite index entry in firestore.indexes.json: {entry!r}")
        except (OSError, json.JSONDecodeError) as err:
            errors.append(f"Invalid firestore.indexes.json: {err}")

    for rules_name in ("firestore.rules", "storage.rules"):
        rules_path = root / rules_name
        if not rules_path.is_file():
            errors.append(f"Missing {rules_name}.")
        else:
            text = rules_path.read_text(encoding="utf-8")
            if "allow read, write: if false;" not in text:
                errors.append(f"{rules_name} must deny direct client reads and writes.")

    return errors


def backup_commands(project_id: str, staging_project_id: str, backup_bucket: str) -> list[str]:
    """Return exact Firebase/gcloud commands for index deployment, daily backups, and staging restore."""
    bucket = backup_bucket.removeprefix("gs://").strip("/")
    return [
        f"firebase deploy --project {project_id} --only firestore:rules,firestore:indexes,storage",
        f"gcloud firestore backups schedules create --project={project_id} --database='(default)' --recurrence=daily --retention=7d",
        f"gcloud firestore backups schedules list --project={project_id} --database='(default)'",
        f"gcloud firestore export gs://{bucket}/firestore-backup-$(date +%F) --project={project_id}",
        f"gcloud firestore import gs://{bucket}/firestore-backup-YYYY-MM-DD --project={staging_project_id}",
    ]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate Firebase config and print backup/restore commands.")
    parser.add_argument("--check-config", action="store_true", help="Validate firebase.json, rules, and firestore.indexes.json.")
    parser.add_argument("--print-commands", action="store_true", help="Print live deploy, backup schedule, and staging restore commands.")
    parser.add_argument("--project", default="<PROD_FIREBASE_PROJECT_ID>")
    parser.add_argument("--staging-project", default="<STAGING_FIREBASE_PROJECT_ID>")
    parser.add_argument("--backup-bucket", default="<YOUR_GCS_BACKUP_BUCKET>")
    args = parser.parse_args(argv)

    if not args.check_config and not args.print_commands:
        args.check_config = True
        args.print_commands = True

    if args.check_config:
        errors = validate_firebase_config()
        if errors:
            for err in errors:
                print(f"ERROR: {err}", file=sys.stderr)
            return 1
        print("Firebase config check passed: firebase.json, firestore.indexes.json, firestore.rules, storage.rules.")

    if args.print_commands:
        print("\nRun these commands in an authenticated gcloud/firebase shell:")
        for cmd in backup_commands(args.project, args.staging_project, args.backup_bucket):
            print(f"  {cmd}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
