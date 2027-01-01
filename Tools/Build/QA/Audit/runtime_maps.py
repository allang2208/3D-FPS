"""Audit native routes, serialized world references and actual Windows package receipts.

Does not run UAT, launch the game or alter a build. All identities are full long
package names. A path to a mesh, a duplicate leaf name or a directory is not a map.
"""
from __future__ import annotations

from collections import defaultdict, Counter
import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[4]
PACKAGE = re.compile(r'/Game/[A-Za-z0-9_/-]+', re.I)
WORLD = re.compile(r'/Game/(?:[A-Za-z0-9_-]+/)+L_[A-Za-z0-9_-]+', re.I)
CALL = re.compile(r'\b(OpenLevel(?:BySoftObjectPtr|ByName)?|ServerTravel|ClientTravel(?:Internal)?|'
                  r'LoadStreamLevel(?:BySoftObjectPtr)?|LoadLevelInstance(?:BySoftObjectPtr)?|'
                  r'PrepareMapChange|SeamlessTravel|SetClientTravel|GetStreamingLevel|LoadPackageAsync)\s*\(')
LEX = re.compile(r'"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'|//[^\n]*|/\*.*?\*/', re.S)
UNITS = {'.h', '.hpp', '.cpp', '.inl', '.cc', '.cxx', '.ipp'}
IGNORE = {'Binaries', 'Intermediate', 'Saved', '.git', 'DerivedDataCache', '__pycache__', 'ThirdParty'}
EXT = {'.json', '.csv', '.ini', '.txt', '.uplugin'}
ROWS = re.compile(r'^\s*\+MapsToCook\s*=\s*\(\s*FilePath\s*=\s*"([^"]+)"\s*\)\s*(?:;.*)?$', re.M|re.I)


def read(path):
    raw = path.read_bytes()
    return raw.decode('utf-16' if raw.startswith((b'\xff\xfe', b'\xfe\xff')) else 'utf-8-sig')


def safe(name):
    return bool(PACKAGE.fullmatch(name)) and '//' not in name and not name.endswith('/')


def source_files(root):
    for name in ('Source','Config','Plugins','Content/ColdSteelData'):
        for folder, dirs, files in os.walk(root/name):
            dirs[:] = [d for d in dirs if d not in IGNORE and not (name=='Config' and d=='Packaging')]
            for leaf in files:
                p = Path(folder)/leaf
                if p.suffix.lower() in UNITS | EXT:
                    yield p


def clean(text):
    def replace(m):
        return '\n'*m[0].count('\n')+' ' if m[0].startswith('/') else m[0]
    return LEX.sub(replace, text)


def call_sites(text):
    # Balance parentheses instead of assuming one statement per line. Ignore
    # words inside C++ literals. Address joins and console probes are reviewed too.
    masked = LEX.sub(lambda m: ' '*len(m[0]), text)
    for match in CALL.finditer(masked):
        depth = 1
        end = match.end()
        while end<len(masked) and depth:
            depth += (masked[end]=='(') - (masked[end]==')')
            end += 1
        if depth:
            raise ValueError('Unbalanced map loader: '+text[match.start():match.end()+60])
        expr = re.sub(r'\s+', ' ', text[match.start():end])
        if not re.search(r'"/Engine/Maps/Entry(?:\?[^"]*)?"',expr):
            yield text.count('\n',0,match.start())+1,expr


def discover(root, policy, worlds):
    uses, calls, problems = defaultdict(set), [], []
    names = {p.lower():p for p in worlds}
    approved = set(policy['worlds'].values())
    exceptions = policy['optional']
    for path in source_files(root):
        origin = path.relative_to(root).as_posix().removeprefix('Source/FPSGAME/')
        text = read(path).replace('\\/', '/')
        if path.suffix.lower()=='.ini':
            text = '\n'.join(row for row in text.splitlines() if not row.lstrip().startswith(';'))
        if path.suffix.lower() in UNITS:
            text = clean(text)
            for number, expr in call_sites(text):
                calls.append((origin,number,expr))
                if origin not in policy['routeConsumers']:
                    problems.append(f'Unreviewed map loader {origin}:{number} {expr}')
        for value in set(PACKAGE.findall(text)):
            if value.lower() not in names and not WORLD.fullmatch(value):
                continue
            uses[value].add(origin)
            if value not in approved and origin not in exceptions.get(value, ()):
                problems.append(f'Unregistered map path {value} in {origin}')
    return uses, sorted(calls), sorted(set(problems))


def catalog(root):
    policy = json.loads(read(root/'Config/Packaging/RuntimeMaps.json'))
    roles = policy['worlds']
    if policy['schema'] != 1 or not roles or len(roles)!=len(set(p.lower() for p in roles.values())):
        raise ValueError('Invalid or duplicate runtime map identities')
    for group in list(policy['serialized'].values()) + list(policy['routeConsumers'].values()):
        for role in group:
            if role not in roles and role not in ('@optional','@address'):
                raise ValueError('Unknown runtime map role: '+role)
    for host,room in policy['network']['hostedDungeon'].items():
        if host not in policy['network']['listen'] or room not in policy['network']['teamTravel']:
            raise ValueError('Unreachable multiplayer room '+room)
    for role in policy['network']['teamTravel'] + policy['network']['listen']:
        if role not in roles: raise ValueError('Unregistered network route '+role)
    return policy


def inventory(root):
    result = {}
    for base in ('Content','Plugins'):
        for folder, dirs, files in os.walk(root/base):
            dirs[:] = [d for d in dirs if d not in IGNORE]
            for file in files:
                if not file.lower().endswith('.umap'):continue
                path = Path(folder)/file
                if base=='Content':
                    package = '/Game/'+path.relative_to(root/base).with_suffix('').as_posix()
                else:
                    rel = path.relative_to(root/base).with_suffix('').parts
                    if 'Content' not in rel:continue
                    i=rel.index('Content')
                    if i<1:continue
                    package='/'+rel[i-1]+'/'+('/'.join(rel[i+1:]))
                if package in result:
                    raise ValueError('Duplicate world on disk: '+package)
                result[package]=path
    return result


def validate(root, policy, files, command=None):
    from embedded_paths import strings
    problems=[]
    roles=policy['worlds']
    required=set(roles.values())
    ini=read(root/'Config/DefaultGame.ini')
    configured=ROWS.findall(ini)
    if len(configured)!=len(set(p.lower() for p in configured)):
        problems.append('Duplicate MapsToCook entries')
    if set(configured)!=required:
        problems.append('MapsToCook differs from RuntimeMaps.json: '+str(sorted(required.symmetric_difference(configured))))
    if command is not None and (set(command)!=required or len(command)!=len(required)):
        problems.append('UAT -map does not exactly match the registered long package names')
    never=[n.lower().rstrip('/') for n in re.findall(
        r'^\s*\+DirectoriesToNeverCook\s*=\s*\(\s*Path\s*=\s*"([^"]+)"',ini,re.I|re.M)]
    for package in sorted(required):
        if not safe(package) or package not in files or files[package].stat().st_size==0:
            problems.append('Missing, empty or noncanonical .umap: '+package)
        if any(package.lower()==n or package.lower().startswith(n+'/') for n in never):
            problems.append('Map under NeverCook: '+package)
    engine=read(root/'Config/DefaultEngine.ini')
    for setting,value in re.findall(r'^\s*(GameDefaultMap|ServerDefaultMap|TransitionMap)\s*=\s*(/Game/[\w/-]+)',engine,re.M|re.I):
        if value not in required:problems.append(setting+' outside runtime maps: '+value)
    if roles.get('hub') not in re.findall(r'^\s*GameDefaultMap\s*=\s*(/Game/[\w/-]+)',engine,re.M|re.I):
        problems.append('Default startup map and hub differ')
    # One exact package per serialized soft world. The two ForestPathForest
    # packages have identical leaves, but only one is the village landscape.
    by_lower={name.lower():name for name in files}
    embedded={}
    for package in sorted(required & files.keys()):
        hits=set()
        for value in strings(files[package]):
            if value in by_lower:
                hits.add(by_lower[value])
            elif WORLD.fullmatch(value):
                problems.append('Missing serialized world '+value+' in '+package)
        hits.discard(package)
        embedded[package]=sorted(hits)
        for target in sorted(hits-required):
            problems.append(f'Undeclared world {target} inside {package}')
    for role,targets in policy['serialized'].items():
        for name in targets:
            if roles[name] not in embedded.get(roles[role],[]):
                problems.append('Missing serialized binding: '+role+' -> '+name)
    # Check the same sources used by the multiplayer compatibility digest.
    build=read(root/'Source/FPSGAME/FPSGAME.Build.cs')
    for role in ['village',*policy['serialized']['village']]:
        if '"Content/'+roles[role][6:]+'.umap"' not in build:
            problems.append('Hills identity missing '+role)
    if '"'+roles['buildings'].split('/TemperateHills/')[-1]+'.umap"' not in build:
        problems.append('Hills identity missing village buildings')
    uses,calls,issues=discover(root,policy,files)
    problems.extend(issues)
    for origin,entrypoints in policy['routeConsumers'].items():
        if not (root/'Source/FPSGAME'/origin).is_file() and not (root/origin).is_file():
            problems.append('Missing reviewed route source: '+origin)
        for package,consumers in uses.items():
            if origin in consumers and package in required and package not in {roles.get(n) for n in entrypoints}:
                problems.append(f'Unexpected map target {package} in {origin}')
    ledger=read(root/'Config/Packaging/MapLoaders.tsv').splitlines()
    reviewed=Counter(row for row in ledger if row and not row.startswith('#'))
    observed=Counter(f'{origin}\t{expr}' for origin,_,expr in calls)
    for row in sorted((observed-reviewed)+(reviewed-observed)):
        problems.append('New or changed loader requires route review: '+row)
    return dict(maps=sorted(required),configured=configured,serialized=embedded,
                sourcePaths={k:sorted(v) for k,v in sorted(uses.items())},calls=calls,issues=sorted(set(problems)))


def check_embedded(policy, refs, roots, files):
    required=set(policy['worlds'].values())
    errors=[]
    for target, owners in refs.items():
        if target in required or target not in files:continue
        for asset in owners:
            owner=asset.removesuffix('.umap')
            external = owner.lower().replace('/__externalactors__/','/').replace('/__externalobjects__/','/')
            if (owner in required or any(owner.lower().startswith(s.rstrip('/')+'/') for s in roots)
                    or any(external.startswith(p.lower()+'/') for p in required)):
                errors.append(f'Unregistered world reference in {asset}: {target}')
    if errors:raise ValueError('\n'.join(errors[:20]))


def require_success(report):
    if report['issues']: raise ValueError('\n'.join(report['issues'][:30]))


def receipt(policy, referenced, manifest=None, native=None, ticket=None):
    """Accept only actual cooked package names and staged filenames (never stems)."""
    maps=set(policy['worlds'].values())
    cooked={line.strip().lower() for line in read(referenced).splitlines() if line.strip()}
    staged=set()
    problems=[]
    if manifest:
        for line in read(manifest).splitlines():
            entry=line.split('\t',1)[0].replace('\\','/').lower()
            if entry.startswith('fpsgame/content/'):
                staged.add('/game/'+entry[len('fpsgame/content/'):])
        if not staged: problems.append('No staged project files in '+str(manifest))
    dependencies=set()
    if native:
        records=read(native).splitlines()
        if not ticket or not records or records[0]!='# '+ticket:
            problems.append('Mismatched native map receipt')
        actual={s[1:].lower() for s in records if s.startswith('@')}
        if actual!={p.lower() for p in maps}:
            problems.append('Native map set differs from requested set')
        dependencies={s[1:] for s in records if s.startswith('+')}
        if not dependencies:problems.append('Missing native direct dependencies')
    missing_cook=sorted(p for p in maps|dependencies if p.lower() not in cooked)
    if missing_cook:problems.append('Not cooked: '+', '.join(missing_cook[:24]))
    missing_stage=[]
    if manifest:
        missing_stage=sorted(p for p in maps|dependencies
            if p.lower()+('.umap' if p in maps else '.uasset') not in staged)
        if missing_stage: problems.append('Not staged: '+', '.join(missing_stage[:24]))
    return dict(maps=sorted(maps),scope=ticket,dependencies=len(dependencies),
                missingCook=missing_cook,missingStage=missing_stage,stageChecked=bool(manifest),issues=problems)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--out',type=Path,required=True)
    parser.add_argument('--maps')
    parser.add_argument('--referenced',type=Path)
    parser.add_argument('--manifest',type=Path)
    parser.add_argument('--native',type=Path)
    parser.add_argument('--ticket')
    args=parser.parse_args()
    policy=catalog(ROOT)
    if args.referenced:
        report=receipt(policy,args.referenced,args.manifest,args.native,args.ticket)
    else:
        if args.manifest or args.native or args.ticket:raise ValueError('Required ReferencedSet missing')
        report=validate(ROOT,policy,inventory(ROOT),args.maps.split('+') if args.maps else None)
    with args.out.open('x',encoding='utf-8') as stream:
        json.dump(report,stream,ensure_ascii=False,indent=2)
    require_success(report)
    print('QA map coverage:',len(report['maps']),'worlds,',report.get('dependencies',0),'native dependencies,',args.out)


if __name__=='__main__':
    main()
