"""Offline preflight: checks source files only; never imports the app or calls APIs."""
import ast
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
REQUIRED = {
    'browser_session.py': ['sync_browser_session', 'queue_save', 'queue_clear'],
    'firebase_ui.py': ['show_home_workspace', 'require_workspace'],
    'studio_pages/__init__.py': [],
    'studio_pages/home.py': ['render'],
    'studio_pages/scene.py': ['render'],
    'studio_pages/generate.py': ['render'],
    'studio_pages/preview.py': ['render'],
    'studio_pages/edit.py': ['render', 'result_actions'],
    'studio_pages/compare.py': ['render'],
    'studio_pages/revisions.py': ['history', 'remember_version', 'complete_revision', 'begin_prompt_edit', 'render'],
    'ui/components.py': ['intro', 'hero', 'closing', 'load_styles'],
    'mvp/mood.py': ['suggest_mood_from_scene'],
    'mvp/prompts.py': ['INTENSITY_LEVELS', 'analyze_scene_direction', 'build_prompt', 'resolve_mood_text', 'validate_prompt'],
    'mvp/iteration.py': ['INTENSITY_OPTIONS', 'PACING_OPTIONS', 'REFINEMENT_TAGS', 'TONE_OPTIONS',
                         'build_iteration_report', 'build_revised_prompt', 'create_version_record',
                         'has_actionable_feedback', 'merge_preferences', 'summarize_feedback'],
    'mvp/refinement.py': ['QUICK_SUGGESTIONS', 'interpret_conversational_feedback'],
    'mvp/generation_jobs.py': ['submit', 'read_job', 'check', 'can_forget', 'forget'],
    'audio_metadata.py': ['version_metadata'],
}
EDITED = ['app.py', 'generation_ui.py', 'studio_state.py', 'studio_pages/scene.py',
          'studio_pages/generate.py', 'studio_pages/revisions.py']
errors = []
for name in dict.fromkeys([*EDITED, *REQUIRED]):
    path = ROOT / name
    if not path.is_file():
        errors.append(f'Missing {name}; retain or merge the original branch file.')
        continue
    source = path.read_text(encoding='utf-8')
    if any(line.startswith(('<<<<<<< ', '=======', '>>>>>>> ')) for line in source.splitlines()):
        errors.append(f'Unresolved conflict markers: {name}')
        continue
    try:
        tree = ast.parse(source, filename=name)
    except SyntaxError as error:
        errors.append(f'{name}: {error}')
        continue
    defined = set()
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            defined.add(node.name)
        elif isinstance(node, (ast.Import, ast.ImportFrom)):
            defined.update(alias.asname or alias.name for alias in node.names)
        elif isinstance(node, ast.Assign):
            defined.update(item.id for target in node.targets for item in ast.walk(target) if isinstance(item, ast.Name))
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            defined.add(node.target.id)
    missing = set(REQUIRED.get(name, [])) - defined
    if missing:
        errors.append(f'{name} lacks {", ".join(sorted(missing))}; keep the prompting/iteration branch updates.')
    if name == 'mvp/generation_jobs.py':
        submit = next((node for node in tree.body if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == 'submit'), None)
        if submit and submit.args.kwarg is None:
            accepted = {arg.arg for arg in [*submit.args.posonlyargs, *submit.args.args, *submit.args.kwonlyargs]}
            if not {'parent_version_id', 'feedback'} <= accepted:
                errors.append('mvp/generation_jobs.py: submit must accept parent_version_id and feedback from the feature branch.')
    if name == 'ui/components.py':
        functions = {node.name: node for node in tree.body if isinstance(node, ast.FunctionDef)}
        for label in ('intro', 'hero', 'closing'):
            function = functions.get(label)
            if function and function.args.kwarg is None:
                accepted = {arg.arg for arg in [*function.args.args, *function.args.kwonlyargs]}
                if 'paged' not in accepted:
                    errors.append(f'ui/components.py: {label} must accept paged; copy the matching UI compatibility update.')
if errors:
    print('Resolve these before launching:')
    for error in errors:
        print(f'- {error}')
    sys.exit(1)
print('Offline source checks passed. Launch the app and check the UI before any paid generation.')
print('This check does not test Firebase credentials, API availability, or browser playback.')
