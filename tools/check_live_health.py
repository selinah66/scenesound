"""Public HTTP liveness smoke test; does not authenticate or call an AI API."""
import argparse
from urllib.parse import urlsplit,urlunsplit
from urllib.request import urlopen
parser=argparse.ArgumentParser()
parser.add_argument('url',help='Your deployed Streamlit app URL')
args=parser.parse_args()
p=urlsplit(args.url)
if p.scheme not in ('http','https') or not p.netloc or p.username or p.password:
    parser.error('Use a normal app URL without credentials.')
url=urlunsplit((p.scheme,p.netloc,p.path.rstrip('/')+'/_stcore/health','',''))
try:
    with urlopen(url,timeout=15) as response:
        ok=response.status==200 and response.read(100).strip().lower()==b'ok'
except Exception: ok=False
print('Streamlit HTTP liveness: '+('PASS' if ok else 'FAIL'))
print('Liveness does not verify that every page, database operation or generation works.')
raise SystemExit(0 if ok else 1)
