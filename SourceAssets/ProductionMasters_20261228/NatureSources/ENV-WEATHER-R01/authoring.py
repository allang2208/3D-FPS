"""Queued UE weather revisions. Never use or reopen the October snapshot as writable state."""
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import sys

HOME = Path(__file__).resolve().parent
ROOT = HOME.parents[3]
SOURCE = ROOT/'SourceAssets/WeatherUpgrade20261017'
REVISIONS = ROOT/'Work/WeatherRevisions'
SPEC = json.loads((HOME/'recipe.json').read_bytes())


def revision(script, writes=True):
    sys.path.insert(0, str(ROOT/'Tools/Build'))
    from ue_python_queue import require_ue_ticket
    require_ue_ticket(script, writes=writes)
    ticket = os.environ['FPSGAME_QUEUE_BATCH']
    dest = REVISIONS/ticket
    if dest.resolve() != dest:
        raise RuntimeError('Unexpected output link')
    dest.mkdir(parents=True, exist_ok=False)
    return dest


def record(path, data):
    temp = path.with_suffix('.pending')
    with temp.open('x', encoding='utf-8') as out:
        json.dump(data, out, indent=2)
    temp.replace(path)


def package(path):
    if not re.fullmatch(r'/Game/[A-Za-z0-9_/]+(?:\.[A-Za-z0-9_]+)?', path):
        raise ValueError(path)
    root = (ROOT/'Content').resolve()
    file = root/(path[6:].split('.')[0]+'.uasset')
    if file.resolve() != file or not file.is_relative_to(root) or not file.is_file():
        raise RuntimeError('Unresolved package '+str(file))
    return file


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_request(kind, command):
    match = re.findall(r'(?:^|\s)-WeatherRequest=([A-Za-z0-9_-]{1,70})(?:\s|$)', command)
    if kind == 'index' and not match:
        return {}
    if len(match) != 1:
        raise ValueError('One explicit weather request is required')
    item = REVISIONS/'Requests'/(match[0]+'.json')
    if item.resolve() != item:
        raise ValueError(item)
    spec = json.loads(item.read_bytes())
    if spec.get('kind') != kind or not spec['targets'] or len(spec['targets']) > 64:
        raise ValueError('Invalid weather revision request')
    allowed = {SPEC['index']} if kind == 'index' else set(json.loads((SOURCE/'material-plan.json').read_bytes())) | set(SPEC['presets'])
    for path, expected in spec['targets'].items():
        if path not in allowed or sha(package(path)) != expected:
            raise RuntimeError('Unknown target or drift since approval: '+path)
    return spec['targets']


def backup(directory, path, expected):
    src = package(path)
    dst = directory/'Before'/(path[6:].split('.')[0]+'.uasset')
    dst.parent.mkdir(parents=True, exist_ok=True)
    files = []
    for suffix in ('.uasset', '.uexp', '.ubulk', '.uptnl'):
        file = src.with_suffix(suffix)
        if not file.exists():
            continue
        if file.resolve() != file or file.stat().st_nlink != 1:
            raise RuntimeError('Linked package requires separate review: '+str(file))
        copy = dst.with_suffix(suffix)
        with file.open('rb') as inp, copy.open('xb') as out:
            shutil.copyfileobj(inp, out)
        if sha(file) != sha(copy):
            raise RuntimeError('Backup differs: '+str(file))
        files.append({'path': str(copy), 'sha256': sha(copy)})
    if sha(dst) != expected:
        raise RuntimeError('Package changed before save: '+path)
    return {'backup': str(dst), 'before_sha256': expected, 'members': files}
