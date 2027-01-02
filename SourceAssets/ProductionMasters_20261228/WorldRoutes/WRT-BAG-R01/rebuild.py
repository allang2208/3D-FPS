"""Materialize a pinned offline export in a new directory. No engine or game writes."""
import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

here = Path(__file__).resolve().parent
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('output', type=Path)
parser.add_argument('--project', type=Path)
args = parser.parse_args()
project = args.project.absolute() if args.project else here.parents[3]
dest = args.output.absolute()
content = (project / 'Content').resolve()
if dest.resolve() != dest or '..' in dest.parts or dest.is_relative_to(content) or dest.is_relative_to(project / 'Source') or dest.is_relative_to(project / 'SourceAssets'):
    raise ValueError('Select a new physical work directory')
idx = json.loads((here / 'index.json').read_bytes())


def raw(name):
    path = content / name[8:] if name.startswith('Content/') else project / name
    if '..' in path.parts or not (path.is_relative_to(project) or path.is_relative_to(content)) or path.resolve() != path:
        raise ValueError(name)
    blob = path.read_bytes()
    if hashlib.sha256(blob).hexdigest() != idx['inputs'][name]:
        raise ValueError('Source version changed: ' + name)
    return blob


def write(name, value):
    out = dest / name
    if out.resolve() != out or not out.is_relative_to(dest) or '..' in out.parts:
        raise ValueError(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    blob = value if isinstance(value, bytes) else json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True, allow_nan=False).encode()
    with out.open('xb') as stream:
        stream.write(blob)
    if out.read_bytes() != blob:
        raise IOError(out)


dest.mkdir(parents=True, exist_ok=False)


texts = {Path(name).name: raw(name).decode('utf-8-sig') for name in idx['inputs']}
widget = texts['ColdSteelInventoryWidget.cpp']
gear = texts['ColdSteelEquipmentLayout.h']


def section(begin, following):
    start = widget.index(begin)
    return widget[start:widget.index(following, start + len(begin))].strip() + '\n'


def values(expr, text):
    return tuple(map(int, re.search(expr, text).groups()))


columns, = values(r'Columns\s*=\s*(\d+)', gear)
count, = values(r'CellCount\s*=\s*(\d+)', gear)
limit, h0, limit2, h1, h2 = values(r'GearHeight=ViewHeight<(\d+)\?(\d+)\.f:ViewHeight<(\d+)\?(\d+)\.f:(\d+)\.f', widget)
mapping = {int(k): int(v) for k, v in re.findall(r'if\s*\(Cell == (\d+)\)\s*return (\d+)', gear)}
valid, = values(r'Cell < (\d+) \? Cell : INDEX_NONE', gear)
grid = [mapping.get(i, i if i < valid else None) for i in range(count)]
write('equipment.json', dict(columns=columns, rows=(count+columns-1)//columns,
                             slots=grid, heightBreaks=[limit,limit2], heights=[h0,h1,h2]))
branches = {'Inventory': dict(Warehouse=False, MountBag=False, FollowerBag=False)}
for name in ('Warehouse','MountBag','FollowerBag'):
    line = next(line for line in widget.splitlines() if '::Configure'+name+'(' in line)
    flags = {key: val=='true' for key,val in re.findall(r'b(Warehouse|MountBag|FollowerBag)=(true|false)', line)}
    if len(flags)!=3:
        raise ValueError(name)
    branches[name] = flags
write('storage.json', branches)
write('layout.cpp.txt', section('UColdSteelInventoryWidget::FBoardLayout UColdSteelInventoryWidget::Layout(', 'bool UColdSteelInventoryWidget::Hit(').encode())
write('storage.cpp.txt', section('void UColdSteelInventoryWidget::ConfigureWarehouse(', 'void UColdSteelInventoryWidget::SetWarehouseFilter(').encode())
refs = {}
for name,text in texts.items():
    if name.endswith('Audit.cpp'):
        refs[name] = [line.strip() for line in text.splitlines() if '->Layout(' in line or '.BagY' in line or '.GearY' in line]
        if not refs[name]:
            raise ValueError(name)
write('pointer-callers.json', refs)
