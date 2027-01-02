"""Regenerate GardenWeather shader inputs and object links outside Unreal."""
import argparse
import hashlib
import json
from pathlib import Path
import runpy

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[3]
TOOLS = PROJECT / 'Tools/Fluids/GardenWeather'
BASE = '/Game/Fluids/GardenWeather/'


def build(target, *, production=Path("F:/FPSGAMEData/ArtProduction")):
    target = Path(target).absolute()
    if target.resolve() != target or not target.is_relative_to(PROJECT / "Work"):
        raise ValueError("Choose a new unlinked directory under project Work")
    target.mkdir(parents=True, exist_ok=False)
    index = json.loads((HERE / 'index.json').read_bytes())

    def data(filename):
        src = production / index['source'] / filename
        if src.resolve() != src:
            raise ValueError(src)
        b = src.read_bytes()
        if hashlib.sha256(b).hexdigest() != index['inputs'][filename]:
            raise ValueError(f"Unknown source revision: {filename}")
        return json.loads(b)

    def output(name, value):
        with (target / (name + '.json')).open('x', encoding='utf8') as f:
            json.dump(value, f, indent=2, ensure_ascii=False)

    g = runpy.run_path(str(TOOLS / 'garden_recipe.py'))
    groups, assets = data("groups.json"), data("assets.json")
    packages = {'MPC_GW_Local': BASE + 'MPC_GW_Local'}
    links, instances, settings = {}, {}, {}
    for key in ['Control','Air','Origin','Rows0','Rows1','Rows2','FootA','FootB','Steps','Runoff','RunoffB','DripTime']:
        v = 262143. if key.startswith('Rows') else -500. if key in ('Steps','DripTime') else 0.
        settings['GW' + key] = [v, v, v, 0.]
    output("MPC_GW_Local", settings)

    def bind(src, name):
        obj = BASE + name
        if name in packages or src in links:
            raise ValueError(name)
        packages[name] = obj
        links[src] = obj + '.' + name

    for key, role in g['roles'].items():
        info = groups[key]
        name = 'M_GW_' + key[2:]
        bind(info['master'], name)
        if role in ('pave','court','mud'):
            capture = data(key+'.json')
            code = capture['nodes'][info['fields']['BASE_COLOR'][0]]['code']
            result = g['paving_source'](role, code)
        elif role == 'stone':
            result = g['script']('field') + g['script']('stone')
        elif role == 'pile':
            result = g['script']('field') + g['script']('litter')
        else:
            result = g['sway_source'](role)
        (target / (name + '.ush')).write_text(result, encoding='utf8', newline='\n')
        for src, parent in assets.items():
            stem = src.rsplit('/', 1)[-1]
            if parent == key and stem.startswith('MI_'):
                child = 'MI_GW_' + stem[3:]
                bind(src + '.' + stem, child)
                instances[child] = name
    if len(links) != 31 or len(packages) != 32 or len(instances) != 2:
        raise ValueError("Unexpected water material layout")
    output('instances',instances)
    output('links',links)
    output('packages',packages)
    return len(packages)


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('target', type=Path, help='New directory below Work')
    cli.add_argument('--production', type=Path, default=Path('F:/FPSGAMEData/ArtProduction'))
    param = cli.parse_args()
    print("Source expressions, instances and parameters:", build(param.target, production=param.production))
