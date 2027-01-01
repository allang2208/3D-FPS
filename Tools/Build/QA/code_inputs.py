"""Capture build inputs and allow only explicitly reviewed, same-resource C++ changes."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[3]
# These files describe the runtime surface. Changes require a full cook even
# if someone also lists them in a review. Include dynamically formatted paths.
ROUTES = re.compile(rb'/(?:Game|Engine|Script|[A-Za-z0-9_]+Content)/[^"\r\n]*'
                    rb'|^[ \t]*#[ \t]*(?:include|define|if|elif|pragma).*'
                    rb'|^.*(?:LoadObject|LoadClass|SoftObject|SoftClass|RequestAsyncLoad|'
                    rb'ProjectContentDir|FObjectFinder|FClassFinder|GetLifetimeReplicatedProps|'
                    rb'DOREPLIFETIME|NetSerialize|Serialize\(|SaveGame|CustomVersion|'
                    rb'IMPLEMENT_PRIMARY_GAME_MODULE|IMPLEMENT_MODULE|GlobalShader).*', re.M)
EXCLUDE = {'Intermediate', 'Saved', 'Binaries', '.git', '__pycache__'}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def capture(cutoff_ns=None, *, observed=None):
    code, resources, links = {}, {}, {}
    # Map-only edits can change entry points, streamed instances and HillsContent
    # even when the C++ files have not changed. Do not reuse old containers then.
    contract = ROOT/'Config/Packaging/RuntimeMaps.json'
    worlds = json.loads(contract.read_text(encoding='utf-8-sig'))['worlds']
    map_files = {'Content/' + p[6:] + '.umap' for p in worlds.values()}
    newer, frozen_art = [], []
    def observe(filename, stat, rel):
        if rel in map_files:
            h = hashlib.sha256()
            with open(filename,'rb') as stream:
                for block in iter(lambda:stream.read(1024*1024), b''):
                    h.update(block)
            resources[rel] = h.hexdigest()
            return
        # Observe additions, removals and writes in parallel production. The
        # declared worlds above use SHA-256. Large source art uses NTFS metadata;
        # the final stage comparison separately hashes every container.
        if rel.startswith('Content/') and rel.lower().endswith(('.uasset', '.umap', '.ubulk', '.uexp')):
            resources[rel] = (stat.st_size, stat.st_mtime_ns)
            if cutoff_ns and stat.st_mtime_ns > cutoff_ns:
                frozen_art.append(rel)
            return
        if rel.startswith('Content/') and rel.lower().endswith('.udd'):
            return
        if cutoff_ns and stat.st_mtime_ns > cutoff_ns:
            newer.append(rel)
        # Container contents come from the signed release. Metadata is an extra
        # drift detector on local source art, not proof of the cooked bytes.
        if rel.startswith('Content/') and not rel.lower().endswith(('.json', '.csv', '.ini', '.txt', '.usf', '.ush')):
            resources[rel] = (stat.st_size, stat.st_mtime_ns)
            return
        data = Path(filename).read_bytes()
        full = digest(data)
        if rel.startswith('Source/FPSGAME/') and rel.endswith('.cpp'):
            code[rel] = [full, digest(b'\0'.join(ROUTES.findall(data)))]
        else:
            resources[rel] = full

    def walk(folder, rel):
        with os.scandir(folder) as entries:
            for entry in entries:
                if entry.name in EXCLUDE and not rel.startswith('Content'):
                    continue
                key = rel + '/' + entry.name
                stat = entry.stat(follow_symlinks=False)
                if getattr(stat, 'st_file_attributes', 0) & 0x400:
                    target = Path(entry.path).resolve(strict=True)
                    if (not key.startswith('Content/') or not target.is_dir()
                            or target != ROOT.parent/'FPSGAMEData'/key):
                        raise ValueError('Unexpected build input link: ' + key)
                    links[key] = str(target)
                    walk(target, key)
                elif entry.is_dir(follow_symlinks=False):
                    walk(entry.path, key)
                else:
                    observe(entry.path, stat, key)
    for child in ('Source', 'Config', 'Plugins', 'Shaders', 'Content'):
        directory = ROOT/child
        if directory.is_dir():
            links[child] = str(directory.resolve(strict=True))
            walk(directory, child)
        elif child in ('Source', 'Config', 'Content'):
            raise FileNotFoundError(child)
    project = ROOT/'FPSGAME.uproject'
    observe(project, project.stat(), project.name)
    if frozen_art:
        raise ValueError('Updated art prevents retroactive baseline adoption: '+str(sorted(frozen_art)[:6]))
    if not map_files or not map_files.issubset(resources):
        raise ValueError('Missing declared source maps: ' + str(sorted(map_files-resources.keys())))
    if newer:
        raise ValueError('Newer inputs prevent initial baseline adoption: ' + ', '.join(newer[:8]))
    if not code or not resources:
        raise ValueError('Incomplete project inputs')
    # Read-only detail for reviewing a completed stage. Never override live inputs.
    if observed is not None:
        observed.update(resources=resources.copy(), links=links.copy())
    frozen = digest(json.dumps([resources, links], sort_keys=True, separators=(',', ':')).encode())
    return dict(schema=1, fixed=frozen, fileCount=len(resources), cpp=dict(sorted(code.items())),
                maps={p:resources[p] for p in sorted(map_files)},
                config={k:v for k,v in resources.items() if k.startswith('Config/')})


def load(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))


def compare(base, now, review):
    if base['schema'] != 1 or now['schema'] != 1 or base['fixed'] != now['fixed']:
        raise ValueError('Asset, config, plugin, header, shader or build rule changed. Full cook required.')
    old, new = base['cpp'], now['cpp']
    if old.keys() != new.keys():
        raise ValueError('Changed source membership. Full cook required.')
    changes = {}
    for path in old:
        if old[path] == new[path]:
            continue
        if old[path][1] != new[path][1]:
            raise ValueError('Changed resource, build or serialization route: ' + path)
        changes[path] = dict(before=old[path][0], after=new[path][0])
    approved = load(review)
    if not changes or changes != approved['changes'] or not approved['reason'].strip():
        raise ValueError('Reviewed changes do not match: ' + str(sorted(changes)))
    print('Reviewed implementation files:', len(changes), 'fixed inputs:', now['fileCount'])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('output', type=Path)
    parser.add_argument('--reference', type=Path)
    parser.add_argument('--review', type=Path)
    parser.add_argument('--adopt-before', type=Path)
    opts = parser.parse_args()
    data = capture(opts.adopt_before.stat().st_mtime_ns if opts.adopt_before else None)
    if opts.reference and opts.review:
        compare(load(opts.reference), data, opts.review)
    elif opts.reference and load(opts.reference) != data:
        before=load(opts.reference)
        changed=[key for group in ('cpp','maps','config') for key in before.get(group,{}).keys() | data[group].keys()
                 if before.get(group,{}).get(key) != data[group].get(key)]
        raise ValueError('Project inputs changed during packaging. Output not published. '+
                         (str(sorted(changed)[:12]) if changed else 'Check art, game data, headers and build rules.'))
    elif opts.review and not opts.reference:
        raise ValueError('Review requires a captured baseline')
    with opts.output.open('x', encoding='utf-8') as out:
        json.dump(data, out, sort_keys=True, separators=(',', ':'))


if __name__ == '__main__':
    main()
