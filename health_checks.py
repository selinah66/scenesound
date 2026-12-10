"""Read-only readiness checks. Never submit an AI request or reveal credentials."""
import ast
import importlib.util
from pathlib import Path
import shutil
import subprocess

ROOT=Path(__file__).resolve().parent
REQUIRED=[
 'app.py','studio_state.py','generation_ui.py','project_state.py','project_backup.py','project_tools_ui.py',
 'ui/components.py','ui/studio.css','ui/metal-wordmark.js','static/tokens.css',
 'studio_pages/__init__.py','studio_pages/home.py','studio_pages/scene.py','studio_pages/generate.py',
 'studio_pages/preview.py','studio_pages/edit.py','studio_pages/compare.py','studio_pages/revisions.py',
 'editing_workspace/frontend/index.html','editing_workspace/frontend/workspace.js',
 'editing_workspace/frontend/audio.js','editing_workspace/frontend/workspace.css','data/sound_descriptions.csv',
 'mvp/mood.py','mvp/prompts.py','mvp/iteration.py','mvp/refinement.py','mvp/generation_jobs.py',
 'mvp/generation_usage.py','mvp/preview_cache.py',
]


def local_checks(root=ROOT):
    root=Path(root)
    result=[]
    for name in REQUIRED:
        path=root/name
        ok=path.is_file()
        if ok and path.suffix=='.py':
            try:
                source=path.read_text(encoding='utf-8')
                tree=ast.parse(source,filename=name)
                ok=not any(line.startswith(('<<<<<<< ','=======','>>>>>>> ')) for line in source.splitlines())
                if name=='ui/components.py':
                    funcs={node.name:node for node in tree.body if isinstance(node,ast.FunctionDef)}
                    ok=ok and all(key in funcs and ('paged' in {a.arg for a in [*funcs[key].args.args,*funcs[key].args.kwonlyargs]} or funcs[key].args.kwarg) for key in ('intro','hero','closing'))
            except (OSError,SyntaxError,UnicodeError): ok=False
        result.append({'check':name,'ok':bool(ok)})
    for binary in ('ffmpeg','ffprobe'):
        result.append({'check':binary,'ok':bool(shutil.which(binary))})
    return result


def service_checks(session):
    from firebase_backend import require_admin,_clients
    from cloud_storage import _bucket
    require_admin(session)
    app,db=_clients()
    result=[]
    try:
        db.collection('scenesound_health').document('readiness').get(timeout=8,retry=None)
        result.append({'check':'Firestore read','ok':True})
    except Exception: result.append({'check':'Firestore read','ok':False})
    try:
        next(iter(_bucket(app).list_blobs(max_results=1,timeout=8,retry=None)),None)
        result.append({'check':'Private storage listing','ok':True})
    except Exception: result.append({'check':'Private storage listing','ok':False})
    return result
