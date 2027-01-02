"""Isolated authoring stage for the original four shared bottles. Python 3.11."""
from pathlib import Path
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys

LIB = Path(__file__).resolve().parents[1]
ROOT = LIB.parents[3]
BASE = ROOT / 'SourceAssets/PotionTiersBlender20260926'
BODY = Path('F:/FPSGAMEData/ArtProduction/SourceAssets/Items/PotionTiersV2_20261220')
TOOL = ROOT / 'Tools/AlchemyWorkbench/author_potion_waistband_v2.py'
BLENDER = Path('E:/Program Files/Blender Foundation/Blender 5.1/blender.exe')


def require(value, reason):
    if not value:
        raise RuntimeError(str(reason))


def sha(path):
    with path.open('rb') as handle:
        return hashlib.file_digest(handle, 'sha256').hexdigest()


def emit(path, value):
    with path.open('x', encoding='utf-8') as fout:
        json.dump(value, fout, ensure_ascii=False, indent=2)


def read(path):
    return json.loads(path.read_bytes())


class Stage:
    def __init__(self, mode, batch):
        require(mode in ('trial', 'official'), mode)
        require(re.fullmatch(r'[A-Za-z0-9_-]{1,32}', batch), batch)
        require(ROOT == Path.cwd() and (ROOT / 'FPSGAME.uproject').is_file(), ROOT)
        self.mode = mode
        self.job = ROOT / 'Work/PotGeo-01a2cd38' / batch
        require(self.job.resolve() == self.job and self.job.parent.parent.parent == ROOT, self.job)
        self.job.mkdir(parents=True, exist_ok=False)
        self.sources = {}
        self.versions = {}
        for side in ['BASE', 'BODY']:
            recipe = LIB / side / 'inputs.json'
            self.versions[side] = sha(recipe)
            for record in read(recipe)['files']:
                path = ROOT / record['path']
                require(path.resolve() == path and sha(path) == record['sha256'], path)
                self.sources[path] = record['sha256']
        self.used = []
        self.inputs = self.job / 'Input'
        self.one = self.job / 'V1'
        self.two = self.job / 'V2'
        for folder in [self.one, self.two, self.inputs, self.job/'tmp', self.job/'profile']:
            folder.mkdir()
        self.executions = []

    def take(self, path, dest):
        require(path in self.sources and dest.resolve().is_relative_to(self.job), path)
        dest.parent.mkdir(exist_ok=True, parents=True)
        with path.open('rb') as src, dest.open('xb') as target:
            shutil.copyfileobj(src, target)
        require(sha(dest) == self.sources[path], dest)
        self.used.append(dict(source=path.as_posix(), local=dest.relative_to(self.job).as_posix(),
                              sha256=self.sources[path]))

    def blender(self, tag, script, *args):
        cmd = [str(BLENDER), '-b', '-t', '1', '--factory-startup', '--offline-mode',
               '--disable-autoexec', '--python-exit-code', '9', '--python', str(script), '--', *args]
        private = str(self.job / 'tmp')
        env = {**os.environ, 'TMP':private, 'TEMP':private, 'BLENDER_USER_RESOURCES':str(self.job/'profile'),
               'PYTHONDONTWRITEBYTECODE':'1', 'OMP_NUM_THREADS':'2', 'OPENBLAS_NUM_THREADS':'1'}
        with (self.job / (tag + '.log')).open('xb') as output:
            p = subprocess.run(cmd, cwd=self.job, env=env, stdout=output, stderr=subprocess.STDOUT,
                               creationflags=subprocess.CREATE_NO_WINDOW | subprocess.BELOW_NORMAL_PRIORITY_CLASS)
        print(tag, 'exit', p.returncode, flush=True)
        self.executions.append(dict(tag=tag, command=cmd, script_sha=sha(script), exitCode=p.returncode))
        require(p.returncode == 0, self.job / (tag+'.log'))

    def generate(self, name, script):
        guard = LIB / 'BASE' / 'guard.py'
        runner = self.job / 'guard.py'
        if not runner.exists():
            shutil.copyfile(guard, runner)
        require(sha(runner) == sha(guard), guard)
        self.blender(name, runner, name, str(script))

    def base(self):
        for name in ['design.json', 'author_bottles.py']:
            self.take(BASE / name, self.one / name)
        donor = self.inputs / 'LiveBase'
        for path in self.sources:
            if path.parent == BASE and path.suffix == '.blend':
                self.take(path, donor / path.name)
        require(len(list(donor.glob('*.blend'))) == 4, 'Missing editable donor')
        # A Blender bevel follows edge indices. Reuse that ordering only, after
        # proving the generated faces imply exactly the same undirected edge set.
        program = self.one / 'author_bottles.py'
        source = program.read_text(encoding='utf8')
        replacement = (LIB/'BASE'/'ordering.py').read_text(encoding='utf8')
        for key, value in [('def main():', replacement+'\n\ndef main():'),
                           ('        bpy.ops.wm.read_factory_settings(use_empty=True)',
                            '        order_for(tier)\n        bpy.ops.wm.read_factory_settings(use_empty=True)'),
                           ('mesh.from_pydata(vertices,[],faces)',
                            'mesh.from_pydata(vertices,ordered_edges(collection.name,name,faces),faces)')]:
            require(source.count(key) == 1, key)
            source = source.replace(key, value)
        program.write_text(source, encoding='utf8')
        self.generate('base', program)
        require(len(list(self.one.glob('*.blend'))) == 4, 'Missing base master')
        return donor if self.mode == 'official' else self.one

    def finish(self):
        for path, digest in self.sources.items():
            require(sha(path) == digest, path)
        for side, digest in self.versions.items():
            require(sha(LIB / side / 'inputs.json') == digest, side)
        return dict(mode=self.mode, workspace=self.job.as_posix(), inputs=self.used,
                    recipes=self.versions, executions=self.executions, blender_sha256=sha(BLENDER),
                    verifiedInputs=len(self.sources))
