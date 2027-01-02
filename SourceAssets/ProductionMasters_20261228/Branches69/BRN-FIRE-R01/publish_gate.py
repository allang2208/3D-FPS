"""Release entry only. Review ownership, use the project build queue and select this edition."""
import hashlib
import json
import os
from pathlib import Path

def authorize(project, script):
    import unreal
    delivery = Path(__file__).resolve().parent
    data = json.loads((delivery / 'index.json').read_bytes())
    script = script.resolve()
    key = script.relative_to(project).as_posix()
    if key not in data['authoring'] or os.getenv('FPSGAME_AUTHOR_EDITION') != data['id']:
        raise RuntimeError('Offline recovery uses rebuild.py. Publishing requires the explicit edition ' + data['id'])
    if Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())).resolve() != project:
        raise RuntimeError('Foreign project or host')
    if '-run=pythonscript' not in unreal.SystemLibrary.get_command_line().lower():
        raise RuntimeError('Queued Python commandlet required')
    dirty = {str(p.get_path_name()) for p in unreal.EditorLoadingAndSavingUtils.get_dirty_content_packages()}
    for rel, sha in data['packages'].items():
        package = '/Game/' + rel.removesuffix('.uasset')
        if package in dirty:
            raise RuntimeError('Unsaved package: ' + package)
        path = project / 'Content' / rel
        # One call can contain multiple guarded installers in a single queued chain.
        if not path.exists():
            continue
        if path.is_symlink() or path.resolve() != (project / 'Content').resolve() / rel:
            raise RuntimeError('Unexpected physical destination: ' + rel)
        # Refuse an unrelated asset revision. A previous stage may already have saved
        # its own package during the chained Azure import, tracked in this process.
        state = getattr(unreal, '_BRN_FIRST_DIGESTS', {})
        identity = (os.getpid(), data['id'], os.environ.get('FPSGAME_QUEUE_BATCH'), rel)
        if identity not in state:
            if hashlib.sha256(path.read_bytes()).hexdigest() != sha:
                raise RuntimeError('Review version before updating ' + rel)
            state[identity] = sha
            unreal._BRN_FIRST_DIGESTS = state
