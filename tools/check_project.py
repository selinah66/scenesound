"""Offline source/asset readiness. Run from any directory; no keys required."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from health_checks import local_checks
checks=local_checks()
failed=[row['check'] for row in checks if not row['ok']]
if failed:
    print('Readiness failed:')
    for name in failed: print('- '+name)
    raise SystemExit(1)
print(f'{len(checks)} source, asset, syntax and media-tool checks passed.')
print('Firebase permissions, browser interaction and live generation still require acceptance testing.')
