"""Copy canonical app tokens into the embedded editor's served directory."""
from pathlib import Path
import shutil
ROOT = Path(__file__).resolve().parents[1]
shutil.copyfile(ROOT / 'static/tokens.css', ROOT / 'editing_workspace/frontend/tokens.css')
print('Updated editor tokens from static/tokens.css.')
