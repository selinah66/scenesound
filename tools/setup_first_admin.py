"""CLI script to create/promote the first SceneSound admin account.

Never expose first-admin creation in the web UI. Run locally or via one-off
container command after the user has registered in Firebase Auth:

    python tools/setup_first_admin.py --email admin@example.com
"""
from __future__ import annotations

import argparse
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from firebase_backend import BackendError, bootstrap_first_admin  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Promote the first SceneSound admin user.")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--email", help="Email address of the existing Firebase user.")
    group.add_argument("--uid", help="Firebase UID of the existing Firebase user.")
    parser.add_argument(
        "--allow-additional",
        action="store_true",
        help="Allow promoting an admin even if another admin already exists.",
    )
    args = parser.parse_args(argv)
    identifier = args.uid if args.uid else args.email
    try:
        result = bootstrap_first_admin(
            identifier,
            by_uid=bool(args.uid),
            allow_additional=args.allow_additional,
        )
    except BackendError as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    print(
        f"Promoted {result['email'] or result['uid']} (uid={result['uid']}) "
        f"to role={result['role']}."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
