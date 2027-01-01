"""Group actual cook messages (excluding the duplicated LogInit summary) and check exports."""
import argparse
import csv
import json
from collections import Counter
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from verify_iostore_maps import entries


def run(release, out):
    evidence = release / 'Evidence'
    log, = evidence.glob('QA_*-Development-*.log')
    text = log.read_text(encoding='utf-8-sig', errors='replace')
    lines = text.splitlines()
    counts = Counter()
    rows = []
    for n, line in enumerate(lines, 1):
        if '*** COOK COMMAND COMPLETED' in line or re.match(r'^LogInit: Display: (Success|Failure) - \d+ error', line):
            break
        if not re.match(r'^Log\w+: Warning:', line):
            continue
        if line.startswith('LogInit:'):
            continue
        pkg = actor = ''
        group = 'other'
        if 'empty engine version' in line and '/Content/' in line.replace('\\','/'):
            pkg = '/Game/' + line.replace('\\','/').split('/Content/')[-1].split('.uasset:')[0]
            group = 'empty_version'
        if 'Disabling interpolated spawn' in line and 'NiagaraEmitter /Game/' in line:
            name = line.split('NiagaraEmitter ')[-1]
            pkg = name.split('.')[0]
            actor = name.partition(':')[2]
            group = 'niagara'
        if 'class (Rig) does not exist' in line and 'outer Package /Game/' in line:
            pkg = line.split('outer Package ')[1].split()[0]
            group = 'legacy_rig'
        counts[group] += 1
        rows.append(dict(line=n, group=group, package=pkg, emitter=actor, message=line))
    cooked = set((evidence/'ReferencedSet.txt').read_text(encoding='utf-8-sig').lower().splitlines())
    catalog = {key.casefold():p.name for p in (release/'Windows/FPSGAME/Content/Paks').glob('*.utoc') for key, _ in entries(p)}
    summary = {}
    for row in rows:
        pkg = row['package']
        if not pkg:
            continue
        item = summary.setdefault(pkg, dict(group=row['group'], count=0, emitters=[], cooked=pkg.lower() in cooked, index=catalog.get(pkg.casefold()+'.uasset')))
        item['count'] += 1
        if row['emitter'] and row['emitter'] not in item['emitters']:
            item['emitters'].append(row['emitter'])
    out.mkdir(parents=True,exist_ok=True)
    with (out/'warnings.csv').open('x',encoding='utf-8-sig',newline='') as f:
        writer = csv.DictWriter(f, fieldnames=('line','group','package','emitter','message'))
        writer.writeheader()
        writer.writerows(rows)
    totals = re.findall(r'LogInit: Display: (?:Success|Failure) - (\d+) error\(s\), (\d+) warning\(s\)',text)
    data = dict(log=log.name, totals=totals, occurrences=counts, packages=summary)
    with (out/'warnings.json').open('x',encoding='utf-8') as f:
        json.dump(data,f,indent=2)
    print(log.name,totals,dict(counts),len(summary))
    for name,item in summary.items():
        print(item['count'],len(item['emitters']),item['index'],name)


if __name__ == '__main__':
    args=argparse.ArgumentParser()
    args.add_argument('release',type=Path)
    args.add_argument('out',type=Path)
    opts=args.parse_args()
    run(opts.release,opts.out)
